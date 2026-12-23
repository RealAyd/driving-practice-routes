"""Vehicle profiles (car, motorcycle, lorry) and the OSM lorry limits check."""
import io
import json
import tempfile
import unittest
import urllib.parse
from unittest import mock

from routegen import centres, generate as g, geo, hgv, library, osm, validate as v
from routegen.mapbox import Mapbox
from routegen.vehicles import CAR, LORRY, MOTORCYCLE, classes_of
from routegen.tests.test_routegen import FakeMapbox

AT = "2026-12-22T10:00:00Z"
_real_centre = g.centre_for_generation


def on_fake_road(centre_id, vehicle=CAR):
    """The real registry record (readiness checked), on the fake map's only road."""
    return dict(_real_centre(centre_id, vehicle), road="Warley Hill")


class RegistryClassTests(unittest.TestCase):
    def test_classes_come_from_finder_test_types(self):
        self.assertEqual(classes_of({"testTypes": ["lorry and bus"]}), {"lorry"})
        self.assertEqual(classes_of({"testTypes": ["car", "motorcycle module 2 (on-road)", "ADI part 3"]}),
                         {"car", "motorcycle"})
        # Module 1 is off-road manoeuvres only: no road route to practise.
        self.assertEqual(classes_of({"testTypes": ["motorcycle module 1 (off-road)", "ADI part 2"]}), set())
        self.assertEqual(classes_of({}), {"car"})  # hand-added records before the finder import

    def test_lorry_only_centre_is_ready_for_lorries_only(self):
        watnall = next(r for r in centres.load() if r["id"] == "watnall")
        self.assertTrue(centres.generation_ready(watnall, "lorry"))
        self.assertFalse(centres.generation_ready(watnall, "car"))
        with self.assertRaises(ValueError):
            g.centre_for_generation("watnall", CAR)


class ProfileTests(unittest.TestCase):
    def test_lorry_request_carries_dimensions_and_allows_motorways(self):
        asked = []

        def opener(url, timeout=30):
            asked.append(url)
            return io.BytesIO(json.dumps({"code": "Ok", "routes": [{}]}).encode())
        Mapbox("pk." + "x" * 60, opener=opener, pause=0, options=LORRY.mapbox_options()).directions([(51.6, 0.29), (51.61, 0.3)])
        query = urllib.parse.parse_qs(urllib.parse.urlparse(asked[0]).query)
        self.assertEqual(query["exclude"], ["toll,ferry"])
        self.assertEqual((query["max_height"], query["max_width"], query["max_weight"]), (["4.0"], ["2.55"], ["18"]))

    def test_car_and_motorcycle_requests_exclude_motorways(self):
        for vehicle in (CAR, MOTORCYCLE):
            self.assertEqual(vehicle.mapbox_options(), {"exclude": "motorway,toll,ferry"})

    def test_motorway_fails_for_learner_riders_but_not_for_lorries(self):
        analysis = {"uTurns": 0, "restrictedFlags": ["motorway"], "roadClassMetres": {"motorway": 3000, "primary": 9000},
                    "centreAccessMetres": {}}
        self.assertEqual(v.check_restrictions(analysis, AT, MOTORCYCLE)["outcome"], v.FAIL)
        lorry = v.check_restrictions(analysis, AT, LORRY)
        self.assertEqual(lorry["outcome"], v.PASS)
        self.assertIn("allowed for lorry and bus learners", lorry["detail"])
        self.assertIn("max_height 4.0", lorry["source"])

    def test_duration_targets(self):
        hour = {"duration": 3600, "distance": 50000}
        half = {"duration": 1800, "distance": 20000}
        self.assertEqual(v.check_duration(hour, AT, LORRY)["outcome"], v.PASS)
        self.assertEqual(v.check_duration(half, AT, LORRY)["outcome"], v.FAIL)
        self.assertEqual(v.check_duration(half, AT, MOTORCYCLE)["outcome"], v.PASS)
        self.assertGreater(v.score(hour, _analysis(), [], 0, 0, 60), v.score(hour, _analysis(), [], 0, 0, 30))

    @mock.patch.object(g, "centre_for_generation", on_fake_road)
    def test_motorcycle_library_is_separate_from_the_car_library(self):
        fake = FakeMapbox()
        generated = g.generate(fake, "bletchley", count=2, vehicle=MOTORCYCLE)
        routes = g.validate_all(fake, generated)
        self.assertEqual(generated["centre"]["id"], "bletchley-motorcycle")
        self.assertEqual([r["id"] for r in routes], ["bletchley-motorcycle-g01", "bletchley-motorcycle-g02"])
        self.assertEqual({r["centreId"] for r in routes}, {"bletchley"})
        self.assertEqual({r["vehicle"] for r in routes}, {"motorcycle"})
        with tempfile.TemporaryDirectory() as tmp:
            index = library.write(tmp, generated, routes, [])
            self.assertEqual(index["centre"]["vehicle"], "motorcycle")
            self.assertEqual(len(library.load_routes(tmp, "bletchley-motorcycle")), 2)
            self.assertEqual(library.load_routes(tmp, "bletchley"), [])


