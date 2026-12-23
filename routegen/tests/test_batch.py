"""Monthly Mapbox budget and batch generation."""
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from routegen import batch, mapbox
import io
import urllib.error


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

    def test_window_counts_the_last_31_days_across_months(self):
        now = batch.datetime.datetime(2027, 1, 10, tzinfo=batch.datetime.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            log(tmp, "a", [{"api": "directions:driving", "at": "2026-12-22T00:00:00Z"},   # counted
                           {"api": "directions:driving", "at": "2026-12-09T23:59:59Z"},   # older than 31 days
                           {"api": "tilequery", "at": "2027-01-02T00:00:00Z"}])
            self.assertEqual(batch.window_usage(tmp, now=now)[1], {"directions": 1, "tilequery": 1})

    def test_default_cap_leaves_40_percent_of_the_free_allowance(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertEqual(batch.cap(), 60_000)

    def test_refuses_once_the_cap_would_be_passed(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict("os.environ", {"MAPBOX_MONTHLY_CAP": "400"}):
            self.assertTrue(batch.room_for("car", tmp)[0])
            recent = batch.datetime.datetime.now(batch.datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            log(tmp, "a", [{"api": "tilequery", "at": recent}] * 101)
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



class PaceTests(unittest.TestCase):
    """Batch uk-07: five parallel jobs sent up to 567 Directions requests a
    minute and Mapbox answered 429 (limit 300 a minute)."""

    def test_jobs_sharing_a_folder_are_spaced_below_the_limit(self):
        t = [1000.0]
        waits = []
        def sleep(s):
            waits.append(s)
            t[0] += s
        with tempfile.TemporaryDirectory() as folder:
            first = mapbox.SharedPace(folder, clock=lambda: t[0], sleep=sleep)
            second = mapbox.SharedPace(folder, clock=lambda: t[0], sleep=sleep)  # another process
            first.wait("directions:driving")
            second.wait("directions:driving")
            second.wait("tilequery")  # its own allowance
        self.assertEqual(len(waits), 1)
        self.assertAlmostEqual(waits[0], 60 / mapbox.PER_MINUTE["directions"])

    def test_429_waits_for_the_window_then_succeeds(self):
        calls, slept = [], []
        def opener(url, timeout):
            calls.append(url)
            if len(calls) <= 2:
                raise urllib.error.HTTPError(url, 429, "Too Many Requests", {"X-Rate-Limit-Reset": "1030"},
                                             io.BytesIO(b'{"message":"Too Many Requests"}'))
            return io.BytesIO(b'{"routes": [], "code": "Ok"}')
        client = mapbox.Mapbox("pk." + "x" * 60, opener=opener, pace=False, sleep=slept.append)
        with mock.patch.object(mapbox.time, "time", return_value=1000.0):
            body = client._get("/directions/v5/mapbox/driving/0,0;1,1", {}, "directions:driving")
        self.assertEqual(body["code"], "Ok")
        self.assertEqual([e["status"] for e in client.log], [429, 429, 200])
        self.assertEqual(slept[:2], [31.0, 31.0])

    def test_batch_gives_every_job_the_same_pace_folder(self):
        seen = []
        def runner(cmd, **kwargs):
            seen.append(kwargs["env"]["ROUTEGEN_MAPBOX_PACE_DIR"])
            return subprocess.CompletedProcess(cmd, 1, "", "boom")
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "b.txt"
            path.write_text("a car\nb car\n")
            with mock.patch.object(batch, "room_for", return_value=(True, "")):
                batch.run_batch(path, jobs=2, library=tmp, runner=runner)
        self.assertEqual(len(seen), 2)
        self.assertEqual(len(set(seen)), 1)


if __name__ == "__main__":
    unittest.main()


class MoreCandidatesTests(unittest.TestCase):
    """Owner target 23 Dec 2026: 15 car routes per centre needs more candidates."""

    def test_more_lines_pass_the_count_and_scale_the_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            listing = pathlib.Path(tmp) / "b.txt"
            listing.write_text("carlisle car more=15\nhull car\n")
            self.assertEqual(batch.read_batch(listing), [("carlisle", "car", 15), ("hull", "car", 0)])
            calls = []

            def runner(cmd, **kw):
                calls.append(cmd)
                return subprocess.CompletedProcess(cmd, 0, json.dumps({"centre": "x"}) + "\n", "")
            batch.run_batch(listing, jobs=1, library=tmp, runner=runner)
            self.assertEqual(calls[0][-2:], ["--more", "15"])
            self.assertNotIn("--more", calls[1])
        ok, detail = batch.room_for("car", tmp, candidates=30)
        self.assertIn("700 needed", detail)

    def test_extra_rounds_look_between_earlier_directions_at_other_lengths(self):
        from routegen import generate as g
        self.assertEqual(g.extra_round(1), (0, 1.0))
        self.assertEqual(g.extra_round(16), (12, 0.85))
        self.assertEqual(g.extra_round(31), (6, 1.25))
        self.assertEqual(g.extra_round(61), (18, 1.0))
        # Every round's loops stay inside the car duration rule (20-45 min).
        for _, scale in g.EXTRA_ROUNDS:
            self.assertTrue(20 * 60 * 1.1 <= 1800 * scale <= 45 * 60 * 0.9)
