import json
import pathlib
import tempfile
import unittest

from routegen import centres, generate as g

FIXTURE = (pathlib.Path(__file__).parent / "finder_results_cm14.html").read_text()


def seed(**kw):
    record = {"id": "basildon", "dvsaName": "Basildon", "name": "Basildon", "country": "England",
              "region": "East of England", "operator": "DVSA", "address": None, "postcode": None,
              "approximate": None, "positionSource": None, "road": None, "status": "unverified",
              "sources": [{"url": "https://assets.publishing.service.gov.uk/x.ods", "retrieved": "2026-12-04"}]}
    record.update(kw)
    return record


class FinderTests(unittest.TestCase):
    def test_parses_official_finder_results(self):
        found = centres.parse_finder(FIXTURE)
        self.assertEqual([f["name"] for f in found], ["Brentwood (London)", "Hornchurch (London)"])
        b = found[0]
        self.assertEqual(b["addressLines"], ["89 Warley Hill", "Brentwood"])
        self.assertEqual(b["postcode"], "CM14 5JN")
        self.assertEqual(b["position"], [51.610503, 0.297012])
        self.assertEqual(b["testTypes"], ["car", "ADI part 2", "ADI part 3"])
        self.assertTrue(b["wheelchairAccess"])
        self.assertFalse(found[1]["wheelchairAccess"])

    def test_wheelchair_sentence_is_not_a_test_type(self):
        page = ('<div id="results"><li class="place-list__item"><h3>Beverley LGV</h3>'
                '<p>This test centre provides these types of tests: lorry, bus You can access this test centre '
                'if you use a wheelchair.</p></li></div>')
        self.assertEqual(centres.parse_finder(page)[0]["testTypes"], ["lorry", "bus"])
        self.assertEqual(centres._test_types("car, ADI part 2 DVSA will make arrangements for you, "
                                             "Workington Test Centre is temporarily moving"), ["car", "ADI part 2"])
        self.assertEqual(centres._test_types("car, SC, ADI part 3"), ["car", "SC", "ADI part 3"])

    def test_street_from_real_finder_addresses(self):
        cases = {("Unit 20, Newburn Bridge Industrial Estate, Mainsforth Terrace",): "Mainsforth Terrace",
                 ("1st Floor Enna House, Whitfield Court Industrial Estate, St Johns Rd", "Meadowfield"): "St Johns Road",
                 ("DVSA, High Point Business Park, Yarm Road", "Darlington"): "Yarm Road",
                 ("89 Warley Hill", "Brentwood"): "Warley Hill",
                 ("Roxburgh House, Green Batt", "Alnwick"): "Green Batt",
                 ("Cross Street West", "Halifax"): "Cross Street West",
                 ("The Old Fire Station", "Gipton Approach"): "Gipton Approach",
                 ("Driving Test Centre Bridlington Units 23 & 24 Enterprise Way", "Bridlington"): "Enterprise Way",
                 ("103 - 105 Carnarvon Road", "Clacton-on-Sea"): "Carnarvon Road",
                 ("Off Coxmoor Road", "Sutton-in-Ashfield"): "Coxmoor Road",
                 ("Unit 3, Second Drove", "Peterborough"): "Second Drove",
                 ("Gibfield Park Avenue, Atherton", "Manchester"): "Gibfield Park Avenue",
                 ("Arrowe Park Rd", "Upton"): "Arrowe Park Road",
                 ("36 - 38 Poplar Grove", "Sale"): "Poplar Grove",
                 ("Ground Floor Wedgnock House Wedgnock Lane", "Warwick"): "Wedgnock Lane",
                 ("Unit 16, Telford Court, Dunkirk Trading Estate", "Chester"): None,
                 ("Unit 4, Glenaden Complex", "Altnagelvin Ind Estate"): None}
        for lines, road in cases.items():
            self.assertEqual(centres.street_from_address(list(lines)), road, lines)

    def test_record_takes_street_not_town(self):
        hornchurch = centres.parse_finder(FIXTURE)[1]
        record = centres.record_from_finder(seed(id="hornchurch-london", dvsaName="Hornchurch (London)"), hornchurch, "2026-12-04")
        self.assertEqual(record["road"], "Station Lane")
        self.assertEqual(record["postcode"], "RM12 6JX")
        self.assertIn("not surveyed", record["positionSource"])


