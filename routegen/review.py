"""Reviewer pass over Ready for Review routes, run at the owner's request.

The automated classification is only the first filter. This pass adds the
checks a person would make from the evidence before approving a route for
learners, picks a varied set per library, and records every decision with its
reasons. Approvals made here carry `reviewer` and `delegatedBy` so the record
says who looked: they are not field verification and not physical surveys.
"""
import datetime
import math

from .validate import READY, PASS, forbidden_flags
from .vehicles import VEHICLES

# Owner targets, 23 Dec 2026: 15 car routes per centre; motorcycle and lorry 6.
MAX_PER_VEHICLE = {"car": 15, "motorcycle": 6, "lorry": 6}
MAX_PER_LIBRARY = MAX_PER_VEHICLE["car"]
END_METRES = 60.0          # start and finish checkpoints must be at the centre
# Practice drive length by vehicle: car and motorcycle tests have about 30-40
# min on the road, a lorry or bus test about an hour.
MINUTES = {"car": (20, 45), "motorcycle": (20, 45), "lorry": (40, 80)}
MAX_SELF_REPEAT = 0.25     # share of its own roads a route may drive twice
MAX_SHARED = 0.5           # overlap allowed with a route already chosen
APP_VEHICLES = {"car", "motorcycle", "lorry"}


def _metres(a, b):
    lat = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 111_320, (a[1] - b[1]) * 111_320 * math.cos(lat))


def concerns(route, centre):
    """Reasons a reviewer would not approve this route, empty if none."""
    found = []
    if route.get("classification") != READY:
        found.append(f"classified {route.get('classification')}")
    if route.get("vehicle", "car") not in APP_VEHICLES:
        found.append(f"the app cannot navigate {route.get('vehicle')} routes yet")
    for c in route.get("checks", []):
        if c.get("outcome") == "fail" or (c.get("outcome") != PASS and c.get("blocking", True)):
            found.append(f"check not passed: {c.get('name')}")
    points = route.get("checkpoints") or []
    start = centre.get("start") or centre.get("approximate")
    if len(points) < 3:
        found.append("fewer than 3 checkpoints")
    elif start:
        for label, p in (("start", points[0]), ("finish", points[-1])):
            gap = _metres((p["latitude"], p["longitude"]), start)
            if gap > END_METRES:
                found.append(f"{label} checkpoint {gap:.0f} m from the centre")
    vehicle = route.get("vehicle", "car")
    low, high = MINUTES.get(vehicle, MINUTES["car"])
    minutes = (route.get("durationSeconds") or 0) / 60
    if not low <= minutes <= high:
        found.append(f"estimated {minutes:.0f} min, outside {low}-{high} min")
    if len(points) > 25:
        found.append(f"{len(points)} checkpoints; the app can send at most 25")
    if (route.get("selfOverlap") or 0) > MAX_SELF_REPEAT:
        found.append(f"repeats {route['selfOverlap']:.0%} of its own roads")
    s = route.get("situations") or {}
    if s.get("uTurns"):
        found.append(f"{s['uTurns']} U-turn(s)")
    # Learner lorry and bus drivers may use motorways; car and motorcycle learners may not.
    if vehicle != "lorry" and (s.get("roadClassMetres") or {}).get("motorway"):
        found.append("uses a motorway")
    # The validator's own rule: flags this vehicle may not use (lorries may use
    # motorways), ignoring restricted access on the centre's estate near the ends.
    if s.get("restrictedFlags"):
        bad = forbidden_flags({"restrictedFlags": [], "restrictedFromEndsMetres": None, **s},
                              VEHICLES.get(vehicle, VEHICLES["car"]))
        if bad:
            found.append("restricted roads away from the centre: " + ", ".join(bad))
    return found


def choose(routes, centre, limit=MAX_PER_LIBRARY):
    """Best-scoring acceptable routes that do not mostly repeat each other."""
    chosen, decisions = [], []
    for route in sorted(routes, key=lambda r: (-(r.get("score") or 0), r["id"])):
        if route.get("classification") != READY:
            continue
        why = concerns(route, centre)
        if not why:
            shared = [(other["id"], (route.get("overlaps") or {}).get(other["id"], 0)) for other in chosen]
            close = [f"{oid} ({v:.0%})" for oid, v in shared if v > MAX_SHARED]
            if close:
                why = ["shares over half its roads with " + ", ".join(close)]
            elif len(chosen) >= limit:
                why = [f"{limit} routes already chosen for this centre"]
        if why:
            decisions.append({"route": route, "approve": False, "reasons": why})
        else:
            chosen.append(route)
            decisions.append({"route": route, "approve": True, "reasons": []})
    return decisions


def decision_records(decisions, reviewer, delegated_by, at=None):
    """Approvals in the format the publication gate reads. Only approvals are
    written: a route left out is not rejected, it is simply not chosen."""
    at = at or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for d in decisions:
        if not d["approve"]:
            continue
        r = d["route"]
        out.append({"routeId": r["id"], "version": r["version"], "hash": r["contentHash"], "decision": "approve",
                    "at": at, "byOwner": True, "reviewer": reviewer, "delegatedBy": delegated_by,
                    "note": "Approved from the automated evidence and the reviewer checks in routegen/review.py; "
                            "not driven or surveyed."})
    return out
