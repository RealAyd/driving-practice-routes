import json
import pathlib
import tempfile
import unittest

from routegen import publish, review

CENTRE = {"id": "x", "start": [52.0, -1.0]}


def route(rid, score=80, minutes=30, overlaps=None, **extra):
    r = {"id": rid, "centreId": "x", "vehicle": "car", "title": rid, "version": 1, "contentHash": "h" + rid,
         "classification": "ready_for_review", "score": score, "durationSeconds": minutes * 60, "selfOverlap": 0.05,
         "checkpoints": [{"name": "start", "latitude": 52.0, "longitude": -1.0, "heading": 0},
                         {"name": "a", "latitude": 52.01, "longitude": -1.0, "heading": 0},
                         {"name": "end", "latitude": 52.0001, "longitude": -1.0, "heading": 180}],
         "checks": [{"name": "geometry", "outcome": "pass", "blocking": False, "checkedAt": "2026-12-23T00:00:00Z"}],
         "situations": {"uTurns": 0, "roadClassMetres": {"street": 1000}, "restrictedFlags": []},
         "overlaps": overlaps or {}}
    r.update(extra)
    return r


class ConcernTests(unittest.TestCase):
    def test_clean_route_has_no_concerns(self):
        self.assertEqual(review.concerns(route("x-g01"), CENTRE), [])

    def test_finish_away_from_centre(self):
        r = route("x-g01")
        r["checkpoints"][-1]["latitude"] = 52.002  # about 220 m north
        self.assertTrue(any("finish checkpoint" in c for c in review.concerns(r, CENTRE)))

    def test_duration_u_turn_motorway_and_repeats(self):
        r = route("x-g01", minutes=55, selfOverlap=0.4,
                  situations={"uTurns": 1, "roadClassMetres": {"motorway": 300}, "restrictedFlags": []})
        found = " | ".join(review.concerns(r, CENTRE))
        for text in ("outside 20-45 min", "repeats 40%", "U-turn", "motorway"):
            self.assertIn(text, found)

    def test_estate_access_near_the_centre_is_accepted(self):
        near = route("x-g01", situations={"uTurns": 0, "roadClassMetres": {}, "restrictedFlags": ["restricted"],
                                           "restrictedFromEndsMetres": 400})
        far = route("x-g02", situations={"uTurns": 0, "roadClassMetres": {}, "restrictedFlags": ["restricted"],
                                          "restrictedFromEndsMetres": 3000})
        self.assertEqual(review.concerns(near, CENTRE), [])
        self.assertIn("away from the centre", review.concerns(far, CENTRE)[0])

    def test_blocking_warning(self):
        r = route("x-g01")
        r["checks"].append({"name": "Closures and roadworks", "outcome": "warn", "blocking": True})
        self.assertIn("Closures and roadworks", " | ".join(review.concerns(r, CENTRE)))

    def test_motorway_flag_allowed_for_lorries_only(self):
        sit = {"uTurns": 0, "roadClassMetres": {}, "restrictedFlags": ["motorway"], "restrictedFromEndsMetres": 5000}
        self.assertEqual(review.concerns(route("x-lorry-g01", minutes=60, vehicle="lorry", situations=dict(sit)), CENTRE), [])
        self.assertIn("motorway", review.concerns(route("x-g01", situations=dict(sit)), CENTRE)[0])

    def test_lorry_rules(self):
        # An hour-long lorry route on a motorway is fine; the same for a car is not.
        lorry = route("x-lorry-g01", minutes=60, vehicle="lorry",
                      situations={"uTurns": 0, "roadClassMetres": {"motorway": 4000}, "restrictedFlags": []})
        self.assertEqual(review.concerns(lorry, CENTRE), [])
        car = dict(lorry, vehicle="car")
        found = " | ".join(review.concerns(car, CENTRE))
        self.assertIn("motorway", found)
        self.assertIn("outside 20-45 min", found)
        short = route("x-lorry-g02", minutes=30, vehicle="lorry")
        self.assertIn("outside 40-80 min", review.concerns(short, CENTRE)[0])


class ChooseTests(unittest.TestCase):
    def test_picks_best_varied_routes_up_to_limit(self):
        routes = [route("x-g01", 90), route("x-g02", 85, overlaps={"x-g01": 0.7}), route("x-g03", 80),
                  route("x-g04", 75), route("x-g05", 95, classification="needs_investigation")]
        result = review.choose(routes, CENTRE, limit=2)
        approved = [d["route"]["id"] for d in result if d["approve"]]
        self.assertEqual(approved, ["x-g01", "x-g03"])
        why = {d["route"]["id"]: d["reasons"] for d in result if not d["approve"]}
        self.assertIn("shares over half", why["x-g02"][0])
        self.assertIn("already chosen", why["x-g04"][0])
        self.assertNotIn("x-g05", why)  # not Ready for Review: never considered

    def test_records_pass_the_gate(self):
        routes = [route("x-g01")]
        records = review.decision_records(review.choose(routes, CENTRE), "Claude", "owner")
        self.assertEqual(records[0]["reviewer"], "Claude")
        published, refused = publish.gate(routes, records, today=publish._when("2026-12-24T00:00:00Z"))
        self.assertEqual([p["route"]["id"] for p in published], ["x-g01"])
        self.assertEqual(refused, [])


class CatalogueTests(unittest.TestCase):
    def test_export_keeps_pilot_and_groups_vehicles_by_centre(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = pathlib.Path(tmp)
            (res / "catalogue.json").write_text(json.dumps({
                "centres": [{"id": "pilot", "name": "Pilot", "address": "", "postcode": "", "latitude": 1, "longitude": 1}],
                "routes": [{"id": "pilot-v1", "centreId": "pilot", "name": "P", "summary": "", "resource": "pilot",
                            "status": "draft_not_field_verified", "rehearsal": True}]}))
            (res / "gen-old-g01.json").write_text("{}")
            car, moto = route("x-g01"), route("x-motorcycle-g01", vehicle="motorcycle")
            registry = {"x": {"id": "x", "name": "Atown", "address": "1 Road", "postcode": "XX1 1XX",
                              "approximate": [52.0, -1.0]}}
            cat = publish.export_catalogue([{"route": car}, {"route": moto}], registry, res)
            self.assertFalse((res / "gen-old-g01.json").exists())
            self.assertTrue((res / "gen-x-motorcycle-g01.json").exists())
            self.assertEqual([c["id"] for c in cat["centres"]], ["pilot", "x"])
            names = {r["id"]: r for r in cat["routes"]}
            self.assertEqual(names["x-motorcycle-g01"]["centreId"], "x")
            self.assertTrue(names["x-motorcycle-g01"]["name"].startswith("Motorcycle · "))
            self.assertEqual(names["x-g01"]["status"], "approved_not_field_verified")
            self.assertEqual(names["x-motorcycle-g01"]["vehicle"], "motorcycle")
            seed = json.loads((res / "gen-x-motorcycle-g01.json").read_text())
            self.assertEqual(seed["vehicle"], {"kind": "motorcycle", "avoidsMotorways": True})
            self.assertIn("pilot-v1", names)


if __name__ == "__main__":
    unittest.main()


class TargetTests(unittest.TestCase):
    def test_owner_targets(self):
        self.assertEqual(review.MAX_PER_VEHICLE, {"car": 15, "motorcycle": 6, "lorry": 6})
