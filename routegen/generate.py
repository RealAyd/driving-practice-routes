"""Generate candidate practice routes around a driving test centre from real
Mapbox driving directions. Routes start and finish at the centre's road."""
import hashlib
import json
import re

from . import geo, validate as v
from .mapbox import MapboxError, now
from .vehicles import CAR, VEHICLES

GENERATOR_VERSION = "1.3"
# Every loop leaves and returns past the centre; that shared stretch does not
# count as repetition or as similarity between routes.
CENTRE_ZONE = 800.0
def centre_for_generation(centre_id, vehicle=CAR):
    """The centre's record from the registry; only complete, active centres
    with on-road tests for this vehicle."""
    from . import centres
    for record in centres.load():
        if record["id"] == centre_id:
            if not centres.generation_ready(record, vehicle.key):
                raise ValueError(f"{centre_id} is not ready for {vehicle.key} route generation "
                                 f"(status {record['status']}, test types {record.get('testTypes')})")
            return centres.as_generator_centre(record)
    raise KeyError(f"{centre_id} is not in the test centre registry")


# Preferred road classes for loop via-points: through roads, not cul-de-sacs.
VIA_CLASSES = ["secondary", "tertiary", "primary", "trunk", "street"]


# Mapbox abbreviates street types ("Merebank Rd", "Kings Weston Ln").
_ROAD_WORDS = {"road": "rd", "lane": "ln", "street": "st", "saint": "st", "avenue": "ave", "av": "ave",
               "drive": "dr", "crescent": "cres", "cr": "cres", "close": "cl", "court": "ct", "place": "pl",
               "square": "sq", "terrace": "ter", "terr": "ter", "gardens": "gdns", "grove": "gr", "gro": "gr",
               "park": "pk", "parade": "pde", "parkway": "pkwy", "pky": "pkwy", "highway": "hwy",
               "boulevard": "blvd", "approach": "appr", "circus": "cir", "circle": "cir", "mount": "mt",
               "point": "pt", "heights": "hts", "green": "grn", "walk": "wlk", "view": "vw", "bridge": "br",
               "brg": "br", "expressway": "expy", "industrial": "ind", "estate": "est", "centre": "ctr",
               "north": "n", "south": "s", "east": "e", "west": "w", "upper": "upr", "lower": "lwr",
               "great": "gt", "little": "lt"}


def _road_key(name):
    """Road names compared without case, punctuation or abbreviation."""
    words = re.sub(r"[^a-z0-9 ]+", " ", re.sub(r"['\u2018\u2019`]", "", (name or "").lower())).split()
    return " ".join(_ROAD_WORDS.get(w, w) for w in words)


def snap(mapbox, point, road=None):
    """Start position: the nearest point on the centre's own road when known,
    otherwise the nearest drivable road. Returns (point, road name, metres moved)."""
    named, seen = [], {}
    if road:
        want = _road_key(road)
        # One Tilequery returns at most 50 road features; on a business estate
        # those can all be service roads and paths nearer than the named road.
        # Look again from four points around the centre before giving up.
        for centre in [point] + [geo.destination(point, b, 200) for b in (0, 90, 180, 270)]:
            try:
                body = mapbox.tilequery(centre, radius=400, limit=50)
            except MapboxError:
                continue
            for f in body.get("features", []):
                name = f.get("properties", {}).get("name")
                if name and f.get("geometry", {}).get("type") == "Point":
                    lon, lat = f["geometry"]["coordinates"]
                    seen[name] = min(seen.get(name, 1e9), round(geo.distance(point, (lat, lon))))
            # Mapbox may hold a Welsh or Gaelic street under name_cy/name_gd,
            # or a numbered road under ref.
            named += [f for f in body.get("features", []) if f.get("geometry", {}).get("type") == "Point"
                      and want in {_road_key(v) for k, v in f.get("properties", {}).items()
                                   if isinstance(v, str) and (k == "ref" or k == "name" or k.startswith("name_"))}]
            if named:
                break
        if named:
            def at(f):
                lon, lat = f["geometry"]["coordinates"]
                return (lat, lon)
            best = min(named, key=lambda f: geo.distance(point, at(f)))
            if geo.distance(point, at(best)) <= 600:
                point = at(best)
            else:
                named = []
    body = mapbox.directions([point, geo.destination(point, 90, 500)])
    w = body["waypoints"][0]
    if road and not named and _road_key(w.get("name", "")) != _road_key(road):
        # Starting on a different road would put every route in the wrong place.
        raise ValueError(f"Mapbox has no road named {road!r} within 600 m of the centre; the nearest is "
                         f"{w.get('name', '')!r}. Named roads Mapbox returned nearby (metres): "
                         f"{dict(sorted(seen.items(), key=lambda kv: kv[1])[:12])}. Check the registry `road` before generating.")
    return (w["location"][1], w["location"][0]), w.get("name", ""), round(w.get("distance", 0), 1)


