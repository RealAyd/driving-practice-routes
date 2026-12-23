"""Route analysis, the eight compulsory checks, classification and scoring.

A successful Mapbox calculation is evidence about routing data only; nothing
here is treated as physical road verification.
"""
from . import geo
from .mapbox import MapboxError, now
from .vehicles import CAR

TARGET_SECONDS = 1800
READY, INVESTIGATE, REJECTED = "ready_for_review", "needs_investigation", "rejected"
PASS, WARN, FAIL = "pass", "warn", "fail"
# Road classes unsuitable for a learner practice route.
UNSUITABLE = {"service", "track", "path", "pedestrian", "golf", "construction", "ferry"}
# Unsuitable road allowed at each end when it is the centre's own road.
CENTRE_ACCESS_METRES = 400.0
# Restricted-access roads ("access only", e.g. a business park's estate roads)
# within this distance of the start or finish are the way into the centre
# itself (Ipswich LGV, Ransomes Europark): every route must use them.
CENTRE_ESTATE_METRES = 1000.0
# A U-turn this close to the start or finish, on the centre's own road, is
# Mapbox turning round to reach the centre's point from the far side
# (Leeds, The Old Fire Station: 11 of 15 routes). On a test the examiner
# directs the candidate into the entrance, so it is a reviewer warning,
# not a rejection. Anywhere else a U-turn still rejects the route.
CENTRE_TURN_METRES = 60.0


def unsuitable_metres(analysis):
    """Unsuitable road classes, less the centre's own access road at each end."""
    access = analysis.get("centreAccessMetres", {})
    out = {k: v - access.get(k, 0) for k, v in analysis["roadClassMetres"].items() if k in UNSUITABLE}
    return {k: v for k, v in out.items() if v > 0}
RESTRICTED_FLAGS = {"restricted", "toll", "motorway", "ferry"}
ROUNDABOUT_TYPES = {"roundabout", "rotary", "roundabout turn"}
TURN_TYPES = {"turn", "end of road", "fork", "merge", "on ramp", "off ramp"}


def geometry_of(route):
    return [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]


def steps_of(route):
    return [s for leg in route["legs"] for s in leg["steps"]]


def _mph(entry):
    if not isinstance(entry, dict) or "speed" not in entry:
        return None
    speed = entry["speed"]
    return speed if entry.get("unit") == "mph" else speed * 0.621371


