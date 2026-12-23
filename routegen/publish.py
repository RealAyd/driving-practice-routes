"""Publication gate. The only path from the candidate library to the app.

A route is published only if its latest review decision is an owner approval
of exactly this version, it is classified Ready for Review with every check
passing, and its validation is recent. Anything else is refused with a reason.
"""
import datetime
import json
import pathlib

from .validate import READY, PASS
from .vehicles import VEHICLES

MAX_VALIDATION_AGE_DAYS = 14
DECISIONS = {"approve", "reject", "request_changes", "suspend"}


def _when(text):
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)


# Vehicles the iOS app can navigate. Since build 11 the app reads each route's
# vehicle profile from its seed and routes with the same restrictions the route
# was checked with (lorries: motorways allowed, height, width and weight).
APP_VEHICLES = {"car", "motorcycle", "lorry"}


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


def app_vehicle(key):
    """The vehicle profile the app routes with, from the generator's own profile."""
    v = VEHICLES[key]
    d = v.dimensions
    return {"kind": key, "avoidsMotorways": "motorway" in v.exclude.split(","),
            **({"maxHeightMetres": d["max_height"]} if "max_height" in d else {}),
            **({"maxWidthMetres": d["max_width"]} if "max_width" in d else {}),
            **({"maxWeightTonnes": d["max_weight"]} if "max_weight" in d else {})}


def seed(route):
    """The app's route seed: checkpoints plus the vehicle the route was checked for."""
    return {"title": route["title"], "vehicle": app_vehicle(route.get("vehicle", "car")), "checkpoints": [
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
            "resource": resource, "status": "approved_not_field_verified", "rehearsal": False,
            "vehicle": route.get("vehicle", "car")})
    catalogue_path.write_text(json.dumps(catalogue, indent=2) + "\n")
    return catalogue


VEHICLE_LABEL = {"car": "Car", "motorcycle": "Motorcycle", "lorry": "Lorry"}


def catalogue_centre(record):
    """A registry centre in the app's catalogue format."""
    lat, lon = record["approximate"]
    return {"id": record["id"], "name": record["name"], "address": record.get("address") or "",
            "postcode": record.get("postcode") or "", "latitude": lat, "longitude": lon,
            "locationNote": "Position approximate (published map position); not surveyed."}


def export_catalogue(published, registry, resources):
    """Replace every generated route in the app bundle with `published`.

    `published` is gate output across any number of libraries. Hand-built
    routes (the Brentwood pilot) and their centres are kept. Each route is
    listed under its registry centre, so a centre's car and motorcycle routes
    sit together, and its name says which vehicle it is for.
    """
    resources = pathlib.Path(resources)
    catalogue_path = resources / "catalogue.json"
    catalogue = json.loads(catalogue_path.read_text())
    for old in resources.glob("gen-*.json"):
        old.unlink()
    kept = [r for r in catalogue["routes"] if not r["resource"].startswith("gen-")]
    centres = {c["id"]: c for c in catalogue["centres"] if any(r["centreId"] == c["id"] for r in kept)}
    routes = list(kept)
    for item in sorted(published, key=lambda i: i["route"]["id"]):
        route = item["route"]
        centre_id = route["centreId"]
        if centre_id not in centres:
            centres[centre_id] = catalogue_centre(registry[centre_id])
        vehicle = route.get("vehicle", "car")
        resource = f"gen-{route['id']}"
        (resources / f"{resource}.json").write_text(json.dumps(seed(route), indent=1))
        minutes = round(route["durationSeconds"] / 60)
        prefix = "" if vehicle == "car" else f"{VEHICLE_LABEL[vehicle]} · "
        routes.append({
            "id": route["id"], "centreId": centre_id, "name": prefix + route["title"],
            "summary": f"{VEHICLE_LABEL[vehicle]} practice route. About {minutes} min from the test centre and back. "
                       f"Version {route['version']}; not driven to verify.",
            "resource": resource, "status": "approved_not_field_verified", "rehearsal": False, "vehicle": vehicle})
    # Centres with hand-built routes stay first, in their order: the app's
    # screenshot and rehearsal automation opens the first centre (Brentwood).
    pilots = [c["id"] for c in catalogue["centres"] if any(r["centreId"] == c["id"] for r in kept)]
    catalogue["centres"] = [centres[i] for i in pilots] + sorted(
        (c for i, c in centres.items() if i not in pilots), key=lambda c: c["name"])
    catalogue["routes"] = routes
    catalogue_path.write_text(json.dumps(catalogue, indent=2) + "\n")
    return catalogue