def via_point(mapbox, point, roads=None):
    """A point on a through road near `point`, or None when there is no road
    within 600 m (open water, moorland). OpenStreetMap through roads are used
    when available; Mapbox Tilequery covers plain streets."""
    if roads is not None:
        found = roads.nearest(point, VIA_CLASSES)
        if found is not None:
            return found
    try:
        body = mapbox.tilequery(point, radius=600, limit=30)
    except MapboxError:
        return point
    best = None
    for feature in body.get("features", []):
        cls = feature.get("properties", {}).get("class")
        if cls not in VIA_CLASSES or feature.get("geometry", {}).get("type") != "Point":
            continue
        dist = feature["properties"].get("tilequery", {}).get("distance", 1e9)
        rank = (VIA_CLASSES.index(cls) > 3, dist)  # through roads first, then plain streets
        if best is None or rank < best[0]:
            lon, lat = feature["geometry"]["coordinates"]
            best = (rank, (lat, lon))
    return best[1] if best else None


def via_towards(mapbox, start, bearing, radius, roads=None):
    """A via point on this bearing, pulled back towards the start until it
    reaches a road. Near a coast or estuary the full radius can be water, and
    Mapbox rejects the whole loop if one via point has no road (NoSegment)."""
    for fraction in (1.0, 0.7, 0.45):
        via = via_point(mapbox, geo.destination(start, bearing, radius * fraction), roads)
        if via is not None:
            return via
    # Still water: turn towards land. Duplicate loops this produces are caught
    # by the similarity check like any other.
    for turn in (35, -35, 70, -70):
        via = via_point(mapbox, geo.destination(start, bearing + turn, radius * 0.7), roads)
        if via is not None:
            return via
    raise MapboxError(f"NoRoad: no road within 600 m on bearing {round(bearing) % 360}")


def build_loop(mapbox, start, theta, radius, spread, roads=None):
    """spread > 0: two via points either side of the bearing; spread < 0: three
    via points (a rounder loop that tends to repeat less)."""
    if spread > 0:
        bearings = [theta - spread, theta + spread]
    else:
        bearings = [theta + spread, theta, theta - spread]
    vias = [via_towards(mapbox, start, b, radius, roads) for b in bearings]
    body = mapbox.directions([start, *vias, start], radiuses=[25] + [60] * len(vias) + [25])
    return body["routes"][0], vias


def loop_near_target(mapbox, start, theta, spread, target=v.TARGET_SECONDS, start_radius=2600.0, max_radius=7000.0,
                     roads=None):
    radius, best = start_radius, None
    for _ in range(4):
        route, vias = build_loop(mapbox, start, theta, radius, spread, roads)
        fit = abs(route["duration"] - target) / target
        if best is None or fit < best[0]:
            best = (fit, route, vias, radius)
        if fit <= 0.12:
            break
        radius = min(max_radius, max(900.0, radius * (target / route["duration"]) ** 0.9))
    return best