def analyse(route):
    """Driving situations, road classes and speed limits from a Mapbox route."""
    steps = steps_of(route)
    roundabouts = signals = stops = give_ways = rail = lefts = rights = uturns = centre_uturns = 0
    line_points = (route.get("geometry") or {}).get("coordinates") or []
    ends = [(line_points[0][1], line_points[0][0]), (line_points[-1][1], line_points[-1][0])] if line_points else []
    start_road = next((s.get("name") for s in steps if s.get("name")), "")
    classes, names, restricted, restricted_at = {}, {}, set(), []
    for step in steps:
        m = step["maneuver"]
        kind, modifier = m.get("type", ""), m.get("modifier", "") or ""
        if kind in ROUNDABOUT_TYPES:
            roundabouts += 1
        if kind == "uturn" or modifier == "uturn":
            where = m.get("location")
            near_centre = bool(where and ends and start_road and step.get("name") == start_road and
                               min(geo.distance((where[1], where[0]), e) for e in ends) <= CENTRE_TURN_METRES)
            if near_centre:
                centre_uturns += 1
            else:
                uturns += 1
        elif kind in TURN_TYPES and "left" in modifier:
            lefts += 1
        elif kind in TURN_TYPES and "right" in modifier:
            rights += 1
        first = (step.get("intersections") or [{}])[0]
        road_class = (first.get("mapbox_streets_v8") or {}).get("class", "unknown")
        classes[road_class] = classes.get(road_class, 0) + step.get("distance", 0)
        if step.get("name"):
            names[step["name"]] = names.get(step["name"], 0) + step.get("distance", 0)
        for x in step.get("intersections") or []:
            signals += 1 if x.get("traffic_signal") else 0
            stops += 1 if x.get("stop_sign") else 0
            give_ways += 1 if x.get("yield_sign") else 0
            rail += 1 if x.get("railway_crossing") else 0
            restricted |= RESTRICTED_FLAGS.intersection(x.get("classes") or [])
            if "restricted" in (x.get("classes") or []) and x.get("location"):
                restricted_at.append((x["location"][1], x["location"][0]))
    # The start and finish on the centre's own road cannot be avoided: a test
    # centre on an estate access road (Isleworth, Fleming Way) is reached by it.
    access = {}
    start_name = steps[0].get("name") if steps else None
    for run in (steps, list(reversed(steps))):
        metres = 0.0
        for step in run:
            if not start_name or step.get("name") != start_name or metres > CENTRE_ACCESS_METRES:
                break
            first = (step.get("intersections") or [{}])[0]
            road_class = (first.get("mapbox_streets_v8") or {}).get("class", "unknown")
            take = min(step.get("distance", 0), CENTRE_ACCESS_METRES - metres)
            metres += step.get("distance", 0)
            if road_class in UNSUITABLE:
                access[road_class] = access.get(road_class, 0) + take
    # How far from the nearer end of the route the furthest restricted-access
    # junction is: all of them close to the centre means its own estate roads.
    restricted_from_ends = None
    if restricted_at:
        line = geometry_of(route)
        total = geo.length(line)
        restricted_from_ends = round(max(min(along, total - along)
                                         for along in (geo.project(p, line)[1] for p in restricted_at)))
    # Limited-access street beyond the centre's estate (the stretch within
    # CENTRE_ESTATE_METRES of either end is the way in and out).
    total_steps = sum(s.get("distance", 0) for s in steps)
    along, limited_away = 0.0, 0.0
    for step in steps:
        first = (step.get("intersections") or [{}])[0]
        length = step.get("distance", 0)
        if (first.get("mapbox_streets_v8") or {}).get("class") == "street_limited":
            lo, hi = max(along, CENTRE_ESTATE_METRES), min(along + length, total_steps - CENTRE_ESTATE_METRES)
            limited_away += max(0.0, hi - lo)
        along += length
    bands, unknown_speed = {}, 0.0
    for leg in route["legs"]:
        annotation = leg.get("annotation") or {}
        for metres, limit in zip(annotation.get("distance", []), annotation.get("maxspeed", [])):
            mph = _mph(limit)
            if mph is None:
                unknown_speed += metres
            else:
                band = int(round(mph / 10.0) * 10)
                bands[band] = bands.get(band, 0) + metres
    return {
        "roundabouts": roundabouts, "trafficSignals": signals, "stopSigns": stops, "giveWaySigns": give_ways,
        "railwayCrossings": rail, "leftTurns": lefts, "rightTurns": rights, "uTurns": uturns,
        "centreUTurns": centre_uturns, "startRoad": start_road,
        "roadClassMetres": {k: round(v) for k, v in sorted(classes.items(), key=lambda kv: -kv[1])},
        "centreAccessMetres": {k: round(v) for k, v in access.items()},
        "speedLimitMetres": {f"{k} mph": round(v) for k, v in sorted(bands.items())},
        "unknownSpeedLimitMetres": round(unknown_speed),
        "highSpeedMetres": round(sum(v for k, v in bands.items() if k >= 50)),
        "restrictedFlags": sorted(restricted),
        "restrictedFromEndsMetres": restricted_from_ends,
        "streetLimitedAwayMetres": round(limited_away),
        "mainRoads": [n for n, _ in sorted(names.items(), key=lambda kv: -kv[1])][:6],
    }


def steps_for_display(route):
    out = []
    for step in steps_of(route):
        m = step["maneuver"]
        out.append({"instruction": m.get("instruction", ""), "name": step.get("name", ""),
                    "type": m.get("type", ""), "modifier": m.get("modifier", ""),
                    "distance": round(step.get("distance", 0)), "duration": round(step.get("duration", 0)),
                    "location": [round(m["location"][1], 6), round(m["location"][0], 6)]})
    return out


# Warnings a reviewer may accept with the evidence in view. Any other warning
# is unresolved uncertainty (live roadworks, weak recovery, access doubts) and
# blocks approval, as does every failure.
ADVISORY = {"similarity", "suitability", "duration"}


def check(check_id, name, outcome, detail, source, at=None):
    return {"id": check_id, "name": name, "outcome": outcome, "detail": detail, "source": source,
            "checkedAt": at or now(), "blocking": outcome == FAIL or (outcome == WARN and check_id not in ADVISORY)}


DIRECTIONS_SOURCE = "Mapbox Directions API v5, mapbox/driving with the app's options (exclude motorway, toll, ferry; no U-turns at waypoints)"