def _analysis():
    return {"roundabouts": 2, "trafficSignals": 2, "leftTurns": 5, "rightTurns": 5,
            "speedLimitMetres": {"30": 5000}, "roadClassMetres": {"street": 5000}}


# A route due east along a road; a 3.6 m bridge on that road, and one on a road
# that crosses it at right angles.
ROAD = [(52.0, -1.0), (52.0, -0.99)]
ALONG = [(52.0, -0.996), (52.0, -0.995)]
ACROSS = [(51.9995, -0.993), (52.0005, -0.993)]


class LorryLimitTests(unittest.TestCase):
    def test_parsing(self):
        self.assertEqual(hgv.parse_metres("4.2"), 4.2)
        self.assertEqual(hgv.parse_metres("4.2 m"), 4.2)
        self.assertEqual(hgv.parse_metres("14'6\""), 4.42)
        self.assertEqual(hgv.parse_metres("13 ft"), 3.96)
        self.assertIsNone(hgv.parse_metres("default"))
        self.assertEqual(hgv.parse_tonnes("7.5 t"), 7.5)
        self.assertEqual(hgv.parse_tonnes("7500 kg"), 7.5)
        self.assertIsNone(hgv.parse_tonnes("none"))

    def test_conflicts(self):
        self.assertEqual(len(hgv.conflicts({"maxheight": "3.6"}, LORRY)[0]), 1)
        self.assertEqual(hgv.conflicts({"maxheight": "4.1"}, LORRY), ([], [hgv.conflicts({"maxheight": "4.1"}, LORRY)[1][0]]))
        self.assertEqual(hgv.conflicts({"maxheight": "5"}, LORRY), ([], []))
        self.assertEqual(len(hgv.conflicts({"maxweight": "7.5"}, LORRY)[0]), 1)
        self.assertEqual(len(hgv.conflicts({"hgv": "destination"}, LORRY)[0]), 1)
        self.assertEqual(hgv.conflicts({"hgv": "designated", "maxweight": "44"}, LORRY), ([], []))

    def way(self, line, **tags):
        return {"osm": "way/1", "name": "Test Road", "tags": tags, "line": line}

    def test_route_under_a_low_bridge_fails_and_crossing_it_does_not(self):
        self.assertEqual(hgv.check_limits(ROAD, [self.way(ALONG, maxheight="3.6")], LORRY, AT)["outcome"], v.FAIL)  # 68 m
        self.assertEqual(hgv.check_limits(ROAD, [self.way(ACROSS, maxheight="3.6")], LORRY, AT)["outcome"], v.PASS)
        near = hgv.check_limits(ROAD, [self.way(ALONG, maxheight="4.1")], LORRY, AT)
        self.assertEqual(near["outcome"], v.WARN)
        self.assertTrue(near["blocking"])

    def test_unchecked_limits_block_until_a_person_looks(self):
        result = hgv.check_limits(ROAD, None, LORRY, AT)
        self.assertEqual(result["outcome"], v.WARN)
        self.assertTrue(result["blocking"])

    @mock.patch.object(g, "centre_for_generation", on_fake_road)
    def test_lorry_pipeline_adds_the_limits_check(self):
        fake = FakeMapbox()
        generated = g.generate(fake, "watnall", count=2, vehicle=LORRY)
        bbox = []
        hgv.attach(generated, LORRY, fetcher=lambda b: bbox.append(b) or [])
        routes = g.validate_all(fake, generated)
        self.assertEqual(len(bbox), 1)
        self.assertTrue(any(r["checks"] for r in routes))
        for r in routes:
            if r["checks"]:
                limits = next(c for c in r["checks"] if c["id"] == "lorry_limits")
                self.assertEqual(limits["outcome"], v.PASS)
                self.assertTrue(all("motorway, toll" not in c["source"] for c in r["checks"]))