def place_checkpoints(route, spacing=1000.0, extra=()):
    """Checkpoints along the route, kept clear of junctions and roundabouts so
    each section boundary sits on a plain stretch of road."""
    line = v.geometry_of(route)
    total = geo.length(line)
    blocked = []
    for step in v.steps_of(route):
        loc = step["maneuver"]["location"]
        _, along, _ = geo.project((loc[1], loc[0]), line)
        # A roundabout step runs on to the next manoeuvre, which may be kilometres
        # away; block only the roundabout itself.
        span = min(200, step.get("distance", 0)) if step["maneuver"].get("type") in v.ROUNDABOUT_TYPES else 0
        blocked.append((along - 45, along + span + 45))
    count = min(22 - len(extra), max(2, round(total / spacing)))
    chosen = []
    # Extra checkpoints pin the route where the app's request would otherwise
    # diverge; they take priority over the regular spacing.
    for target, gap in [(e, 120) for e in extra] + [(total * i / count, 250) for i in range(1, count)]:
        for shift in [0] + [s for k in range(1, 25) for s in (10 * k, -10 * k)]:
            along = target + shift
            if 150 < along < total - 150 and not any(a <= along <= b for a, b in blocked) \
                    and all(abs(along - c) > gap for c in chosen):
                chosen.append(along)
                break
    points = [line[0]]
    headings = [geo.bearing(line[0], geo.point_at(line, 20)[0])]
    for along in sorted(chosen):
        p, b = geo.point_at(line, along)
        points.append(p)
        headings.append(b)
    points.append(line[-1])
    headings.append(geo.point_at(line, total - 1)[1])
    return points, headings, sorted(chosen)


def divergence(original, reproduced, radius=25.0):
    """Along-distance on the original route where the reproduction first departs."""
    rep = v.geometry_of(reproduced)
    index = geo.GridIndex(geo.densify(rep, 10))
    for p, along in geo.densify(v.geometry_of(original), 25):
        if next(index.near(p, radius), None) is None:
            return along
    return None


def reproduce(mapbox, route):
    """Checkpoints that make the app's own route request return this route."""
    extra = []
    for _ in range(5):
        points, headings, alongs = place_checkpoints(route, extra=extra)
        body = mapbox.directions(points, bearings=headings, radiuses=[20] * len(points))
        reproduced = body["routes"][0]
        match, change = v.reproduction(route, reproduced)
        if match >= 0.97 and change <= 0.03:
            return points, headings, body
        split = divergence(route, reproduced)
        if split is None or len(points) >= 25:
            return points, headings, body
        extra.append(max(160.0, split - 120))
    return points, headings, body


def route_title(analysis, start_road):
    key = lambda name: "".join(ch for ch in name.lower() if ch.isalnum())
    roads, seen = [], {key(start_road or "")}
    for road in analysis["mainRoads"]:
        if road and key(road) not in seen:
            seen.add(key(road))
            roads.append(road)
    return " and ".join(roads[:2]) if roads else "Local roads"


def content_hash(checkpoints, headings):
    """Identity of a route version: its checkpoints exactly as stored."""
    data = json.dumps([[round(p[0], 6), round(p[1], 6), round(h, 1)] for p, h in zip(checkpoints, headings)])
    return hashlib.sha256(data.encode()).hexdigest()[:16]


# Extra rounds of candidates for a set that already has some (owner target of 15
# car routes per centre, 23 Dec 2026). Each round looks between the earlier
# directions and at a different loop length, so it finds other roads rather
# than near-copies. (direction offset in degrees, share of the target duration)
EXTRA_ROUNDS = [(12, 0.85), (6, 1.25), (18, 1.0)]