class RegistryTests(unittest.TestCase):
    def test_committed_registry_is_valid_and_keeps_brentwood(self):
        records = centres.load()
        self.assertEqual(centres.check(records), [])
        self.assertGreater(len(records), 300)
        brentwood = next(r for r in records if r["id"] == "brentwood")
        self.assertTrue(centres.generation_ready(brentwood))
        self.assertEqual(g.centre_for_generation("brentwood")["approximate"], [51.61054, 0.2969])

    def test_unnamed_access_road_needs_the_flag_and_a_note(self):
        berwick = next(r for r in centres.load() if r["id"] == "berwick-on-tweed")
        self.assertIsNone(berwick["road"])
        self.assertTrue(centres.generation_ready(berwick, "motorcycle"))
        self.assertIsNone(g.centre_for_generation("berwick-on-tweed")["road"])
        self.assertFalse(centres.generation_ready({**berwick, "roadUnnamed": False}))
        self.assertFalse(centres.generation_ready({**berwick, "notes": ""}))

    def test_check_rejects_incomplete_active_and_bad_values(self):
        bad = [seed(status="active"), seed(id="Bad Id", dvsaName="X", postcode="cm14 5jn"),
               seed(id="far", dvsaName="Far", approximate=[40.0, 2.0]), seed(id="nr", dvsaName="NR", status="needs_review"),
               seed(id="official", dvsaName="O", officialRoute=True)]
        text = "\n".join(centres.check(bad))
        for expected in ("missing address", "lower-case", "standard form", "outside the UK", "needs a note", "official"):
            self.assertIn(expected, text)

    def test_unready_centre_cannot_be_generated(self):
        unready = next(r for r in centres.load() if r["status"] != "active")
        with self.assertRaises(ValueError):
            g.centre_for_generation(unready["id"])
        with self.assertRaises(KeyError):
            g.centre_for_generation("no-such-centre")

    def test_complete_matches_exact_name_and_flags_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "east-of-england.json"
            path.write_text(json.dumps({"centres": [
                seed(id="hornchurch-london", dvsaName="Hornchurch (London)", name="Hornchurch (London)"),
                seed(id="nowhere", dvsaName="Nowhere", name="Nowhere")]}))
            calls = []
            def lookup(postcode):
                calls.append(postcode)
                return centres.parse_finder(FIXTURE)
            data = centres.complete(path, hints={"hornchurch-london": "RM12 6JX", "nowhere": "CM14 5JN"},
                                    lookup=lookup, today="2026-12-04", log=lambda *_: None, nearest_road=None)
            hornchurch, nowhere = data["centres"]
            self.assertEqual(hornchurch["status"], "active")
            self.assertEqual(hornchurch["approximate"], [51.559275, 0.220933])
            self.assertEqual(nowhere["status"], "needs_review")
            self.assertIn("Not listed", nowhere["notes"])
            self.assertEqual(centres.check([dict(r, _file="t") for r in data["centres"]]), [])

    def test_complete_requires_on_road_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "east-of-england.json"
            path.write_text(json.dumps({"centres": [
                seed(id="hornchurch-london", dvsaName="Hornchurch (London)", name="Hornchurch (London)")]}))
            def lookup(postcode):
                return [dict(f, testTypes=["ADI part 3", "motorcycle module 1 (off-road)"]) for f in centres.parse_finder(FIXTURE)]
            data = centres.complete(path, hints={"hornchurch-london": "RM12 6JX"}, lookup=lookup,
                                    today="2026-12-04", log=lambda *_: None, nearest_road=lambda _: "Station Lane")
            record = data["centres"][0]
            self.assertEqual(record["status"], "needs_review")
            self.assertIn("no on-road car, motorcycle or lorry tests", record["notes"])
            # Rerunning does not duplicate the Nominatim source.
            path.write_text(json.dumps(data))
            again = centres.complete(path, ids={"hornchurch-london"}, hints={"hornchurch-london": "RM12 6JX"},
                                     lookup=lookup, today="2026-12-04", log=lambda *_: None,
                                     nearest_road=lambda _: "Station Lane")["centres"][0]
            self.assertEqual(sum(s["url"].startswith(centres.NOMINATIM) for s in again["sources"]), 1)


if __name__ == "__main__":
    unittest.main()
