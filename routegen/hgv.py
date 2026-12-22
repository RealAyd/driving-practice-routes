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
POINT_RADIUS = 6.0  # a restriction tagged on a node (barrier, bridge pier)
STEP = 5.0
END_TRIM = 10.0  # ignore a way's ends: they sit on the junctions the route passes through
PARALLEL = 20.0  # degrees
# A restricted way shorter than this cannot be told apart, at map accuracy, from
# a branch the route passes at a narrow fork: a match needs a person to look
# instead of rejecting the route. Longer ways the route follows are certain.
SHORT_WAY = 40.0


def parse_metres(text):
    """'4.2', '4.2 m', "14'6\"", '14 ft 6 in' -> metres; None for 'default', 'none' and the like."""
    if text is None:
        return None
    t = str(text).strip().lower().replace(",", ".").replace("\u2032", "'").replace("\u2033", '"').replace("\u2019", "'")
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
    for e in body.get("elements", []):
        tags = e.get("tags", {})
        if e.get("type") == "way" and "geometry" in e:
            line, point = [(g["lat"], g["lon"]) for g in e["geometry"]], False
        elif e.get("type") == "node" and "lat" in e:
            line, point = [(e["lat"], e["lon"])], True
        else:
            continue
        found.append({"osm": f"{e['type']}/{e['id']}", "name": tags.get("name") or tags.get("ref") or
                      ("height restrictor" if point else "unnamed road"),
                      "tags": {k: tags[k] for k in ("maxheight", "maxheight:physical", "maxwidth", "maxwidth:physical",
                                                   "maxweight", "hgv") if k in tags},
                      "line": line, "point": point})
    return found


def fetch(bbox, overpass=osm.overpass):
    south, west, north, east = bbox
    box = f"({south},{west},{north},{east})"
    # Keys are quoted: Overpass QL rejects a bare key with a colon (maxheight:physical).
    query = ("[out:json][timeout:180];("
             + "".join(f'way["highway"]["{k}"]{box};' for k in ("maxheight", "maxheight:physical", "maxwidth",
                                                                  "maxwidth:physical", "maxweight"))
             + f'way["highway"]["hgv"~"^({"|".join(sorted(BANNED))})$"]{box};'
             + "".join(f'node["{k}"]{box};' for k in ("maxheight", "maxwidth", "maxweight"))
             + ");out geom;")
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


class RouteIndex:
    """A route sampled every STEP metres with headings, indexed once."""

    def __init__(self, route_line):
        self.points = geo.densify(route_line, STEP)
        self.index = geo.GridIndex(self.points, cell=20.0)
        lats = [p[0] for p in route_line]
        lons = [p[1] for p in route_line]
        self.bbox = (min(lats) - 0.001, min(lons) - 0.0015, max(lats) + 0.001, max(lons) + 0.0015)

    def heading_at(self, i):
        a = self.points[max(i - 1, 0)][0]
        b = self.points[min(i + 1, len(self.points) - 1)][0]
        return geo.bearing(a, b) if a != b else None

    def touches(self, line):
        """Bounding boxes overlap (a long way can pass through with no vertex inside)."""
        lats = [p[0] for p in line]
        lons = [p[1] for p in line]
        return not (max(lats) < self.bbox[0] or min(lats) > self.bbox[2] or
                    max(lons) < self.bbox[1] or min(lons) > self.bbox[3])


def matches(route, way_line):
    """True when the route drives along this way, not merely across it or past
    its end. The way's ends are left out (they are the junctions the route
    passes through, where a branch it did not take meets it), and the route
    must run parallel to the rest for min(30 m, 60%) of it."""
    if not isinstance(route, RouteIndex):
        route = RouteIndex(route)
    if not route.touches(way_line):
        return False
    way = geo.densify(way_line, STEP)
    total = way[-1][1] if way else 0.0
    if total < 1.0:
        return False
    trim = min(END_TRIM, total / 3)
    interior = [(p, along) for p, along in way if trim < along < total - trim] or [geo.point_at(way_line, total / 2)[:1] + (total / 2,)]
    needed = max(1, round(min(30.0, 0.6 * (total - 2 * trim)) / STEP))
    hits = 0
    for p, along in interior:
        heading = geo.point_at(way_line, along)[1]
        for _, _, i in route.index.near(p, MATCH_RADIUS):
            h = route.heading_at(i)
            if h is not None:
                diff = geo.angle_difference(heading, h)
                if diff < PARALLEL or diff > 180 - PARALLEL:  # same road, either direction
                    hits += 1
                    break
    return hits >= min(needed, len(interior))


def passes_point(route, point):
    if not isinstance(route, RouteIndex):
        route = RouteIndex(route)
    return next(route.index.near(point, POINT_RADIUS), None) is not None


def check_limits(route_line, found, vehicle, at, error=None):
    if found is None:
        return check("lorry_limits", "Lorry height, width, weight and access limits", WARN,
                     "OpenStreetMap restrictions could not be fetched, so lorry limits were not checked"
                     + (f" ({error})" if error else ""), SOURCE, at)
    problems, close = [], []
    route = RouteIndex(route_line)
    for way in found:
        bad, near = conflicts(way["tags"], vehicle)
        if not (bad or near):
            continue
        on_route = passes_point(route, way["line"][0]) if way.get("point") else matches(route, way["line"])
        if not on_route:
            continue
        where = f"{way['name']} ({way['osm']})"
        short = not way.get("point") and geo.length(way["line"]) < SHORT_WAY
        if short:
            close += [f"{where}: possibly on the route (short section, could be a branch at a junction): {b}" for b in bad + near]
        else:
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
    found, error = None, "no routes"
    if lines:
        try:
            found = fetcher(osm.bbox_of(lines, margin=300.0))
        except RuntimeError as failure:
            found, error = None, str(failure)[:200]
    generated["extraChecks"] = lambda app_route, line, at: [check_limits(line, found, vehicle, at, error)]
    return generated