def extra_round(first):
    """Direction offset and duration scale for candidates numbered from `first`."""
    return EXTRA_ROUNDS[min((first - 1) // 15 - 1, len(EXTRA_ROUNDS) - 1)] if first > 15 else (0, 1.0)


def generate(mapbox, centre_id, count=15, only=None, attempt=0, vehicle=CAR, roads=None, first=1):
    """roads: osm.ViaRoads near the centre (saves Mapbox Tilequery requests), or None.
    first: number of the first candidate; above 15 adds a further round to a set."""
    centre = centre_for_generation(centre_id, vehicle)
    # Car libraries keep the centre id; other vehicles get their own library.
    library_id = vehicle.library_id(centre_id)
    centre = {**centre, "id": library_id, "registryId": centre_id, "vehicle": vehicle.key}
    start, start_road, snapped = snap(mapbox, tuple(centre["approximate"]), centre.get("road"))
    offset, scale = extra_round(first)
    target = round(vehicle.target_seconds * scale)
    sectors = [round(360 * i / count + offset) % 360 for i in range(count)]
    drafts = []
    for n, theta in enumerate(sectors, start=first):
        route_id = f"{library_id}-g{n:02d}"
        if only and route_id not in only:
            continue
        # A regeneration rotates the loop so it explores a different variant.
        theta = (theta + attempt * 11) % 360
        options = []
        for spread in (40, -50, 28, 55):
            try:
                fit, route, vias, radius = loop_near_target(mapbox, start, theta, spread, target,
                                                            vehicle.start_radius, vehicle.max_radius, roads)
            except MapboxError as error:
                options.append((9.0, None, str(error)))
                continue
            repeat = geo.self_overlap(v.geometry_of(route), exclude=(start, CENTRE_ZONE))
            a = v.analyse(route)
            unsafe = a["uTurns"] or v.forbidden_flags(a, vehicle) or sum(v.unsuitable_metres(a).values()) > 0
            options.append((fit + repeat * 2 + (5 if unsafe else 0), (route, vias, radius, spread, repeat), None))
            if repeat <= 0.08 and fit <= 0.15 and not unsafe:
                break
        options.sort(key=lambda o: o[0])
        _, picked, error = options[0]
        if picked is None:
            drafts.append({"id": route_id, "sector": theta, "error": error})
            continue
        route, vias, radius, spread, repeat = picked
        checkpoints, headings, body = reproduce(mapbox, route)
        drafts.append({"id": route_id, "sector": theta, "loop": route, "vias": vias, "radius": radius,
                       "spread": spread, "checkpoints": checkpoints, "headings": headings, "app": body})
    return {"centre": centre, "start": start, "startRoad": start_road, "startSnapMetres": snapped, "drafts": drafts}


def revalidation(mapbox, index, stored):
    """Re-run every check on existing routes without changing them. The app's
    request is replayed and compared with the stored, reviewed geometry."""
    centre = index["centre"]
    drafts = []
    for r in stored:
        if "geometry" not in r:
            continue
        cps = [(c["latitude"], c["longitude"]) for c in r["checkpoints"]]
        hs = [c["heading"] for c in r["checkpoints"]]
        try:
            body = mapbox.directions(cps, bearings=hs, radiuses=[20] * len(cps))
        except MapboxError as error:
            drafts.append({"id": r["id"], "sector": r.get("sector"), "error": str(error)})
            continue
        reviewed = {"geometry": {"coordinates": [[lon, lat] for lat, lon in geo.decode_polyline(r["geometry"])]},
                    "distance": r["distanceMetres"]}
        gen = r.get("generation", {})
        # Revalidation never changes a route, so it keeps its stored identity.
        drafts.append({"id": r["id"], "sector": r.get("sector"), "loop": reviewed, "vias": [tuple(p) for p in gen.get("vias", [])],
                       "radius": gen.get("loopRadiusMetres", 0), "spread": gen.get("viaSpreadDegrees", 0),
                       "checkpoints": cps, "headings": hs, "app": body, "contentHash": r["contentHash"]})
    return {"centre": {k: centre[k] for k in ("id", "registryId", "vehicle", "name", "address", "postcode", "approximate", "positionSource") if k in centre} | ({"road": centre["road"]} if "road" in centre else {}),
            "start": tuple(centre["start"]), "startRoad": centre.get("startRoad", ""),
            "startSnapMetres": centre.get("startSnapMetres", 0), "drafts": drafts}


def validate_all(mapbox, generated, existing=None):
    """Run every check and the cross-route comparison. `existing` routes from an
    earlier batch take part in the similarity comparison."""
    centre, routes = generated["centre"], []
    vehicle = VEHICLES[centre.get("vehicle", "car")]
    for d in generated["drafts"]:
        at = now()
        if "error" in d:
            routes.append({"id": d["id"], "sector": d["sector"], "classification": v.REJECTED,
                           "reasons": ["Mapbox could not build a loop: " + d["error"]], "checks": [], "score": 0})
            continue
        app_route = d["app"]["routes"][0]
        line = v.geometry_of(app_route)
        analysis = v.analyse(app_route)
        offsets, total = [], 0.0
        for leg in app_route["legs"]:
            offsets.append(total)
            total += leg["distance"]
        checks = [
            v.check_geometry(app_route, d["app"]["waypoints"], at),
            v.check_restrictions(analysis, at, vehicle),
            v.check_duration(app_route, at, vehicle),
            v.check_suitability(analysis, at),
            v.check_closures(mapbox, d["checkpoints"], d["headings"], at),
            v.check_app(d["loop"], app_route, d["app"]["waypoints"], d["checkpoints"], at),
        ]
        probes = v.probe_missed_turns(mapbox, app_route, d["checkpoints"], d["headings"], offsets, at)
        checks.append(v.check_recovery(probes, offsets, total, at, vehicle))
        extra_checks = generated.get("extraChecks")
        if extra_checks:
            checks.extend(extra_checks(app_route, line, at))
        for c in checks:  # every check names the options this vehicle was routed with
            c["source"] = c["source"].replace(v.DIRECTIONS_SOURCE, vehicle.source())
            if c["id"] in ("app", "recovery") and vehicle.dimensions:
                c["detail"] += ("; replayed with lorry options, which the current app does not send: "
                                "lorry routes cannot be published until it does")
        names = ["Test centre (start)"] + [f"Checkpoint {i}" for i in range(1, len(d["checkpoints"]) - 1)] + [f"{centre['name']} test centre"]
        routes.append({
            "id": d["id"], "centreId": centre.get("registryId", centre["id"]), "vehicle": vehicle.key, "sector": d["sector"],
            "title": route_title(analysis, generated["startRoad"]),
            "distanceMetres": round(app_route["distance"]), "durationSeconds": round(app_route["duration"]),
            "geometry": geo.encode_polyline(line), "selfOverlap": round(geo.self_overlap(line, exclude=(generated["start"], CENTRE_ZONE)), 3),
            "checkpoints": [{"name": n, "latitude": round(p[0], 6), "longitude": round(p[1], 6), "heading": round(h, 1)}
                            for n, p, h in zip(names, d["checkpoints"], d["headings"])],
            "contentHash": d.get("contentHash") or content_hash(d["checkpoints"], d["headings"]),
            "situations": analysis, "steps": v.steps_for_display(app_route), "checks": checks, "recoveryProbes": probes,
            "generation": {"generatorVersion": GENERATOR_VERSION, "sectorBearing": d["sector"], "loopRadiusMetres": round(d["radius"]),
                           "viaCount": len(d["vias"]),
                           "viaSpreadDegrees": d["spread"], "vias": [[round(p[0], 6), round(p[1], 6)] for p in d["vias"]]},
            "fieldVerified": False,
        })
    compare([r for r in routes if "geometry" in r], existing or [], generated["start"])
    return routes


def compare(routes, existing, start):
    lines = {r["id"]: geo.decode_polyline(r["geometry"]) for r in routes + existing}
    for r in routes:
        r["overlaps"] = {o: round(geo.overlap(lines[r["id"]], lines[o], exclude=(start, CENTRE_ZONE)), 3)
                         for o in lines if o != r["id"]}
    at = now()
    provisional = {}
    for r in routes:
        worst = max(r["overlaps"].values(), default=0.0)
        provisional[r["id"]] = v.score({"duration": r["durationSeconds"]}, r["situations"], r["recoveryProbes"], worst, r["selfOverlap"],
                                     VEHICLES[r.get("vehicle", "car")].target_seconds / 60)
    for r in routes:
        duplicate = next((o for o, share in r["overlaps"].items()
                          if share > 0.85 and lines.get(o) and provisional.get(o, 101) > provisional[r["id"]]), None)
        r["checks"] = [c for c in r["checks"] if c["id"] != "similarity"]
        r["checks"].append(v.check_similarity(r["id"], r["overlaps"], r["selfOverlap"], at, duplicate_of=duplicate))
        r["classification"], r["reasons"] = v.classify(r["checks"])
        r["score"] = provisional[r["id"]]