def check_geometry(route, waypoints, at):
    line = geometry_of(route)
    problems = []
    if len(line) < 2 or route.get("distance", 0) <= 0:
        problems.append("no route geometry")
    legs = route["legs"]
    for i, leg in enumerate(legs):
        if leg.get("distance", 0) < 10:
            problems.append(f"section {i + 1} shorter than 10 m")
    snapped = [w.get("distance", 0) for w in waypoints]
    if snapped and max(snapped) > 25:
        problems.append(f"a checkpoint snapped {max(snapped):.0f} m to the road (app allows 25 m)")
    gaps = []
    for a, b in zip(legs, legs[1:]):
        end = a["steps"][-1]["maneuver"]["location"]
        start = b["steps"][0]["maneuver"]["location"]
        gaps.append(geo.distance((end[1], end[0]), (start[1], start[0])))
    if gaps and max(gaps) > 3:
        problems.append(f"sections do not connect ({max(gaps):.1f} m gap)")
    detail = "; ".join(problems) or (f"{len(line)} geometry points over {len(legs)} connected sections; "
                                     f"largest checkpoint snap {max(snapped or [0]):.1f} m")
    return check("geometry", "Valid driving geometry on connected roads", FAIL if problems else PASS, detail, DIRECTIONS_SOURCE, at)


def estate_access_only(analysis):
    """Restricted access only on the centre's own estate roads near the ends."""
    far = analysis.get("restrictedFromEndsMetres")
    return far is not None and far <= CENTRE_ESTATE_METRES


def forbidden_flags(analysis, vehicle=CAR):
    """Road flags this vehicle must not use (lorries may use motorways). A
    restricted-access road used only next to the centre is its way in."""
    flags = set(analysis["restrictedFlags"]) & vehicle.forbidden_flags
    if estate_access_only(analysis):
        flags.discard("restricted")
    return sorted(flags)


def check_restrictions(analysis, at, vehicle=CAR):
    problems, warnings, notes = [], [], []
    if analysis["uTurns"]:
        problems.append(f"{analysis['uTurns']} U-turn manoeuvre(s)")
    if analysis.get("centreUTurns"):
        warnings.append(f"{analysis['centreUTurns']} U-turn(s) within {int(CENTRE_TURN_METRES)} m of the centre on "
                        f"{analysis.get('startRoad') or 'its own road'}: check which side the entrance is on")
    if forbidden_flags(analysis, vehicle):
        problems.append("passes road flagged " + ", ".join(forbidden_flags(analysis, vehicle)))
    if "restricted" in analysis["restrictedFlags"] and estate_access_only(analysis):
        notes.append(f"restricted-access roads only within {analysis['restrictedFromEndsMetres']} m of the centre "
                     "(the centre's own estate or access roads)")
    allowed = sorted(set(analysis["restrictedFlags"]) - vehicle.forbidden_flags)
    if allowed:
        notes.append("uses " + ", ".join(allowed) + f" (allowed for {vehicle.label.lower()} learners)")
    unsuitable = unsuitable_metres(analysis)
    if analysis.get("centreAccessMetres"):
        # A note for the reviewer, not a warning: every route has to leave and
        # rejoin the centre, so this alone must not hold a route back.
        notes.append("starts and finishes on the centre's own access road ("
                        + ", ".join(f"{k} {v} m" for k, v in analysis["centreAccessMetres"].items()) + ")")
    if sum(unsuitable.values()) > 150:
        problems.append("unsuitable road classes: " + ", ".join(f"{k} {v} m" for k, v in unsuitable.items()))
    elif unsuitable:
        warnings.append("short unsuitable section: " + ", ".join(f"{k} {v} m" for k, v in unsuitable.items()))
    limited = analysis["roadClassMetres"].get("street_limited", 0)
    if limited > 0:
        away = analysis.get("streetLimitedAwayMetres", limited)  # older analyses: treat all as away
        if away > 0:
            warnings.append(f"{limited} m of limited-access street ({away} m away from the centre)")
        else:
            notes.append(f"{limited} m of limited-access street, all within {int(CENTRE_ESTATE_METRES)} m of the centre")
    outcome = FAIL if problems else WARN if warnings else PASS
    detail = "; ".join(problems + warnings) or (
        "No U-turns, " + ", ".join(sorted(vehicle.forbidden_flags)) + " or service roads in the routing data")
    if notes:
        detail += "; note: " + "; ".join(notes)
    return check("restrictions", "Turn, access and direction restrictions", outcome, detail,
                 vehicle.source() + "; restrictions as encoded in Mapbox road data (not a site survey)", at)


