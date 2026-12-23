import datetime
import json
import pathlib
import tempfile
import unittest

from routegen import generate as g, geo, library, publish, validate as v
from routegen.mapbox import MapboxError

START = (51.61054, 0.2969)


def ll(x, y, origin=START):
    """Metres east/north of origin to (lat, lon)."""
    lat = origin[0] + y / 111_195
    return (lat, origin[1] + x / (111_195 * 0.6209))


class FakeMapbox:
    """Straight-line 'roads' between waypoints, shaped like Mapbox responses."""

    def __init__(self):
        self.log = []
        self.calls = 0

    def tilequery(self, point, radius=400, limit=20):
        return {"features": [{"geometry": {"type": "Point", "coordinates": [point[1], point[0]]},
                              "properties": {"class": "secondary", "tilequery": {"distance": 5}}}]}

    def directions(self, waypoints, profile="driving", bearings=None, radiuses=None, extra=None):
        self.calls += 1
        self.log.append({"api": "fake", "profile": profile})
        if len(waypoints) < 2:
            raise MapboxError("InvalidInput")
        legs, coords = [], []
        for a, b in zip(waypoints, waypoints[1:]):
            line = [p for p, _ in geo.densify([a, b], 50)]
            seg = [geo.distance(p, q) for p, q in zip(line, line[1:])]
            mid = line[len(line) // 2]
            brg = geo.bearing(a, b)
            def step(kind, loc, modifier="", dist=0.0):
                return {"maneuver": {"type": kind, "modifier": modifier, "location": [loc[1], loc[0]],
                                     "instruction": f"{kind} {modifier}".strip()},
                        "distance": dist, "duration": dist / 12, "name": "Test Road",
                        "intersections": [{"location": [loc[1], loc[0]], "bearings": [round((brg + 180) % 360), round(brg), round((brg + 90) % 360)],
                                           "entry": [False, True, True], "in": 0, "out": 1, "traffic_signal": True,
                                           "mapbox_streets_v8": {"class": "secondary"}}]}
            total = sum(seg)
            legs.append({"distance": total, "duration": total / 12,
                         "steps": [step("depart", a, dist=total / 2), step("turn", mid, "right", total / 2), step("arrive", b)],
                         "annotation": {"distance": seg, "maxspeed": [{"speed": 30 if i % 2 else 40, "unit": "mph"} for i in range(len(seg))]}})
            coords += [[p[1], p[0]] for p in (line if not coords else line[1:])]
        distance = sum(l["distance"] for l in legs)
        return {"code": "Ok", "routes": [{"geometry": {"coordinates": coords}, "legs": legs, "distance": distance, "duration": distance / 12}],
                "waypoints": [{"location": [w[1], w[0]], "distance": 1.0, "name": "Warley Hill"} for w in waypoints]}


class GeoTests(unittest.TestCase):
    def test_polyline_round_trip(self):
        pts = [(51.61054, 0.2969), (51.6, 0.31), (51.62, 0.28)]
        self.assertEqual([(round(a, 5), round(b, 5)) for a, b in geo.decode_polyline(geo.encode_polyline(pts))],
                         [(round(a, 5), round(b, 5)) for a, b in pts])

    def test_overlap_and_self_overlap(self):
        line = [ll(0, 0), ll(2000, 0)]
        self.assertGreater(geo.overlap(line, line), 0.99)
        self.assertEqual(geo.overlap(line, [ll(0, 500), ll(2000, 500)]), 0.0)
        out_and_back = [ll(0, 0), ll(1000, 0), ll(0, 0)]
        self.assertGreater(geo.self_overlap(out_and_back), 0.3)
        self.assertLess(geo.self_overlap([ll(0, 0), ll(1000, 0), ll(1000, 1000), ll(0, 1000)]), 0.05)


    def test_centre_zone_is_ignored(self):
        # Leaving and returning along the same road near the centre is not repetition.
        lollipop = [ll(0, 0), ll(0, 600), ll(1500, 1500), ll(-1500, 1500), ll(0, 600), ll(0, 0)]
        self.assertGreater(geo.self_overlap(lollipop), 0.05)
        self.assertLess(geo.self_overlap(lollipop, exclude=(ll(0, 0), 800)), 0.02)
        shared = [ll(0, 0), ll(0, 700), ll(2000, 2000)]
        other = [ll(0, 0), ll(0, 700), ll(-2000, 2000)]
        self.assertLess(geo.overlap(shared, other, exclude=(ll(0, 0), 800)), 0.05)


class CheckpointTests(unittest.TestCase):
    def test_long_roundabout_step_does_not_leave_a_gap(self):
        route = FakeMapbox().directions([ll(0, 0), ll(6000, 0)])["routes"][0]
        step = route["legs"][0]["steps"][1]
        step["maneuver"]["type"] = "roundabout"
        step["distance"] = 4000
        _, _, alongs = g.place_checkpoints(route)
        gaps = [b - a for a, b in zip([0] + alongs, alongs + [6000])]
        self.assertLess(max(gaps), 1300)

    def test_titles_skip_start_road_and_spelling_variants(self):
        a = {"mainRoads": ["Warley Hill", "Nags Head Lane", "Nag's Head Lane", "Eagle Way"]}
        self.assertEqual(g.route_title(a, "Warley Hill"), "Nags Head Lane and Eagle Way")


class ValidateTests(unittest.TestCase):
    def route(self):
        return FakeMapbox().directions([ll(0, 0), ll(3000, 0), ll(3000, 3000), ll(0, 0)])["routes"][0]

    def test_analysis_counts_situations(self):
        a = v.analyse(self.route())
        self.assertEqual(a["rightTurns"], 3)
        self.assertEqual(a["uTurns"], 0)
        self.assertIn("30 mph", a["speedLimitMetres"])
        self.assertIn("secondary", a["roadClassMetres"])

    def test_uturn_and_unsuitable_roads_fail_restrictions(self):
        a = v.analyse(self.route())
        a["uTurns"] = 1
        self.assertEqual(v.check_restrictions(a, "2026-10-22T00:00:00Z")["outcome"], v.FAIL)
        a = v.analyse(self.route())
        a["roadClassMetres"]["service"] = 400
        self.assertEqual(v.check_restrictions(a, "2026-10-22T00:00:00Z")["outcome"], v.FAIL)

    def test_duration_bands(self):
        at = "2026-10-22T00:00:00Z"
        self.assertEqual(v.check_duration({"duration": 1800, "distance": 15000}, at)["outcome"], v.PASS)
        self.assertEqual(v.check_duration({"duration": 2500, "distance": 15000}, at)["outcome"], v.WARN)
        self.assertEqual(v.check_duration({"duration": 600, "distance": 5000}, at)["outcome"], v.FAIL)

    def test_classification(self):
        at = "2026-10-22T00:00:00Z"
        ok = v.check("geometry", "Geometry", v.PASS, "d", "s", at)
        advisory = v.check("similarity", "Similarity", v.WARN, "d", "s", at)
        blocking = v.check("closures", "Closures", v.WARN, "d", "s", at)
        failed = v.check("duration", "Duration", v.FAIL, "d", "s", at)
        self.assertFalse(advisory["blocking"]); self.assertTrue(blocking["blocking"]); self.assertTrue(failed["blocking"])
        self.assertEqual(v.classify([ok, ok])[0], v.READY)
        self.assertEqual(v.classify([ok, advisory]), (v.READY, ["Advisory · Similarity: d"]))
        self.assertEqual(v.classify([ok, blocking])[0], v.INVESTIGATE)
        self.assertEqual(v.classify([advisory, failed])[0], v.REJECTED)

    def test_recovery_targets_follow_app_rule(self):
        self.assertEqual(v.recovery_targets([0, 1000, 2000, 2900], 3000, 950), [2])


class PipelineTests(unittest.TestCase):
    def test_revalidation_keeps_version_and_compares_with_reviewed_geometry(self):
        fake = FakeMapbox()
        generated = g.generate(fake, "brentwood", count=2)
        routes = g.validate_all(fake, generated)
        with tempfile.TemporaryDirectory() as tmp:
            index = library.write(tmp, generated, routes, [])
            stored = library.load_routes(tmp, "brentwood")
            # Stored values are rounded; an older fingerprint must survive revalidation unchanged.
            for r in stored:
                r["checkpoints"][1]["heading"] = round(r["checkpoints"][1]["heading"] + 0.04, 1)
                (pathlib.Path(tmp) / "brentwood" / "routes" / f"{r['id']}.json").write_text(json.dumps(r))
            again = g.revalidation(fake, index, stored)
            rechecked = g.validate_all(fake, again)
            index2 = library.write(tmp, again, rechecked, [])
            self.assertEqual([r["version"] for r in index2["routes"]], [1, 1])
            self.assertEqual([r["contentHash"] for r in rechecked], [r["contentHash"] for r in routes])
            app = next(c for c in rechecked[0]["checks"] if c["id"] == "app")
            self.assertEqual(app["outcome"], v.PASS)

    def test_more_candidates_are_added_after_the_existing_ones(self):
        fake = FakeMapbox()
        first = g.generate(fake, "brentwood", count=2)
        with tempfile.TemporaryDirectory() as tmp:
            library.write(tmp, first, g.validate_all(fake, first), [])
            more = g.generate(fake, "brentwood", count=3, first=16)
            self.assertEqual([d["id"] for d in more["drafts"]], ["brentwood-g16", "brentwood-g17", "brentwood-g18"])
            self.assertEqual([d["sector"] for d in more["drafts"]], [12, 132, 252])
            existing = library.load_routes(tmp, "brentwood")
            index = library.write(tmp, more, g.validate_all(fake, more, existing=existing), [])
            self.assertEqual([r["id"] for r in index["routes"]],
                             ["brentwood-g01", "brentwood-g02", "brentwood-g16", "brentwood-g17", "brentwood-g18"])

    def test_generate_validate_and_store(self):
        fake = FakeMapbox()
        generated = g.generate(fake, "brentwood", count=4)
        routes = g.validate_all(fake, generated)
        self.assertEqual(len(routes), 4)
        for r in routes:
            self.assertEqual({c["id"] for c in r["checks"]},
                             {"geometry", "restrictions", "duration", "suitability", "closures", "app", "recovery", "similarity"})
            self.assertLessEqual(len(r["checkpoints"]), 25)
            self.assertFalse(r["fieldVerified"])
            self.assertIn(r["classification"], (v.READY, v.INVESTIGATE, v.REJECTED))
            for c in r["checks"]:
                self.assertTrue(c["source"] and c["checkedAt"])
        with tempfile.TemporaryDirectory() as tmp:
            index = library.write(tmp, generated, routes, fake.log)
            self.assertEqual([r["version"] for r in index["routes"]], [1, 1, 1, 1])
            routes[0]["contentHash"] = "changed"
            index = library.write(tmp, generated, routes[:1], [])
            self.assertEqual(index["routes"][0]["version"], 2)
            self.assertTrue((pathlib.Path(tmp) / "brentwood" / "versions" / f"{routes[0]['id']}-v1.json").exists())


class PublishTests(unittest.TestCase):
    now = datetime.datetime(2026, 10, 22, 12, tzinfo=datetime.timezone.utc)

    def route(self, rid="brentwood-g01", classification=v.READY, outcome=v.PASS, checked="2026-10-22T10:00:00Z"):
        return {"id": rid, "version": 2, "contentHash": "abc", "classification": classification, "title": "A and B",
                "durationSeconds": 1800, "checks": [{"name": "Geometry", "outcome": outcome, "checkedAt": checked}],
                "checkpoints": [{"name": "Start", "latitude": 51.6, "longitude": 0.29, "heading": 180.0},
                                {"name": "Finish", "latitude": 51.6, "longitude": 0.29, "heading": 0.0}]}

    def approve(self, rid="brentwood-g01", version=2, h="abc", owner=True, decision="approve", at="2026-10-22T11:00:00Z"):
        return {"routeId": rid, "version": version, "hash": h, "byOwner": owner, "decision": decision, "at": at}

    def test_only_owner_approval_of_current_ready_version_publishes(self):
        published, refused = publish.gate([self.route()], [self.approve()], self.now)
        self.assertEqual([p["route"]["id"] for p in published], ["brentwood-g01"])
        for bad in (self.approve(version=1, h="old"), self.approve(owner=False)):
            published, refused = publish.gate([self.route()], [bad], self.now)
            self.assertEqual(published, [])
            self.assertEqual(len(refused), 1)

    def test_unsafe_unready_or_stale_routes_never_publish(self):
        for route in (self.route(classification=v.INVESTIGATE), self.route(outcome=v.WARN),
                      self.route(checked="2026-09-01T00:00:00Z")):
            published, refused = publish.gate([route], [self.approve()], self.now)
            self.assertEqual(published, [])
            self.assertTrue(refused[0]["reasons"])

    def test_later_rejection_or_suspension_withdraws_route(self):
        for later in ("reject", "suspend", "request_changes"):
            published, _ = publish.gate([self.route()], [self.approve(), self.approve(decision=later, at="2026-10-22T11:30:00Z")], self.now)
            self.assertEqual(published, [])

    def test_advisory_warning_does_not_block_but_blocking_warning_does(self):
        advisory = self.route()
        advisory["checks"].append({"name": "Similarity", "outcome": v.WARN, "blocking": False, "checkedAt": "2026-10-22T10:00:00Z"})
        self.assertEqual(len(publish.gate([advisory], [self.approve()], self.now)[0]), 1)
        blocking = self.route()
        blocking["checks"].append({"name": "Closures", "outcome": v.WARN, "blocking": True, "checkedAt": "2026-10-22T10:00:00Z"})
        self.assertEqual(publish.gate([blocking], [self.approve()], self.now)[0], [])

    def test_unreviewed_routes_are_absent(self):
        self.assertEqual(publish.gate([self.route()], [], self.now), ([], []))

    def test_ios_export_keeps_pilot_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = pathlib.Path(tmp)
            (res / "catalogue.json").write_text(json.dumps({"centres": [], "routes": [{"id": "brentwood-warley-eagle-v1", "centreId": "brentwood"}]}))
            published, _ = publish.gate([self.route()], [self.approve()], self.now)
            catalogue = publish.export_ios(published, {"id": "brentwood"}, res)
            self.assertEqual([r["id"] for r in catalogue["routes"]], ["brentwood-warley-eagle-v1", "brentwood-g01"])
            self.assertEqual(catalogue["routes"][1]["status"], "approved_not_field_verified")
            seed = json.loads((res / "gen-brentwood-g01.json").read_text())
            self.assertEqual(len(seed["checkpoints"]), 2)


if __name__ == "__main__":
    unittest.main()


class SnapTests(unittest.TestCase):
    def fake(self, properties, waypoint_name):
        class M:
            def tilequery(self, point, radius=400, limit=50):
                return {"features": [{"geometry": {"type": "Point", "coordinates": [point[1] + 0.001, point[0]]},
                                      "properties": dict(properties, tilequery={"distance": 60})}]}
            def directions(self, waypoints, **_):
                p = waypoints[0]
                return {"waypoints": [{"location": [p[1], p[0]], "name": waypoint_name, "distance": 3}]}
        return M()

    def test_welsh_or_numbered_road_name_matches(self):
        for props in ({"name": "Cardiff Road", "name_cy": "Ffordd Caerdydd"}, {"ref": "A849"}):
            road = props.get("name_cy") or props["ref"]
            point, _, _ = g.snap(self.fake(props, "Somewhere"), START, road)
            self.assertAlmostEqual(point[1], START[1] + 0.001)

    def test_mapbox_abbreviations_match(self):
        for ours, theirs in (("Merebank Road", "Merebank Rd"), ("Kings Weston Lane", "Kings Weston Ln"),
                             ("St. John's Road", "St Johns Rd"), ("St. John's Road", "St. John\u2019s Rd"), ("Peverell Avenue West", "Peverell Ave W"),
                             ("Springhill Parkway", "Springhill Pkwy"), ("Springcroft Crescent", "Springcroft Cr"),
                             ("Gipton Approach", "Gipton Appr")):
            self.assertEqual(g._road_key(ours), g._road_key(theirs))
        self.assertNotEqual(g._road_key("Station Road"), g._road_key("Station Lane"))

    def test_unknown_start_road_stops_generation(self):
        with self.assertRaises(ValueError):
            g.snap(self.fake({"name": "Other Road"}, "Other Road"), START, "Warley Hill")

    def test_named_road_found_from_a_nearby_point(self):
        class M:
            calls = 0
            def tilequery(self, point, radius=400, limit=50):
                M.calls += 1
                props = {"name": "Service road"} if M.calls == 1 else {"name": "St John's Road"}
                return {"features": [{"geometry": {"type": "Point", "coordinates": [START[1] + 0.003, START[0]]},
                                      "properties": props}]}
            def directions(self, waypoints, **_):
                p = waypoints[0]
                return {"waypoints": [{"location": [p[1], p[0]], "name": "St John's Road", "distance": 1}]}
        point, _, _ = g.snap(M(), START, "St. John's Road")
        self.assertAlmostEqual(point[1], START[1] + 0.003)
        self.assertEqual(M.calls, 2)


class ViaTests(unittest.TestCase):
    def test_via_point_over_water_is_pulled_back_to_a_road(self):
        class M:
            asked = []
            def tilequery(self, point, radius=600, limit=30):
                M.asked.append(geo.distance(START, point))
                if geo.distance(START, point) > 2000:  # open water
                    return {"features": []}
                return {"features": [{"geometry": {"type": "Point", "coordinates": [point[1], point[0]]},
                                      "properties": {"class": "secondary", "tilequery": {"distance": 10}}}]}
        via = g.via_towards(M(), START, 0, 3000)
        self.assertLess(geo.distance(START, via), 2000)
        self.assertEqual(len(M.asked), 3)  # 3000 m and 2100 m are water; 1350 m has a road

    def test_via_point_turns_towards_land(self):
        class M:
            def tilequery(self, point, radius=600, limit=30):
                if geo.bearing(START, point) % 360 < 20 or geo.bearing(START, point) % 360 > 340:
                    return {"features": []}  # water due north
                return {"features": [{"geometry": {"type": "Point", "coordinates": [point[1], point[0]]},
                                      "properties": {"class": "secondary", "tilequery": {"distance": 10}}}]}
        via = g.via_towards(M(), START, 0, 3000)
        self.assertAlmostEqual(geo.bearing(START, via) % 360, 35, delta=1)

    def test_no_road_on_any_fraction_fails_this_option_only(self):
        class M:
            def tilequery(self, point, radius=600, limit=30):
                return {"features": []}
        with self.assertRaises(MapboxError):
            g.via_towards(M(), START, 0, 3000)


class CentreAccessTests(unittest.TestCase):
    def route(self, *steps):
        return {"legs": [{"steps": [{"name": n, "distance": d, "maneuver": {"type": "turn", "modifier": "left"},
                                     "intersections": [{"mapbox_streets_v8": {"class": c}}]} for n, c, d in steps],
                          "annotation": {}}]}

    def test_centre_access_road_at_both_ends_is_allowed(self):
        a = v.analyse(self.route(("Fleming Way", "service", 192), ("Great West Road", "trunk", 9000),
                                 ("Fleming Way", "service", 252)))
        self.assertEqual(v.unsuitable_metres(a), {})
        result = v.check_restrictions(a, "now")
        self.assertEqual(result["outcome"], v.PASS)
        self.assertIn("centre's own access road", result["detail"])

    def test_service_road_elsewhere_still_fails(self):
        a = v.analyse(self.route(("Fleming Way", "service", 192), ("Car park", "service", 300),
                                 ("Great West Road", "trunk", 9000), ("Fleming Way", "service", 192)))
        self.assertEqual(v.unsuitable_metres(a), {"service": 300})
        self.assertEqual(v.check_restrictions(a, "now")["outcome"], v.FAIL)