class ViaRoadTests(unittest.TestCase):
    def overpass(self, query):
        self.query = query
        return {"elements": [
            {"type": "way", "tags": {"highway": "secondary"}, "geometry": [{"lat": 52.004, "lon": -1.0}, {"lat": 52.004, "lon": -0.99}]},
            {"type": "way", "tags": {"highway": "unclassified"}, "geometry": [{"lat": 52.0005, "lon": -1.0}, {"lat": 52.0005, "lon": -0.99}]},
        ]}

    def test_through_road_preferred_and_no_tilequery_spent(self):
        roads = osm.via_roads((52.0, -0.995), 8000, overpass_fn=self.overpass)
        self.assertIn("around:8000", self.query)

        class NoTilequery:
            def tilequery(self, *a, **k):
                raise AssertionError("Tilequery should not be needed")
        via = g.via_point(NoTilequery(), (52.0, -0.995), roads)
        self.assertAlmostEqual(via[0], 52.004, places=4)  # secondary 450 m away beats the street 55 m away

    def test_falls_back_to_tilequery_away_from_through_roads(self):
        roads = osm.via_roads((52.0, -0.995), 8000, overpass_fn=self.overpass)

        class M:
            calls = 0
            def tilequery(self, point, radius=600, limit=30):
                M.calls += 1
                return {"features": [{"geometry": {"type": "Point", "coordinates": [point[1], point[0] + 0.001]},
                                      "properties": {"class": "street", "tilequery": {"distance": 110}}}]}
        self.assertIsNotNone(g.via_point(M(), (52.1, -0.995), roads))
        self.assertEqual(M.calls, 1)

    def test_overpass_failure_means_tilequery_as_before(self):
        def down(query):
            raise RuntimeError("Overpass unavailable")
        self.assertIsNone(osm.via_roads((52.0, -0.995), 8000, overpass_fn=down))


def go(start, bearing, metres):
    return geo.destination(start, bearing, metres)


J = (52.0, -1.0)  # a junction


class LorryMatchingTests(unittest.TestCase):
    """Geometry cases from the independent review of the lorry limits check."""

    def test_short_under_bridge_way_on_the_route_needs_a_person(self):
        route = [go(J, 270, 300), go(J, 90, 300)]
        bridge = [go(go(J, 0, 7), 270, 7.5), go(go(J, 0, 7), 90, 7.5)]  # 15 m, 7 m to the side
        self.assertTrue(hgv.matches(route, bridge))
        result = hgv.check_limits(route, [{"osm": "way/9", "name": "Bridge", "tags": {"maxheight": "3.6"}, "line": bridge}], LORRY, AT)
        self.assertEqual(result["outcome"], v.WARN)
        self.assertTrue(result["blocking"])

    def test_branch_not_taken_at_a_fork_is_never_a_rejection(self):
        route = [go(J, 180, 300), J, go(J, 10, 300)]  # takes the right branch of a 20 degree Y
        branch = [J, go(J, -10, 15)]  # 15 m restricted left branch starting at the junction
        result = hgv.check_limits(route, [{"osm": "way/8", "name": "Branch", "tags": {"maxheight": "3.6"}, "line": branch}], LORRY, AT)
        self.assertNotEqual(result["outcome"], v.FAIL)
        # A longer branch the route does not take does not match at all.
        self.assertFalse(hgv.matches(route, [J, go(J, -10, 120)]))

    def test_straight_on_stub_at_a_right_turn_does_not_match(self):
        route = [go(J, 180, 300), J, go(J, 90, 300)]
        self.assertFalse(hgv.matches(route, [J, go(J, 0, 18)]))

    def test_skewed_crossing_and_parallel_roads_do_not_match(self):
        route = [go(J, 270, 300), go(J, 90, 300)]
        self.assertFalse(hgv.matches(route, [go(J, 160, 40), go(J, 340, 40)]))  # crosses at 20 degrees
        for gap in (12, 15, 20):
            side = go(J, 0, gap)
            self.assertFalse(hgv.matches(route, [go(side, 270, 100), go(side, 90, 100)]), gap)

    def test_part_of_a_long_restricted_way_matches(self):
        route = [go(J, 180, 300), J, go(go(J, 90, 100), 0, 0.1), go(go(J, 90, 100), 0, 300)]
        weight_limit = [go(J, 270, 400), go(J, 90, 400)]  # the route uses 100 m of this 800 m road
        self.assertTrue(hgv.matches(route, weight_limit))

    def test_height_restrictor_node_on_the_route(self):
        route = [go(J, 270, 300), go(J, 90, 300)]
        nodes = hgv.restrictions({"elements": [{"type": "node", "id": 5, "lat": J[0], "lon": J[1], "tags": {"maxheight": "3.9"}},
                                               {"type": "node", "id": 6, "lat": go(J, 0, 30)[0], "lon": J[1], "tags": {"maxheight": "2.1"}}]})
        result = hgv.check_limits(route, nodes, LORRY, AT)
        self.assertEqual(result["outcome"], v.FAIL)
        self.assertIn("node/5", result["detail"])
        self.assertNotIn("node/6", result["detail"])

    def test_overpass_keys_are_quoted(self):
        asked = []
        hgv.fetch([52.0, -1.0, 52.1, -0.9], overpass=lambda q: asked.append(q) or {"elements": []})
        self.assertIn('["maxheight:physical"]', asked[0])
        self.assertNotIn("[maxheight:physical]", asked[0])
        result = hgv.check_limits(ROAD, None, LORRY, AT, "HTTP Error 400: parse error")
        self.assertIn("parse error", result["detail"])

    def test_lorry_checkpoint_spacing_is_not_a_recovery_warning(self):
        probes = [{"ok": True}] * 4
        offsets = [i * 2300.0 for i in range(10)]
        self.assertEqual(v.check_recovery(probes, offsets, 23000.0, AT, LORRY)["outcome"], v.PASS)
        self.assertEqual(v.check_recovery(probes, offsets, 23000.0, AT, CAR)["outcome"], v.WARN)

    def test_comma_decimal(self):
        self.assertEqual(hgv.parse_metres("4,2 m"), 4.2)


