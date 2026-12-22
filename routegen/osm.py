"""OpenStreetMap road network for the review dashboard's own map (the page
cannot load map tiles). Data © OpenStreetMap contributors, ODbL."""
import fcntl
import json
import math
import os
import time
import urllib.parse
import urllib.request

from . import geo
from .mapbox import now

OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
CLASSES = ["motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "rail"]
LINKS = {"motorway_link": "motorway", "trunk_link": "trunk", "primary_link": "primary",
         "secondary_link": "secondary", "tertiary_link": "tertiary"}


# Public Overpass servers allow about two requests at a time per address; batch
# jobs run in parallel, so they take turns through this lock file.
LOCK = os.environ.get("ROUTEGEN_OVERPASS_LOCK", "/tmp/routegen-overpass.lock")


def overpass(query, opener=urllib.request.urlopen):
    data = urllib.parse.urlencode({"data": query}).encode()
    last = None
    with open(LOCK, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            for attempt, url in enumerate(OVERPASS * 3):
                try:
                    with opener(urllib.request.Request(url, data=data, headers={"User-Agent": "driving-practice-routes/1.0"}), timeout=180) as r:
                        body = json.loads(r.read().decode())
                    # A timeout or memory limit still answers HTTP 200, with a
                    # remark and partial elements: never treat that as the data.
                    if "error" in str(body.get("remark", "")).lower():
                        raise RuntimeError(f"partial answer: {body['remark'][:160]}")
                    return body
                except Exception as error:  # mirror busy or unreachable: back off, try the next one
                    detail = ""
                    if hasattr(error, "read"):  # an HTTP 400 carries Overpass's own explanation
                        try:
                            detail = " " + error.read().decode(errors="replace")[:200]
                        except Exception:
                            pass
                    last = f"{error}{detail}"
                    if getattr(error, "code", None) == 400:
                        break  # a malformed query never succeeds on a retry
                    time.sleep(min(60, 5 + 10 * attempt))
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
    raise RuntimeError(f"Overpass unavailable: {last}")


def simplify(points, tolerance=3.0):
    """Douglas-Peucker on a local metric projection."""
    if len(points) < 3:
        return points
    lat0 = math.radians(points[0][0])
    xy = [((p[1]) * 111_195 * math.cos(lat0), p[0] * 111_195) for p in points]

    def rec(i, j, keep):
        ax, ay = xy[i]
        bx, by = xy[j]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy) or 1e-9
        best, index = 0.0, None
        for k in range(i + 1, j):
            d = abs(dy * (xy[k][0] - ax) - dx * (xy[k][1] - ay)) / norm
            if d > best:
                best, index = d, k
        if index is not None and best > tolerance:
            rec(i, index, keep)
            keep.append(index)
            rec(index, j, keep)

    keep = [0]
    rec(0, len(points) - 1, keep)
    keep.append(len(points) - 1)
    return [points[k] for k in sorted(set(keep))]


def basemap(bbox):
    south, west, north, east = bbox
    # Lorry libraries span 40 km or more: leave out residential streets there,
    # or the download times out.
    wide = geo.distance((south, west), (north, east)) > 30_000
    kinds = [c for c in CLASSES[:-1] if not (wide and c in ("residential", "living_street"))]
    query = (f"[out:json][timeout:90];(way[highway~\"^({'|'.join(kinds + list(LINKS))})$\"]({south},{west},{north},{east});"
             f"way[railway=rail]({south},{west},{north},{east}););out geom;")
    body = overpass(query)
    roads = []
    for way in body.get("elements", []):
        tags = way.get("tags", {})
        kind = "rail" if tags.get("railway") == "rail" else LINKS.get(tags.get("highway"), tags.get("highway"))
        if kind not in CLASSES or "geometry" not in way:
            continue
        points = simplify([(g["lat"], g["lon"]) for g in way["geometry"]])
        entry = {"k": CLASSES.index(kind), "g": geo.encode_polyline(points)}
        if kind in ("trunk", "primary", "secondary", "tertiary") and tags.get("name"):
            entry["n"] = tags["name"]
        roads.append(entry)
    return {"source": "© OpenStreetMap contributors (ODbL), via Overpass API", "retrievedAt": now(),
            "bbox": [south, west, north, east], "classes": CLASSES, "roads": roads}


def bbox_of(lines, margin=800.0):
    pts = [p for line in lines for p in line]
    south, north = min(p[0] for p in pts), max(p[0] for p in pts)
    west, east = min(p[1] for p in pts), max(p[1] for p in pts)
    dlat = margin / 111_195
    dlon = margin / (111_195 * math.cos(math.radians((south + north) / 2)))
    return [round(south - dlat, 5), round(west - dlon, 5), round(north + dlat, 5), round(east + dlon, 5)]


def test_centre_candidates(point, radius=700):
    lat, lon = point
    query = (f"[out:json][timeout:30];nwr(around:{radius},{lat},{lon})"
             f"[~\"^(name|amenity|office)$\"~\"(?i)(driving test|test centre|dvsa|driving_school)\"];out center tags;")
    body = overpass(query)
    found = []
    for e in body.get("elements", []):
        c = e.get("center", e)
        found.append({"osm": f"{e['type']}/{e['id']}", "name": e.get("tags", {}).get("name"),
                      "tags": {k: e["tags"][k] for k in ("amenity", "office", "addr:street", "addr:housenumber") if k in e.get("tags", {})},
                      "lat": c.get("lat"), "lon": c.get("lon")})
    return found


# Through roads for loop via points, so generation does not spend a Mapbox
# Tilequery request on every via point. Plain streets are left to Tilequery:
# fetching every residential street for a city is too large a download.
VIA_ROADS = {"trunk": "trunk", "primary": "primary", "secondary": "secondary", "tertiary": "tertiary",
             "unclassified": "street"}


class ViaRoads:
    """Points every 50 m along public through roads near a centre."""

    def __init__(self, points):
        self.points = points  # [((lat, lon), mapbox_class)]
        self.index = geo.GridIndex([(p, i) for i, (p, _) in enumerate(points)], cell=150.0)

    def nearest(self, point, classes, radius=600.0):
        """Best (lat, lon) within radius: through roads before streets, then nearest."""
        best = None
        for q, i, _ in self.index.near(point, radius):
            cls = self.points[int(i)][1]
            if cls not in classes:
                continue
            rank = (classes.index(cls) > 3, geo.distance(point, q))
            if best is None or rank < best[0]:
                best = (rank, q)
        return best[1] if best else None


def via_roads(centre, radius, overpass_fn=None):
    """ViaRoads within `radius` metres of the centre, or None when Overpass fails."""
    lat, lon = centre
    query = (f"[out:json][timeout:120];way(around:{int(radius)},{lat},{lon})"
             f"[highway~\"^({'|'.join(VIA_ROADS)})$\"][access!~\"^(private|no)$\"][area!=yes];out tags geom;")
    try:
        body = (overpass_fn or overpass)(query)
    except RuntimeError:
        return None
    points = []
    for way in body.get("elements", []):
        cls = VIA_ROADS.get(way.get("tags", {}).get("highway"))
        if cls and way.get("geometry"):
            line = [(g["lat"], g["lon"]) for g in way["geometry"]]
            points += [(p, cls) for p, _ in geo.densify(line, 50.0)]
    return ViaRoads(points) if points else None
