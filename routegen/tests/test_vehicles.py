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
        self.assertEqual(hgv.check_limits(ROAD, [self.way(ALONG, maxheight="3.6")], LORRY, AT)["outcome"], v.FAIL)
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


if __name__ == "__main__":
    unittest.main()