class ReviewFixTests(unittest.TestCase):
    def test_northern_ireland_car_centres_keep_car_routes(self):
        records = {r["id"]: r for r in centres.load()}
        for rid in ("coleraine", "omagh"):
            if rid in records and records[rid]["status"] == "active":
                self.assertTrue(centres.generation_ready(records[rid], "car"), rid)
        self.assertEqual(classes_of({"testTypes": ["Buses Cat D", "Minibus Cat D1"]}), {"lorry"})
        self.assertEqual(classes_of({"testTypes": ["Cars (and trailer)"]}), {"car"})

    def test_partial_overpass_answer_is_an_error(self):
        class Answer(io.BytesIO):
            def __enter__(self):
                return self
        body = json.dumps({"elements": [], "remark": "runtime error: Query timed out in \"query\" at line 1"}).encode()
        with mock.patch.object(osm.time, "sleep"), tempfile.NamedTemporaryFile() as lock, \
                mock.patch.object(osm, "LOCK", lock.name):
            with self.assertRaises(RuntimeError):
                osm.overpass("[out:json];", opener=lambda req, timeout=0: Answer(body))
        with mock.patch.object(osm, "overpass", side_effect=RuntimeError("partial")):
            self.assertIsNone(osm.via_roads((52.0, -1.0), 1000))

    def test_lorry_routes_publish_with_the_profile_the_app_routes_with(self):
        from routegen import publish
        import datetime
        route = {"id": "watnall-lorry-g01", "vehicle": "lorry", "version": 1, "contentHash": "h", "classification": v.READY,
                 "title": "t", "checks": [{"name": "x", "outcome": v.PASS, "checkedAt": AT}],
                 "checkpoints": [{"name": "a", "latitude": 53.0, "longitude": -1.2, "heading": 0}]}
        decision = {"routeId": route["id"], "version": 1, "hash": "h", "byOwner": True, "decision": "approve", "at": AT}
        published, refused = publish.gate([route], [decision], datetime.datetime(2026, 12, 23, tzinfo=datetime.timezone.utc))
        self.assertEqual(len(published), 1)
        self.assertEqual(refused, [])
        # The app's seed carries exactly the generator's lorry limits and allows motorways.
        self.assertEqual(publish.seed(route)["vehicle"], {"kind": "lorry", "avoidsMotorways": False, "maxHeightMetres": 4.0,
                                                          "maxWidthMetres": 2.55, "maxWeightTonnes": 18})
        self.assertEqual(publish.seed(dict(route, vehicle="motorcycle"))["vehicle"], {"kind": "motorcycle", "avoidsMotorways": True})
        self.assertEqual(publish.seed({k: x for k, x in route.items() if k != "vehicle"})["vehicle"]["kind"], "car")