def check_duration(route, at, vehicle=CAR):
    seconds, metres = route["duration"], route["distance"]
    minutes = seconds / 60
    (lo, hi), (wlo, whi) = vehicle.duration_pass, vehicle.duration_warn
    outcome = PASS if lo <= minutes <= hi else WARN if wlo <= minutes <= whi else FAIL
    return check("duration", "Estimated duration and distance", outcome,
                 f"{minutes:.0f} min, {metres / 1609.344:.1f} miles (target about {vehicle.target_seconds // 60} min; "
                 "free-flow estimate, real traffic varies)",
                 vehicle.source(), at)


def check_suitability(analysis, at):
    classes = analysis["roadClassMetres"]
    total = sum(classes.values()) or 1
    distinct_classes = len([k for k, v in classes.items() if k not in ("unknown",) and v > 200])
    distinct_speeds = len([k for k, v in analysis["speedLimitMetres"].items() if v > 300])
    turns = analysis["leftTurns"] + analysis["rightTurns"]
    notes = [f"{analysis['roundabouts']} roundabouts", f"{analysis['trafficSignals']} signal-controlled junctions",
             f"{turns} turns", f"{distinct_speeds} speed-limit bands", f"{distinct_classes} road classes"]
    warnings = []
    if analysis["roundabouts"] == 0:
        warnings.append("no roundabouts")
    if turns < 6:
        warnings.append("few turns")
    if distinct_speeds < 2 and distinct_classes < 2:
        warnings.append("little variety in road type or speed limit")
    if classes.get("unknown", 0) / total > 0.3:
        warnings.append("road class unknown for over 30% of the route")
    detail = ", ".join(notes) + ("; " + "; ".join(warnings) if warnings else "")
    return check("suitability", "Road types and driving situations", WARN if warnings else PASS, detail,
                 DIRECTIONS_SOURCE + "; road class from mapbox-streets-v8, speed limits from maxspeed annotations", at)


def check_closures(mapbox, checkpoints, bearings, at):
    """Live closures and incidents from Mapbox traffic data on the same waypoints.
    If the traffic profile refuses the full waypoint list, check it in short chunks."""
    source = "Mapbox Directions API v5, mapbox/driving-traffic incidents and closures"
    def request(idx):
        return mapbox.directions([checkpoints[j] for j in idx], profile="driving-traffic",
                                 bearings=[bearings[j] for j in idx], radiuses=[25] * len(idx),
                                 extra={"annotations": "closure"})
    bodies, failures = [], []
    try:
        bodies.append(request(list(range(len(checkpoints)))))
    except MapboxError:
        for i in range(0, len(checkpoints) - 1, 2):
            try:
                bodies.append(request(list(range(i, min(i + 3, len(checkpoints))))))
            except MapboxError as error:
                failures.append(str(error)[:160])
    incidents, closures = [], 0
    for body in bodies:
        for leg in body["routes"][0]["legs"]:
            closures += len(leg.get("closures") or [])
            for incident in leg.get("incidents") or []:
                incidents.append({"type": incident.get("type"), "description": (incident.get("description") or "")[:160],
                                  "start": incident.get("start_time"), "end": incident.get("end_time")})
    return _closure_result(incidents, closures, failures, source, at)


def _closure_result(incidents, closures, failures, source, at):
    limits = "UK street-works registers (e.g. one.network) are not consulted; recheck before driving"
    if failures:
        return check("closures", "Closures and roadworks", WARN, "Traffic data unavailable: " + "; ".join(failures[:2]) + ". " + limits, source, at) | {"incidents": incidents}
    if closures or incidents:
        kinds = ", ".join(sorted({i["type"] or "incident" for i in incidents})) or "closure"
        return check("closures", "Closures and roadworks", WARN,
                     f"{closures} closed segment(s) and {len(incidents)} incident(s) reported ({kinds}). {limits}", source, at) | {"incidents": incidents}
    return check("closures", "Closures and roadworks", PASS, f"No closures or incidents in Mapbox traffic data at check time. {limits}", source, at) | {"incidents": []}


def reproduction(original, reproduced):
    a, b = geometry_of(original), geometry_of(reproduced)
    return min(geo.overlap(a, b), geo.overlap(b, a)), abs(reproduced["distance"] - original["distance"]) / max(1, original["distance"])


