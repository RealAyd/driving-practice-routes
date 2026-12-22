"""Monthly Mapbox budget and batch generation."""
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from routegen import batch


def log(tmp, library, entries):
    path = pathlib.Path(tmp) / library / "requests-log.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries))


class BudgetTests(unittest.TestCase):
    def test_counts_this_month_by_api_family(self):
        with tempfile.TemporaryDirectory() as tmp:
            log(tmp, "a", [{"api": "directions:driving", "at": "2026-12-05T00:00:00Z"},
                           {"api": "directions:driving-traffic", "at": "2026-12-05T00:00:00Z"},
                           {"api": "tilequery", "at": "2026-12-05T00:00:00Z"},
                           {"api": "tilequery", "at": "2026-11-30T23:59:59Z"}])
            log(tmp, "b-lorry", [{"api": "directions:driving", "at": "2026-12-22T00:00:00Z"}])
            self.assertEqual(batch.month_usage(tmp, "2026-12"), ("2026-12", {"directions": 3, "tilequery": 1}))

    def test_refuses_once_the_cap_would_be_passed(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict("os.environ", {"MAPBOX_MONTHLY_CAP": "400"}):
            month = batch.month_usage(tmp)[0]
            self.assertTrue(batch.room_for("car", tmp)[0])
            log(tmp, "a", [{"api": "tilequery", "at": f"{month}-01T00:00:00Z"}] * 101)
            ok, detail = batch.room_for("car", tmp)
            self.assertFalse(ok)
            self.assertIn("tilequery 101 used", detail)


class BatchTests(unittest.TestCase):
    def test_runs_each_item_and_keeps_going_after_a_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            listing = pathlib.Path(tmp) / "b.txt"
            listing.write_text("# comment\nbletchley car\nwatnall lorry\n\nhull motorcycle  # note\n")
            calls = []

            def runner(cmd, **kw):
                calls.append(cmd)
                centre, vehicle = cmd[cmd.index("--centre") + 1], cmd[cmd.index("--vehicle") + 1]
                if centre == "watnall":
                    return subprocess.CompletedProcess(cmd, 1, "", "ValueError: no road")
                return subprocess.CompletedProcess(cmd, 0, json.dumps({"centre": centre, "library": centre, "vehicle": vehicle}) + "\n", "")
            results = batch.run_batch(listing, jobs=2, library=tmp, runner=runner)
            self.assertEqual([(r["centre"], r["status"]) for r in results],
                             [("bletchley", "generated"), ("watnall", "failed"), ("hull", "generated")])
            self.assertIn("no road", results[1]["detail"])
            self.assertEqual(len(calls), 3)

    def test_a_crash_or_timeout_in_one_item_still_gives_a_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            listing = pathlib.Path(tmp) / "b.txt"
            listing.write_text("a car\nb lorry\nc bus\n")

            def runner(cmd, **kw):
                if "a" in cmd:
                    raise subprocess.TimeoutExpired(cmd, 3600)
                return subprocess.CompletedProcess(cmd, 0, "not json\n", "")
            results = batch.run_batch(listing, jobs=3, library=tmp, runner=runner)
            self.assertEqual([r["status"] for r in results], ["failed"] * 3)
            self.assertIn("TimeoutExpired", results[0]["detail"])
            self.assertIn("unknown vehicle", results[2]["detail"])


if __name__ == "__main__":
    unittest.main()