class CentreEstateTests(unittest.TestCase):
    """Ipswich LGV is inside Ransomes Europark: its estate roads are flagged
    restricted access and limited-access street, and every route uses them."""

    def route(self, restricted_at):
        # 6 km due east and back; the estate road is the first and last 600 m.
        def step(name, cls, metres, flagged):
            return {"name": name, "distance": metres, "maneuver": {"type": "turn", "modifier": "left"},
                    "intersections": [{"mapbox_streets_v8": {"class": cls}, "location": [-1.0, 52.0],
                                       "classes": ["restricted"] if flagged else []}]}
        line = [go(J, 90, d) for d in (0, 600, 3000, 600, 0)]
        steps = [step("Wentworth Road", "street_limited", 600, False), step("Main Road", "primary", 2400, False),
                 step("Main Road", "primary", 2400, False), step("Wentworth Road", "street_limited", 600, False)]
        for along in restricted_at:
            p = go(J, 90, along)
            steps.append({"name": "x", "distance": 0, "maneuver": {"type": "continue"},
                          "intersections": [{"location": [p[1], p[0]], "classes": ["restricted"]}]})
        return {"geometry": {"coordinates": [[lon, lat] for lat, lon in line]}, "distance": 6000, "duration": 1800,
                "legs": [{"steps": steps, "annotation": {}}]}

    def test_estate_roads_next_to_the_centre_are_a_note(self):
        a = v.analyse(self.route([300]))
        self.assertEqual(a["restrictedFlags"], ["restricted"])
        self.assertEqual(a["streetLimitedAwayMetres"], 0)
        result = v.check_restrictions(a, AT, LORRY)
        self.assertEqual(result["outcome"], v.PASS)
        self.assertIn("the centre's own estate", result["detail"])

    def test_restricted_road_away_from_the_centre_still_fails(self):
        a = v.analyse(self.route([300, 2500]))
        self.assertEqual(v.check_restrictions(a, AT, CAR)["outcome"], v.FAIL)


class CentreUTurnTests(unittest.TestCase):
    """Leeds (The Old Fire Station): Mapbox turns round on Gipton Approach to
    reach the centre's point, so 11 of 15 routes were rejected for it."""

    def route(self, uturn_at):
        line = [go(J, 90, d) for d in (0, 500, 3000, 500, 0)]
        def step(name, kind, modifier, where, metres=500):
            return {"name": name, "distance": metres, "maneuver": {"type": kind, "modifier": modifier,
                                                                   "location": [where[1], where[0]]},
                    "intersections": [{"mapbox_streets_v8": {"class": "street"}}]}
        steps = [step("Gipton Approach", "depart", "", J), step("Main Road", "turn", "left", go(J, 90, 500), 2500),
                 step(uturn_at[0], "continue", "uturn", uturn_at[1], 30), step("Gipton Approach", "arrive", "", J, 0)]
        return {"geometry": {"coordinates": [[lon, lat] for lat, lon in line]}, "distance": 6000, "duration": 1800,
                "legs": [{"steps": steps, "annotation": {}}]}

    def test_turning_round_at_the_centre_is_a_warning(self):
        a = v.analyse(self.route(("Gipton Approach", go(J, 90, 25))))
        self.assertEqual((a["uTurns"], a["centreUTurns"]), (0, 1))
        result = v.check_restrictions(a, AT, CAR)
        self.assertEqual(result["outcome"], v.WARN)
        self.assertIn("within 60 m of the centre on Gipton Approach", result["detail"])

    def test_u_turn_elsewhere_still_rejects(self):
        a = v.analyse(self.route(("North Parkway", go(J, 90, 2000))))
        self.assertEqual((a["uTurns"], a["centreUTurns"]), (1, 0))
        self.assertEqual(v.check_restrictions(a, AT, CAR)["outcome"], v.FAIL)

    def test_u_turn_near_the_centre_on_another_road_still_rejects(self):
        a = v.analyse(self.route(("Main Road", go(J, 90, 25))))
        self.assertEqual(a["uTurns"], 1)


if __name__ == "__main__":
    unittest.main()
