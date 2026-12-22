"""Lorry and bus limits from OpenStreetMap: maximum height, width and weight
and HGV access bans on the roads a route uses. Mapbox is asked to avoid these
too (max_height, max_width, max_weight), but its docs say coverage "may vary by
region", so this is an independent second source. OSM coverage is incomplete
as well: a pass here is evidence from two map datasets, not a site survey.
Data © OpenStreetMap contributors, ODbL."""
import re

from . import geo, osm
from .validate import FAIL, PASS, WARN, check

SOURCE = ("OpenStreetMap maxheight, maxwidth, maxweight and hgv tags via the Overpass API (ODbL); "
          "OSM does not record every restriction, so this does not replace a site check")
# hgv=* values that keep a lorry from driving through.
BANNED = {"no", "destination", "delivery", "private", "agricultural", "discouraged"}
HEIGHT_MARGIN = 0.15  # metres: a limit this close to the vehicle height needs a person to look
MATCH_RADIUS = 8.0
STEP = 10.0


def parse_metres(text):
    """'4.2', '4.2 m', "14'6\"", '14 ft 6 in' -> metres; None for 'default', 'none' and the like."""
    if text is None:
        return None
    t = str(text).strip().lower().replace("\u2032", "'").replace("\u2033", '"').replace("\u2019", "'")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:m|metres|meters)?", t)
    if m:
        return float(m.group(1))
    m = re.fullmatch(r"(\d+)\s*(?:'|ft|feet)\s*(?:(\d+(?:\.\d+)?)\s*(?:\"|''|in|inches)?)?", t)
    if m:
        return round(int(m.group(1)) * 0.3048 + float(m.group(2) or 0) * 0.0254, 2)
    return None


def parse_tonnes(text):
    """'7.5', '7.5 t', '7500 kg' -> tonnes; None when not a plain number."""
    if text is None:
        return None
    t = str(text).strip().lower()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(t|tonnes|tons)?", t)
    if m:
        return float(m.group(1))
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*kg", t)
    if m:
        return float(m.group(1)) / 1000
    return None


def restrictions(body):
    """Restricted ways from an Overpass response: [{osm, name, tags, line}]."""
    found = []
    for way in body.get("elements", []):
        if way.get("type") != "way" or "geometry" not in way:
            continue
        tags = way.get("tags", {})
        found.append({"osm": f"way/{way['id']}", "name": tags.get("name") or tags.get("ref") or "unnamed road",
                      "tags": {k: tags[k] for k in ("maxheight", "maxheight:physical", "maxwidth", "maxwidth:physical",
                                                   "maxweight", "hgv") if k in tags},
                      "line": [(g["lat"], g["lon"]) for g in way["geometry"]]})
    return found


def fetch(bbox, overpass=osm.overpass):
    south, west, north, east = bbox
    box = f"({south},{west},{north},{east})"
    query = ("[out:json][timeout:90];("
             + "".join(f"way[highway][{k}]{box};" for k in ("maxheight", "maxheight:physical", "maxwidth",
                                                             "maxwidth:physical", "maxweight"))
             + f"way[highway][hgv~\"^({'|'.join(sorted(BANNED))})$\"]{box};);out geom;")
    return restrictions(overpass(query))


def conflicts(tags, vehicle):
    """(problems, near misses) for these tags and this vehicle's dimensions."""
    dims = vehicle.dimensions
    problems, close = [], []
    for key, dim, label in (("maxheight", "max_height", "height"), ("maxwidth", "max_width", "width")):
        for k in (key, key + ":physical"):
            limit = parse_metres(tags.get(k))
            if limit is None or dim not in dims:
                continue
            if limit < dims[dim]:
                problems.append(f"{label} limit {tags[k]} (vehicle {dims[dim]} m)")
            elif label == "height" and limit < dims[dim] + HEIGHT_MARGIN:
                close.append(f"height limit {tags[k]} leaves under {int(HEIGHT_MARGIN * 100)} cm (vehicle {dims[dim]} m)")
    weight = parse_tonnes(tags.get("maxweight"))
    if weight is not None and "max_weight" in dims and weight < dims["max_weight"]:
        problems.append(f"weight limit {tags['maxweight']} (vehicle {dims['max_weight']} t)")
    if tags.get("hgv") in BANNED:
        problems.append(f"HGV access hgv={tags['hgv']}")
    return problems, close


def matches(route_line, way_line):
    """True when the route drives along this way (not just across it)."""
    route = geo.densify(route_line, STEP)
    way = geo.densify(way_line, STEP)
    if len(way) < 2:
        return False
    index = geo.GridIndex(route)
    hits = 0
    for (p, along), (q, _) in zip(way, way[1:] + way[-1:]):
        heading = geo.bearing(p, q) if p != q else None
        for r, r_along, i in index.near(p, MATCH_RADIUS):
            nxt = route[min(i + 1, len(route) - 1)][0]
            if heading is None or r == nxt:
                continue
            diff = geo.angle_difference(heading, geo.bearing(r, nxt))
            if diff < 30 or diff > 150:  # same road, either direction
                hits += 1
                break
    return hits >= min(3, max(1, len(way) // 2))


def check_limits(route_line, found, vehicle, at):
    if found is None:
        return check("lorry_limits", "Lorry height, width, weight and access limits", WARN,
                     "OpenStreetMap restrictions could not be fetched, so lorry limits were not checked", SOURCE, at)
    problems, close = [], []
    for way in found:
        bad, near = conflicts(way["tags"], vehicle)
        if not (bad or near) or not matches(route_line, way["line"]):
            continue
        where = f"{way['name']} ({way['osm']})"
        problems += [f"{where}: {b}" for b in bad]
        close += [f"{where}: {n}" for n in near]
    outcome = FAIL if problems else WARN if close else PASS
    detail = "; ".join(problems + close) or (f"No height, width, weight or HGV access limit below the test vehicle "
                                             f"({', '.join(f'{k} {v}' for k, v in vehicle.dimensions.items())}) "
                                             "on the roads this route uses")
    return check("lorry_limits", "Lorry height, width, weight and access limits", outcome, detail, SOURCE, at)


def attach(generated, vehicle, fetcher=fetch):
    """Add the OSM limits check to every route of a lorry library."""
    if not vehicle.dimensions:
        return generated
    lines = [[(lat, lon) for lon, lat in d["app"]["routes"][0]["geometry"]["coordinates"]]
             for d in generated["drafts"] if "app" in d]
    found = None
    if lines:
        try:
            found = fetcher(osm.bbox_of(lines, margin=300.0))
        except RuntimeError:
            found = None
    generated["extraChecks"] = lambda app_route, line, at: [check_limits(line, found, vehicle, at)]
    return generated