def check_app(original, reproduced, waypoints, checkpoints, at):
    problems = []
    if len(checkpoints) > 25:
        problems.append(f"{len(checkpoints)} checkpoints (Mapbox limit 25)")
    if len(waypoints) != len(checkpoints):
        problems.append("Mapbox returned a different number of waypoints")
    snaps = [w.get("distance", 0) for w in waypoints]
    if snaps and max(snaps) > 25:
        problems.append(f"checkpoint snapped {max(snaps):.0f} m (app refuses above 25 m)")
    match, length_change = reproduction(original, reproduced)
    if match < 0.97 or length_change > 0.03:
        problems.append(f"checkpoints reproduce only {match:.0%} of the route ({length_change:.1%} length change)")
    for i, leg in enumerate(reproduced["legs"]):
        if leg["distance"] <= 10:
            problems.append(f"section {i + 1} too short for the app")
    detail = "; ".join(problems) or (f"{len(checkpoints)} checkpoints with headings reproduce {match:.0%} of the route "
                                     f"({length_change:.1%} length change); every snap within {max(snaps or [0]):.1f} m")
    return check("app", "Valid for the iOS navigation engine", FAIL if problems else PASS, detail,
                 DIRECTIONS_SOURCE + "; replays the app's waypoint, heading and snapping rules", at)


def recovery_targets(leg_offsets, total, along):
    """Same rule as PracticeSession.recoveryTargets: forward boundaries at least
    100 m ahead that leave at least 200 m of route."""
    return [i for i, off in enumerate(leg_offsets) if i > 0 and off - along >= 100 and total - off >= 200]


def probe_missed_turns(mapbox, route, checkpoints, headings, leg_offsets, at, limit=4):
    """At real junctions on the route, take a different legal exit and ask Mapbox
    for a connector to the next forward checkpoint, checked like the app does."""
    line = geometry_of(route)
    total = geo.length(line)
    junctions = []
    for step in steps_of(route):
        m = step["maneuver"]
        if m.get("type") not in TURN_TYPES | ROUNDABOUT_TYPES:
            continue
        x = (step.get("intersections") or [None])[0]
        if not x or len(x.get("bearings", [])) < 3:
            continue
        loc = (m["location"][1], m["location"][0])
        _, along, _ = geo.project(loc, line)
        if along < 300 or total - along < 500:
            continue
        taken = x["bearings"][x["out"]] if "out" in x else None
        back = x["bearings"][x["in"]] if "in" in x else None
        exits = [b for i, b in enumerate(x["bearings"]) if x.get("entry", [True] * 99)[i]
                 and taken is not None and geo.angle_difference(b, taken) > 30
                 and (back is None or geo.angle_difference(b, back) > 20)]
        if exits:
            junctions.append((along, loc, exits[0], m.get("instruction", "")))
    if len(junctions) > limit:
        stride = len(junctions) / limit
        junctions = [junctions[int(i * stride)] for i in range(limit)]
    probes = []
    for along, loc, exit_bearing, instruction in junctions:
        origin = geo.destination(loc, exit_bearing, 60)
        targets = recovery_targets(leg_offsets, total, along)
        if not targets:
            probes.append({"at": [round(loc[0], 6), round(loc[1], 6)], "missedInstruction": instruction, "ok": False,
                           "reason": "no forward checkpoint left"})
            continue
        result = {"at": [round(loc[0], 6), round(loc[1], 6)], "missedInstruction": instruction,
                  "wrongExitBearing": round(exit_bearing), "ok": False, "attempts": []}
        # Like the app: try up to three forward checkpoints, keep the first acceptable connector.
        for target in targets[:3]:
            try:
                body = mapbox.directions([origin, checkpoints[target]], bearings=[exit_bearing, headings[target]], radiuses=[30, 20])
            except MapboxError as error:
                result["attempts"].append({"targetCheckpoint": target, "reason": str(error)[:120]})
                continue
            connector = body["routes"][0]
            cline = geometry_of(connector)
            uturn = any(s["maneuver"].get("type") == "uturn" or s["maneuver"].get("modifier") == "uturn" for s in steps_of(connector))
            end_gap = geo.distance(cline[-1], checkpoints[target])
            approach = next((p for p in reversed(cline) if geo.distance(p, cline[-1]) >= 15), cline[0])
            heading_error = geo.angle_difference(geo.bearing(approach, cline[-1]), headings[target])
            start_gap = geo.distance(cline[0], origin)
            reasons = [r for r, bad in [("U-turn", uturn), (f"ends {end_gap:.0f} m from checkpoint", end_gap > 15),
                                        (f"approach {heading_error:.0f}° off", heading_error > 50),
                                        ("over 20 min", connector["duration"] > 1200), (f"starts {start_gap:.0f} m away", start_gap > 40)] if bad]
            result["attempts"].append({"targetCheckpoint": target, "reason": "; ".join(reasons) or "accepted"})
            if not reasons:
                result.update(ok=True, targetCheckpoint=target, reason=f"legal forward connector to checkpoint {target}",
                              connectorSeconds=round(connector["duration"]), connectorMetres=round(connector["distance"]),
                              connector=geo.encode_polyline(cline))
                break
        if not result["ok"]:
            result["reason"] = "no acceptable connector: " + " | ".join(a["reason"] for a in result["attempts"])
        probes.append(result)
    return probes


