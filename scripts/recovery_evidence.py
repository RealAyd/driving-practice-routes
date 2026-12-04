"""Independent validation of the native missed-turn recovery report.

The app reports its own conclusions (wrongTurnEntered, milestones). This module
recomputes the decisive facts from the raw geometry and per-second samples in
that report, so a passing run cannot rest on the app grading itself.
"""
import json, math, pathlib

EXPECTED = ["deviation_confirmed", "connector_accepted", "original_rejoined", "remainder_completed"]
# Mapped Warley Hill / Woodman Road junction used by the rehearsal departure.
WOODMAN_JUNCTION = (51.607620, 0.297667)
CORRIDOR_METRES = 30
# The rehearsal begins this far from the start at minimum, so it must be guided there.
MIN_APPROACH_METRES = 500


def load_checkpoints(path=None):
    path = path or pathlib.Path(__file__).resolve().parents[1] / "ios/RoutesPilot/Resources/brentwood-pilot.json"
    seed = json.loads(pathlib.Path(path).read_text())
    return [(c["point"]["latitude"], c["point"]["longitude"]) for c in seed["checkpoints"]]


def distance(a, b):
    r = math.pi / 180
    h = (math.sin((b[0] - a[0]) * r / 2) ** 2
         + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2)
    return 6_371_000 * 2 * math.asin(min(1, math.sqrt(h)))


def bearing(a, b):
    r = math.pi / 180
    dl = (b[1] - a[1]) * r
    y = math.sin(dl) * math.cos(b[0] * r)
    x = math.cos(a[0] * r) * math.sin(b[0] * r) - math.sin(a[0] * r) * math.cos(b[0] * r) * math.cos(dl)
    return (math.atan2(y, x) / r + 360) % 360


def project(point, line):
    """(distance metres, along metres) of point's nearest position on a polyline."""
    best = (math.inf, 0.0)
    sy = 111_195.0
    sx = sy * math.cos(point[0] * math.pi / 180)
    offset = 0.0
    for a, b in zip(line, line[1:]):
        ax, ay = (a[1] - point[1]) * sx, (a[0] - point[0]) * sy
        bx, by = (b[1] - point[1]) * sx, (b[0] - point[0]) * sy
        dx, dy = bx - ax, by - ay
        seg = math.hypot(dx, dy)
        t = 0.0 if seg < 0.01 else min(1, max(0, -(ax * dx + ay * dy) / (seg * seg)))
        d = math.hypot(ax + t * dx, ay + t * dy)
        if d < best[0]:
            best = (d, offset + t * seg)
        offset += seg
    return best


def max_turn_degrees(line, spacing=10.0):
    """Largest heading change between consecutive ~spacing-metre chords."""
    samples = [line[0]]
    for p in line[1:]:
        if distance(samples[-1], p) >= spacing:
            samples.append(p)
    headings = [bearing(a, b) for a, b in zip(samples, samples[1:])]
    turns = [min(abs(a - b) % 360, 360 - abs(a - b) % 360) for a, b in zip(headings, headings[1:])]
    return max(turns, default=0.0)


def samples(line, spacing=10.0):
    """(point, bearing, along) every spacing metres; mirrors Path.samples in RouteCore."""
    out, offset = [], 0.0
    segs = [(a, b, distance(a, b)) for a, b in zip(line, line[1:]) if distance(a, b) > 0.01]
    d = 0.0
    for a, b, length in segs:
        while d <= offset + length:
            t = (d - offset) / length
            out.append(((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), bearing(a, b), d))
            d += spacing
        offset += length
    return out


def retraced_metres(line, start_along=0.0, trail=(), spacing=10.0):
    """Connector metres driven back along road already used, in the opposite
    direction: the car's own trail or an earlier part of the connector. This is
    the loop-back-along-the-wrong-road pattern that has no U-turn manoeuvre."""
    own, previous = samples(line, spacing), samples(list(trail), spacing) if len(trail) > 1 else []

    def opposite(e, s):
        diff = abs(e[1] - s[1]) % 360
        return distance(e[0], s[0]) <= 15 and min(diff, 360 - diff) >= 135
    return spacing * sum(1 for s in own if s[2] >= start_along and (
        any(e[2] <= s[2] - 40 and opposite(e, s) for e in own) or any(opposite(e, s) for e in previous)))


