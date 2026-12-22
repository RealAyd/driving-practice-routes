"""Publication gate. The only path from the candidate library to the app.

A route is published only if its latest review decision is an owner approval
of exactly this version, it is classified Ready for Review with every check
passing, and its validation is recent. Anything else is refused with a reason.
"""
import datetime
import json
import pathlib

from .validate import READY, PASS

MAX_VALIDATION_AGE_DAYS = 14
DECISIONS = {"approve", "reject", "request_changes", "suspend"}


def _when(text):
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)


# Vehicles the iOS app can navigate. The app always asks Mapbox for car options
# (no motorways, no vehicle size), so a lorry route would be rerouted off its
# motorway sections and could be sent under a low bridge between checkpoints.
APP_VEHICLES = {"car", "motorcycle"}


def gate(routes, decisions, today=None):
    today = today or datetime.datetime.now(datetime.timezone.utc)
    by_route = {}
    for d in sorted(decisions, key=lambda d: d.get("at", "")):
        if d.get("decision") in DECISIONS and d.get("routeId"):
            by_route.setdefault(d["routeId"], []).append(d)
    published, refused = [], []
    for route in routes:
        history = by_route.get(route["id"], [])
        if not history:
            continue
        latest = history[-1]
        if latest["decision"] != "approve":
            if any(h["decision"] == "approve" for h in history):
                refused.append({"id": route["id"], "reasons": [f"latest decision is {latest['decision']}"]})
            continue
        reasons = []
        if latest.get("byOwner") is not True:
            reasons.append("approval was not made by the library owner")
        if latest.get("hash") != route.get("contentHash") or latest.get("version") != route.get("version"):
            reasons.append(f"approval was for version {latest.get('version')}, current is {route.get('version')}")
        if route.get("vehicle", "car") not in APP_VEHICLES:
            reasons.append(f"the app cannot navigate {route['vehicle']} routes yet (it routes with car options)")
        if route.get("classification") != READY:
            reasons.append(f"classified {route.get('classification')}")
        blocking = [c["name"] for c in route.get("checks", [])
                    if c.get("outcome") == "fail" or (c.get("outcome") != PASS and c.get("blocking", True))]
        if blocking:
            reasons.append("blocking checks: " + ", ".join(blocking))
        checked = [_when(c["checkedAt"]) for c in route.get("checks", []) if c.get("checkedAt")]
        if not checked or (today - min(checked)).days > MAX_VALIDATION_AGE_DAYS:
            reasons.append(f"validation older than {MAX_VALIDATION_AGE_DAYS} days; regenerate or revalidate")
        if reasons:
            refused.append({"id": route["id"], "reasons": reasons})
        else:
            published.append({"route": route, "approval": latest})
    return published, refused


def seed(route):
    """The app's existing route seed format."""
    return {"title": route["title"], "checkpoints": [
        {"name": c["name"], "point": {"latitude": c["latitude"], "longitude": c["longitude"]}, "heading": c["heading"]}
        for c in route["checkpoints"]]}


def export_ios(published, centre, resources):
    """Write route seeds and a catalogue that keeps the hand-built pilot route."""
    resources = pathlib.Path(resources)
    catalogue_path = resources / "catalogue.json"
    catalogue = json.loads(catalogue_path.read_text())
    catalogue["routes"] = [r for r in catalogue["routes"] if not r["id"].startswith(centre["id"] + "-g")]
    for old in resources.glob(f"gen-{centre['id']}-g*.json"):
        old.unlink()
    for item in published:
        route = item["route"]
        resource = f"gen-{route['id']}"
        (resources / f"{resource}.json").write_text(json.dumps(seed(route), indent=1))
        minutes = round(route["durationSeconds"] / 60)
        catalogue["routes"].append({
            "id": route["id"], "centreId": centre["id"], "name": route["title"],
            "summary": f"About {minutes} min loop from the test centre. Version {route['version']}.",
            "resource": resource, "status": "approved_not_field_verified", "rehearsal": False})
    catalogue_path.write_text(json.dumps(catalogue, indent=2) + "\n")
    return catalogue
