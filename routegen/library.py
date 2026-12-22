"""Versioned route library on disk: route-library/<centre>/{library.json, routes/, versions/}."""
import json
import pathlib

from .generate import GENERATOR_VERSION
from .mapbox import now


def _read(path):
    return json.loads(path.read_text()) if path.exists() else None


def load_routes(root, centre_id):
    folder = pathlib.Path(root) / centre_id / "routes"
    return [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))] if folder.exists() else []


def write(root, generated, routes, request_log):
    centre = generated["centre"]
    base = pathlib.Path(root) / centre["id"]
    (base / "routes").mkdir(parents=True, exist_ok=True)
    (base / "versions").mkdir(exist_ok=True)
    for route in routes:
        path = base / "routes" / f"{route['id']}.json"
        previous = _read(path)
        if previous and previous.get("contentHash") == route.get("contentHash"):
            route["version"] = previous.get("version", 1)
        elif previous:
            route["version"] = previous.get("version", 1) + 1
            (base / "versions" / f"{route['id']}-v{previous.get('version', 1)}.json").write_text(json.dumps(previous, indent=1))
        else:
            route["version"] = 1
        route["generatedAt"] = now()
        path.write_text(json.dumps(route, indent=1))
    everything = load_routes(root, centre["id"])
    index = {
        "centre": {**centre, "start": [round(generated["start"][0], 6), round(generated["start"][1], 6)],
                   "startRoad": generated["startRoad"], "startSnapMetres": generated["startSnapMetres"]},
        "generatorVersion": GENERATOR_VERSION, "updatedAt": now(),
        "routes": [{k: r.get(k) for k in ("id", "title", "version", "contentHash", "classification", "score",
                                          "durationSeconds", "distanceMetres", "fieldVerified")} for r in everything],
        "statement": "Independent practice routes generated from Mapbox road data. Not official DVSA test routes. "
                     "Automated checks use routing data only; no route has been driven to verify it unless marked field verified.",
    }
    (base / "library.json").write_text(json.dumps(index, indent=1))
    append_log(root, centre["id"], request_log)
    return index


def append_log(root, library_id, request_log):
    """Add requests to the library's log, which also feeds the monthly budget."""
    base = pathlib.Path(root) / library_id
    base.mkdir(parents=True, exist_ok=True)
    log = _read(base / "requests-log.json") or []
    (base / "requests-log.json").write_text(json.dumps(log + request_log, indent=0))