def validate(report, checkpoints, junction=WOODMAN_JUNCTION):
    """Return (failures, summary). An empty failure list means proven recovery."""
    failures, summary = [], {}
    fail = failures.append
    if report.get("state") != "passed":
        fail(f"state is {report.get('state')!r} ({report.get('failure')})")
    if report.get("milestones") != EXPECTED:
        fail(f"milestones out of order or missing: {report.get('milestones')}")
    legs = [[tuple(p) for p in leg] for leg in report.get("originalLegs", [])]
    departure = [tuple(p) for p in report.get("departurePoints", [])]
    approach_line = [tuple(p) for p in report.get("approachPoints", [])]
    connector = report.get("connector") or {}
    connector_line = [tuple(p) for p in connector.get("points", [])]
    snaps = report.get("matchSnapshots", [])
    if len(legs) != len(checkpoints) - 1:
        fail(f"original route geometry missing: {len(legs)} legs for {len(checkpoints)} checkpoints")
    if len(departure) < 2:
        fail("mapped departure geometry missing")
    if len(approach_line) < 2:
        fail("guided approach to the start is missing")
    if len(connector_line) < 2:
        fail("accepted connector geometry missing")
    if not snaps or snaps[0]["seconds"] > 2 or len(snaps) < 60:
        fail("per-second samples are truncated; the full rehearsal must be retained")
    if failures:
        return failures, summary
    gaps = [b["seconds"] - a["seconds"] for a, b in zip(snaps, snaps[1:])]
    if min(gaps) < 0 or max(gaps) > 5:
        fail(f"sample timeline is not continuous (gaps {min(gaps)}..{max(gaps)} s)")

    def separation(s):
        return min(project((s["latitude"], s["longitude"]), leg)[0] for leg in legs)

    events = [s["coreEvent"] for s in snaps]
    deviations = [i for i, e in enumerate(events) if e == "needsRecovery"]
    rejoins = [i for i, e in enumerate(events) if e.startswith("rejoined(")]
    finishes = [i for i, e in enumerate(events) if e == "finished"]
    if len(deviations) != 1:
        fail(f"expected exactly one confirmed deviation, found {len(deviations)}")
    if len(rejoins) != 1:
        fail(f"expected exactly one rejoin, found {len(rejoins)}")
    if len(finishes) != 1 or finishes[-1] != len(snaps) - 1:
        fail("route completion is not the final recorded sample")
    if failures:
        return failures, summary
    dev, rejoin, finish = deviations[0], rejoins[0], finishes[0]
    if not dev < rejoin < finish:
        fail("deviation, rejoin and completion are not in order")

    # 0. Guided from elsewhere to the start; practice begins only on arrival.
    arrivals = [i for i, e in enumerate(events) if e == "approach_arrived"]
    stages = [s["traceStage"] for s in snaps]
    if len(arrivals) != 1 or stages[0] != "approach" or "approach" in stages[arrivals[0] + 1:]:
        fail("practice did not begin with exactly one guided arrival at the start")
        return failures, summary
    arrival = arrivals[0]
    origin = (snaps[0]["latitude"], snaps[0]["longitude"])
    a_snap = snaps[arrival]
    a_point = (a_snap["latitude"], a_snap["longitude"])
    summary.update(approach_origin_from_start_m=round(distance(origin, checkpoints[0])),
                   approach_route_m=round(sum(distance(a, b) for a, b in zip(approach_line, approach_line[1:]))),
                   start_reached_seconds=a_snap["seconds"],
                   start_reached_from_start_m=round(distance(a_point, checkpoints[0])),
                   approach_reroutes=events.count("approach_needsRoute"))
    if distance(origin, checkpoints[0]) < MIN_APPROACH_METRES:
        fail("rehearsal began too close to the start to prove guidance there")
    if distance(approach_line[0], origin) > 60 or distance(approach_line[-1], checkpoints[0]) > 25:
        fail("approach route does not run from the origin to the start")
    approach_instructions = report.get("approachInstructions", [])
    summary["approach_instructions"] = approach_instructions
    if not approach_instructions or any("u-turn" in i.lower() for i in approach_instructions):
        fail("approach instructions are missing or include a U-turn")
    driving = [s for s in snaps[:arrival + 1] if distance((s["latitude"], s["longitude"]), origin) > 5]
    astray = [s["seconds"] for s in driving
              if min(project((s["latitude"], s["longitude"]), approach_line)[0], separation(s)) > CORRIDOR_METRES]
    if len(driving) < 10 or astray:
        fail(f"vehicle did not follow the approach to the start (off at {astray[:5]} s)")
    if distance(a_point, checkpoints[0]) > 60 or separation(a_snap) > 20:
        fail("practice began away from the route start")
    if any(e != "none" and not e.startswith("approach") for e in events[:arrival + 1]):
        fail("practice progress was recorded during the approach")
    log = [e["event"] for e in report.get("events", [])]
    if "start_reached" not in log or "checkpoint_passed" not in log or log.index("start_reached") > log.index("checkpoint_passed"):
        fail("a checkpoint was recorded before the start was reached")

    # 1. Physical departure onto Woodman Road before deviation was confirmed.
    junction_along = project(junction, departure)
    if junction_along[0] > 10:
        fail(f"departure geometry does not pass the Woodman Road junction ({junction_along[0]:.0f} m)")
    for s in snaps[:dev]:
        if s["traceStage"] != "wrong_turn":
            continue
        d, along = project((s["latitude"], s["longitude"]), departure)
        if along < junction_along[1] - 5 and separation(s) > CORRIDOR_METRES:
            fail(f"left the original route before the junction at {s['seconds']} s")
            break
    d_snap = snaps[dev]
    d_point = (d_snap["latitude"], d_snap["longitude"])
    d_departure = project(d_point, departure)
    beyond = d_departure[1] - junction_along[1]
    d_sep = separation(d_snap)
    summary.update(deviation_seconds=d_snap["seconds"], deviation_separation_m=round(d_sep),
                   deviation_beyond_junction_m=round(beyond))
    if d_snap["traceStage"] != "wrong_turn":
        fail(f"deviation confirmed during {d_snap['traceStage']} rather than the mapped wrong turn")
    if d_departure[0] > 10 or beyond < 30:
        fail(f"deviation confirmed only {beyond:.0f} m beyond the junction / {d_departure[0]:.0f} m off Woodman Road")
    if d_sep <= CORRIDOR_METRES:
        fail(f"deviation confirmed inside the original route corridor ({d_sep:.0f} m)")
    events_log = [e["event"] for e in report.get("events", [])]
    if ("mapped_wrong_turn_entered" not in events_log or "deviation_confirmed" not in events_log
            or events_log.index("mapped_wrong_turn_entered") > events_log.index("deviation_confirmed")):
        fail("mapped wrong-turn entry was not recorded before deviation")

    # 2. Legal, forward connector actually followed by the vehicle.
    target_leg = connector.get("targetLeg", -1)
    deviation_leg = d_snap["activeLeg"]
    if not deviation_leg < target_leg < len(legs):
        fail(f"connector target leg {target_leg} is not ahead of deviation leg {deviation_leg}")
        return failures, summary
    target = checkpoints[target_leg]
    turn = max_turn_degrees(connector_line)
    summary.update(connector_roads=connector.get("roads"), connector_length_m=connector.get("lengthMetres"),
                   connector_target_leg=target_leg, connector_max_turn_deg=round(turn))
    if distance(connector_line[-1], target) > 15:
        fail(f"connector ends {distance(connector_line[-1], target):.0f} m from checkpoint {target_leg}")
    if distance(connector_line[0], d_point) > 120:
        fail("connector does not start from the vehicle's departure position")
    if turn >= 170:
        fail(f"connector geometry contains a reversal ({turn:.0f} degrees)")
    if any("u-turn" in i.lower() or "make a u" in i.lower() for i in connector.get("instructions", [])):
        fail("connector instructions include a U-turn")
    following = [s for s in snaps[dev:rejoin + 1] if s["traceStage"] == "connector"]
    if len(following) < 10:
        fail(f"only {len(following)} samples followed the connector")
    off = [s["seconds"] for s in following
           if project((s["latitude"], s["longitude"]), connector_line)[0] > CORRIDOR_METRES]
    if off:
        fail(f"vehicle was off the accepted connector at {off[:5]} s")
    summary["connector_max_separation_from_original_m"] = round(max((separation(s) for s in following), default=0))

    # 2b. A real car keeps moving while the connector is calculated; the
    # rehearsal must too, and the connector must be accepted from where it got to.
    first_connector = next((i for i in range(dev, rejoin + 1) if snaps[i]["traceStage"] == "connector"), rejoin)
    planning = snaps[dev + 1:first_connector]
    moved = max((distance(d_point, (s["latitude"], s["longitude"])) for s in planning), default=0.0)
    summary.update(planning_seconds=(planning[-1]["seconds"] - d_snap["seconds"]) if planning else 0,
                   moved_while_planning_m=round(moved),
                   connector_start_along_m=connector.get("startAlongMetres"))
    # The app holds its decision for a simulated 3 s network delay; at rehearsal
    # speed that is about 36 m, more than the 30 m the old acceptance allowed.
    if moved < 25:
        fail(f"the car moved only {moved:.0f} m while the connector was calculated; "
             "a real car keeps moving and the connector must still be accepted")
    if any(s["traceStage"] != "wrong_turn" for s in planning):
        fail("unexpected trace stage while the connector was calculated")

    # 2c. Learner quality: recompute retrace from geometry, and prove the app
    # chose the best of the connectors Mapbox offered, not the first legal one.
    trail = [(s["latitude"], s["longitude"]) for s in snaps[:first_connector]
             if s["traceStage"] == "wrong_turn" and separation(s) > CORRIDOR_METRES]
    start_along = project((snaps[first_connector]["latitude"], snaps[first_connector]["longitude"]), connector_line)[1]
    retrace = retraced_metres(connector_line, max(0.0, start_along - 10), trail)
    summary["connector_retraced_m"] = round(retrace)
    claimed = connector.get("retracedMetres")
    if claimed is None or abs(claimed - retrace) > 60:
        fail(f"app reported {claimed} m of retrace; geometry shows {retrace:.0f} m")
    if retrace > 100:
        summary["connector_quality_warning"] = (f"connector drives {retrace:.0f} m back along road already used "
                                                "(loop back along the wrong road); no better connector was offered")
    candidates = report.get("connectorCandidates", [])
    chosen = [c for c in candidates if c.get("outcome") == "chosen"]
    summary["connector_candidates"] = [{k: c.get(k) for k in ("targetLeg", "roads", "lengthMetres", "retracedMetres", "score", "outcome")}
                                       for c in candidates]
    if len(chosen) != 1:
        fail(f"expected one chosen connector candidate, found {len(chosen)}")
    else:
        attempt = [c for c in candidates if c.get("seconds") == chosen[0].get("seconds")]
        scored = [c["score"] for c in attempt if c.get("score") is not None]
        points = chosen[0].get("points") or []
        if chosen[0].get("targetLeg") != target_leg or not points or distance(tuple(points[-1]), connector_line[-1]) > 1:
            fail("the chosen candidate is not the connector that was driven")
        if not scored or chosen[0].get("score") != min(scored):
            fail(f"a better-ranked connector was offered but not chosen (scores {scored})")

    # 3. Rejoin onto the unchanged original route at the forward checkpoint.
    r_snap = snaps[rejoin]
    r_point = (r_snap["latitude"], r_snap["longitude"])
    summary.update(rejoin_seconds=r_snap["seconds"], rejoin_event=r_snap["coreEvent"],
                   rejoin_from_checkpoint_m=round(distance(r_point, target)))
    if r_snap["coreEvent"] != f"rejoined({target_leg})":
        fail(f"rejoined {r_snap['coreEvent']} rather than connector target {target_leg}")
    if distance(r_point, target) > 40 or project(r_point, legs[target_leg])[0] > 20:
        fail(f"rejoin position is not on the original route at checkpoint {target_leg}")

    # Safety announcements: heard in full, never cut off by the next direction.
    speech = report.get("speech", [])
    def announced(phrase, after, before):
        return [r for r in speech if phrase in r.get("text", "").lower() and after - 1 <= r.get("seconds", -1) <= before + 3]
    for phrase, after, before in [("missed a turn", d_snap["seconds"], d_snap["seconds"]),
                                  ("back on your practice route", r_snap["seconds"], r_snap["seconds"])]:
        found = announced(phrase, after, before)
        if not found:
            fail(f"no spoken '{phrase}' announcement around {after} s")
        elif any(r.get("outcome") == "cancelled" or not r.get("priority") for r in found):
            fail(f"the '{phrase}' announcement was cut off or not protected")
    summary["speech_outcomes"] = {r["text"][:40]: r.get("outcome") for r in speech if r.get("priority")}

    # 4. Remaining original sections driven in order to the finish.
    remaining = snaps[rejoin + 1:]
    stray = [s["seconds"] for s in remaining if separation(s) > CORRIDOR_METRES]
    if stray:
        fail(f"left the original route after rejoining at {stray[:5]} s")
    if any(s["traceStage"] != "remaining" for s in remaining):
        fail("unexpected trace stage after rejoin")
    leg_sequence = [target_leg]
    for s in remaining:
        if s["activeLeg"] != leg_sequence[-1]:
            leg_sequence.append(s["activeLeg"])
    if leg_sequence != list(range(target_leg, len(legs))):
        fail(f"remaining sections were not driven in order: {leg_sequence}")
    f_snap = snaps[finish]
    finish_gap = distance((f_snap["latitude"], f_snap["longitude"]), checkpoints[-1])
    summary.update(finish_seconds=f_snap["seconds"], finish_from_endpoint_m=round(finish_gap))
    if finish_gap > 25:
        fail(f"completion recorded {finish_gap:.0f} m from the finish")
    return failures, summary
