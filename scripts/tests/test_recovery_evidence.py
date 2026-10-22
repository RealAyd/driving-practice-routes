import copy
import math
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recovery_evidence import EXPECTED, WOODMAN_JUNCTION, load_checkpoints, max_turn_degrees, validate


def ll(x, y):
    """Local metres east/north of the Woodman Road junction to latitude/longitude."""
    lat = WOODMAN_JUNCTION[0] + y / 111_195
    return (lat, WOODMAN_JUNCTION[1] + x / (111_195 * math.cos(lat * math.pi / 180)))


def walk(points, step):
    out, carry = [], 0.0
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        length = math.hypot(bx - ax, by - ay)
        d = carry
        while d < length:
            out.append((ax + (bx - ax) * d / length, ay + (by - ay) * d / length))
            d += step
        carry = d - length
    out.append(points[-1])
    return out


CHECKPOINTS = [(0, 400), (0, 200), (0, -200), (0, -600)]
DEPARTURE = [(0, 400), (0, 0), (300, 0)]
CONNECTOR = [(60, 0), (200, 0), (200, -150), (0, -150), (0, -200)]
APPROACH = [(-800, 700), (0, 700), (0, 400)]


def report(deviation_x=60, approach=APPROACH):
    """A synthetic run shaped like the mapped Woodman Road rehearsal."""
    snaps, events, t = [], [{"seconds": 0, "event": "started", "leg": 0}], 0

    def snap(stage, x, y, leg, event="none"):
        nonlocal t
        lat, lon = ll(x, y)
        snaps.append({"seconds": t, "traceStage": stage, "latitude": lat, "longitude": lon,
                      "activeLeg": leg, "coreEvent": event})
        t += 1

    for _ in range(3):  # parked at the origin while the approach is planned
        snap("approach", *approach[0], 0, "approach")
    trace = walk(approach + [(0, 380)], 14)[1:]
    for i, (x, y) in enumerate(trace):
        snap("approach", x, y, 0, "approach_arrived" if i == len(trace) - 1 else "approach")
    events.append({"seconds": t, "event": "start_reached", "leg": 0})
    for x, y in walk(DEPARTURE, 12):
        if y > 380:
            continue
        leg = 0 if y > 200 else 1
        if leg == 1 and not any(e["event"] == "checkpoint_passed" for e in events):
            events.append({"seconds": t, "event": "checkpoint_passed", "leg": 1})
        if x >= deviation_x:
            events.append({"seconds": t, "event": "mapped_wrong_turn_entered", "leg": leg})
            snap("wrong_turn", x, y, leg, "needsRecovery")
            events.append({"seconds": t, "event": "deviation_confirmed", "leg": leg})
            break
        snap("wrong_turn", x, y, leg)
    start = (snaps[-1]["latitude"], snaps[-1]["longitude"])
    snap("holding", deviation_x, 0, 1)
    connector = [(deviation_x, 0)] + CONNECTOR[1:]
    events.append({"seconds": t, "event": "connector_accepted_to_2", "leg": 1})
    path = walk(connector, 8)[1:]
    for i, (x, y) in enumerate(path):
        snap("connector", x, y, 1, "rejoined(2)" if i == len(path) - 1 else "none")
    events.append({"seconds": t, "event": "rejoined_original", "leg": 2})
    remaining = walk([(0, -200), (0, -600)], 8)[1:]
    for i, (x, y) in enumerate(remaining):
        snap("remaining", x, y, 2, "finished" if i == len(remaining) - 1 else "none")
    events.append({"seconds": t, "event": "finished", "leg": 2})
    legs = [[ll(*a), ll(*b)] for a, b in zip(CHECKPOINTS, CHECKPOINTS[1:])]
    return {
        "state": "passed", "milestones": list(EXPECTED), "wrongTurnEntered": True,
        "matchSnapshots": snaps, "events": events,
        "originalLegs": [[list(p) for p in leg] for leg in legs],
        "departurePoints": [list(ll(*p)) for p in DEPARTURE],
        "approachPoints": [list(ll(*p)) for p in approach],
        "approachInstructions": ["Drive east on Brook Street.", "Turn right onto Warley Hill."],
        "speech": [
            {"seconds": next(s["seconds"] for s in snaps if s["coreEvent"] == "needsRecovery"),
             "text": "You've missed a turn. Finding a way back to your practice route.", "priority": True, "outcome": "spoken"},
            {"seconds": next(s["seconds"] for s in snaps if s["coreEvent"].startswith("rejoined")),
             "text": "You're back on your practice route.", "priority": True, "outcome": "spoken"},
        ],
        "connector": {"targetLeg": 2, "roads": ["Woodman Road", "Queen Street", "Warley Hill"],
                      "instructions": ["Drive east on Woodman Road.", "Turn right onto Queen Street."],
                      "lengthMetres": 600, "points": [list(start)] + [list(ll(*p)) for p in connector[1:]]},
    }