def check_recovery(probes, leg_offsets, total, at, vehicle=CAR):
    gaps = [b - a for a, b in zip(leg_offsets, leg_offsets[1:] + [total])]
    biggest = max(gaps) if gaps else total
    passed = sum(1 for p in probes if p.get("ok"))
    detail = f"{passed}/{len(probes)} simulated missed turns found a legal forward connector; largest gap between reconnection points {biggest / 1000:.1f} km"
    if not probes:
        outcome, detail = FAIL, "No junction suitable for a missed-turn test. " + detail
    elif passed / len(probes) >= 0.75 and biggest <= vehicle.recovery_gap:
        outcome = PASS
    elif passed / len(probes) >= 0.5:
        outcome = WARN
    else:
        outcome = FAIL
    return check("recovery", "Forward reconnection after a missed turn", outcome, detail,
                 DIRECTIONS_SOURCE + "; wrong exits taken from Mapbox intersection data, judged by the app's connector rules", at)


def check_similarity(route_id, overlaps, self_share, at, duplicate_of=None):
    worst = max(overlaps.values(), default=0.0)
    worst_id = max(overlaps, key=overlaps.get) if overlaps else None
    notes = [f"repeats {self_share:.0%} of its own roads"]
    if worst_id:
        notes.append(f"shares {worst:.0%} with {worst_id}")
    if duplicate_of:
        outcome = FAIL
        notes.append(f"near-duplicate of higher-scoring {duplicate_of}")
    elif self_share > 0.25:
        outcome = FAIL
    elif worst > 0.7 or self_share > 0.10:
        outcome = WARN
    else:
        outcome = PASS
    return check("similarity", "Similarity to other routes and self-repetition", outcome, "; ".join(notes),
                 "Computed from route geometries (25 m sampling, 20 m match radius)", at)


def classify(checks):
    """Rejected on any failure; Needs Investigation on a blocking warning;
    otherwise Ready for Review, listing any advisory warnings for the reviewer."""
    outcomes = [c["outcome"] for c in checks]
    if FAIL in outcomes:
        return REJECTED, [f"{c['name']}: {c['detail']}" for c in checks if c["outcome"] == FAIL]
    blocking = [c for c in checks if c["outcome"] == WARN and c.get("blocking", True)]
    if blocking:
        return INVESTIGATE, [f"{c['name']}: {c['detail']}" for c in blocking]
    return READY, [f"Advisory · {c['name']}: {c['detail']}" for c in checks if c["outcome"] == WARN]


def score(route, analysis, probes, max_overlap, self_share, target_minutes=30):
    minutes = route["duration"] / 60
    fit = max(0.0, 1 - abs(minutes - target_minutes) / (target_minutes / 2))
    turns = analysis["leftTurns"] + analysis["rightTurns"]
    speeds = len([v for v in analysis["speedLimitMetres"].values() if v > 300])
    classes = len([k for k, v in analysis["roadClassMetres"].items() if k != "unknown" and v > 200])
    variety = (min(analysis["roundabouts"], 4) / 4 * 10 + min(analysis["trafficSignals"], 4) / 4 * 5
               + min(turns, 15) / 15 * 8 + min(speeds, 3) / 3 * 6 + min(classes, 4) / 4 * 6)
    recovery = (sum(1 for p in probes if p.get("ok")) / len(probes) * 15) if probes else 0
    total = fit * 25 + variety + recovery + (1 - max_overlap) * 25 - self_share * 40
    return round(max(0.0, min(100.0, total)), 1)