class RecoveryEvidenceTests(unittest.TestCase):
    checkpoints = [ll(*c) for c in CHECKPOINTS]

    def check(self, r):
        return validate(r, self.checkpoints)[0]

    def test_genuine_recovery_passes(self):
        failures, summary = validate(report(), self.checkpoints)
        self.assertEqual(failures, [])
        self.assertGreaterEqual(summary["deviation_beyond_junction_m"], 30)
        self.assertEqual(summary["connector_target_leg"], 2)

    def test_truncated_samples_cannot_pass(self):
        r = report(); r["matchSnapshots"] = r["matchSnapshots"][-90:]
        self.assertIn("truncated", " ".join(self.check(r)))

    def test_deviation_inside_corridor_or_at_junction_fails(self):
        failures = " ".join(self.check(report(deviation_x=20)))
        self.assertIn("beyond the junction", failures)
        self.assertIn("inside the original route corridor", failures)

    def test_leaving_route_before_junction_fails(self):
        r = report()
        first = next(i for i, s in enumerate(r["matchSnapshots"]) if s["traceStage"] == "wrong_turn")
        r["matchSnapshots"][first + 5]["longitude"] += 0.001  # ~70 m off Warley Hill
        self.assertIn("before the junction", " ".join(self.check(r)))

    def test_vehicle_not_following_connector_fails(self):
        r = report()
        for s in r["matchSnapshots"]:
            if s["traceStage"] == "connector" and s["coreEvent"] == "none":
                s["latitude"] += 0.0006
        self.assertIn("off the accepted connector", " ".join(self.check(r)))

    def test_u_turn_connector_fails(self):
        r = report()
        r["connector"]["instructions"].append("Make a U-turn at Queen Street.")
        self.assertIn("U-turn", " ".join(self.check(r)))
        line = [ll(0, 0), ll(100, 0), ll(10, 0)]
        self.assertGreater(max_turn_degrees(line), 170)

    def test_second_deviation_or_wrong_rejoin_leg_fails(self):
        r = report()
        r["matchSnapshots"][-20]["coreEvent"] = "needsRecovery"
        self.assertIn("exactly one confirmed deviation", " ".join(self.check(r)))
        r = report()
        for s in r["matchSnapshots"]:
            if s["coreEvent"] == "rejoined(2)":
                s["coreEvent"] = "rejoined(3)"
        self.assertIn("rather than connector target", " ".join(self.check(r)))

    def test_finish_short_of_endpoint_fails(self):
        r = report()
        r["matchSnapshots"] = r["matchSnapshots"][:-10]
        r["matchSnapshots"][-1]["coreEvent"] = "finished"
        self.assertIn("from the finish", " ".join(self.check(r)))

    def test_app_milestones_alone_are_insufficient(self):
        r = report(); r["state"] = "running"; r["milestones"] = EXPECTED[:3]
        failures = " ".join(self.check(r))
        self.assertIn("state", failures)
        self.assertIn("milestones", failures)

    def test_missing_or_trivial_approach_fails(self):
        r = report(); r["approachPoints"] = []
        self.assertIn("approach to the start is missing", " ".join(self.check(r)))
        failures = " ".join(self.check(report(approach=[(0, 600), (0, 400)])))
        self.assertIn("too close to the start", failures)

    def test_u_turn_on_approach_fails(self):
        r = report(); r["approachInstructions"].append("Make a U-turn at Warley Hill.")
        self.assertIn("approach instructions", " ".join(self.check(r)))

    def test_missed_turn_announcement_must_be_heard(self):
        r = report(); r["speech"] = r["speech"][1:]
        self.assertIn("no spoken 'missed a turn'", " ".join(self.check(r)))
        r = report(); r["speech"][0]["outcome"] = "cancelled"
        self.assertIn("cut off", " ".join(self.check(r)))
        r = report(); r["speech"][1]["priority"] = False
        self.assertIn("not protected", " ".join(self.check(r)))

    def test_progress_during_approach_or_wandering_fails(self):
        r = report()
        r["matchSnapshots"][5]["coreEvent"] = "legAdvanced(1)"
        self.assertIn("during the approach", " ".join(self.check(r)))
        r = report()
        r["matchSnapshots"][10]["latitude"] += 0.001
        self.assertIn("did not follow the approach", " ".join(self.check(r)))

    def test_practice_must_begin_at_the_start(self):
        r = report()
        for s in r["matchSnapshots"]:
            if s["coreEvent"] == "approach_arrived":
                s["coreEvent"] = "approach"
        self.assertIn("guided arrival", " ".join(self.check(r)))

    def test_bundled_route_seed_has_finish(self):
        checkpoints = load_checkpoints()
        self.assertEqual(len(checkpoints), 9)
        self.assertAlmostEqual(checkpoints[3][0], 51.6047112)


if __name__ == "__main__":
    unittest.main()
