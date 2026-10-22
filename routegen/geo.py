"""Geometry helpers on WGS84 (lat, lon) tuples. Distances in metres."""
import math

R = 6_371_000.0


def distance(a, b):
    r = math.pi / 180
    h = (math.sin((b[0] - a[0]) * r / 2) ** 2
         + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2)
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))


def bearing(a, b):
    r = math.pi / 180
    dl = (b[1] - a[1]) * r
    y = math.sin(dl) * math.cos(b[0] * r)
    x = math.cos(a[0] * r) * math.sin(b[0] * r) - math.sin(a[0] * r) * math.cos(b[0] * r) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def angle_difference(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def destination(origin, bearing_deg, metres):
    r = math.pi / 180
    lat1, lon1, brg, d = origin[0] * r, origin[1] * r, bearing_deg * r, metres / R
    lat2 = math.asin(math.sin(lat1) * math.cos(d) + math.cos(lat1) * math.sin(d) * math.cos(brg))
    lon2 = lon1 + math.atan2(math.sin(brg) * math.sin(d) * math.cos(lat1), math.cos(d) - math.sin(lat1) * math.sin(lat2))
    return (math.degrees(lat2), math.degrees(lon2))


def length(line):
    return sum(distance(a, b) for a, b in zip(line, line[1:]))


def densify(line, step=20.0):
    """Points every `step` metres along the line, with their along-distance."""
    if len(line) < 2:
        return [(p, 0.0) for p in line]
    out, along, carry = [(line[0], 0.0)], 0.0, step
    for a, b in zip(line, line[1:]):
        seg = distance(a, b)
        while seg > 0 and carry <= seg:
            t = carry / seg
            out.append(((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), along + carry))
            carry += step
        carry -= seg
        along += seg
    if out[-1][1] < along:
        out.append((line[-1], along))
    return out


def point_at(line, metres):
    """(point, bearing) at a distance along the line."""
    along = 0.0
    for a, b in zip(line, line[1:]):
        seg = distance(a, b)
        if seg > 0 and along + seg >= metres:
            t = (metres - along) / seg
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), bearing(a, b)
        along += seg
    return line[-1], bearing(line[-2], line[-1])


def project(point, line):
    """(distance to line, along-distance of nearest position, segment bearing)."""
    best = (math.inf, 0.0, 0.0)
    sy = 111_195.0
    sx = sy * math.cos(math.radians(point[0]))
    offset = 0.0
    for a, b in zip(line, line[1:]):
        ax, ay = (a[1] - point[1]) * sx, (a[0] - point[0]) * sy
        bx, by = (b[1] - point[1]) * sx, (b[0] - point[0]) * sy
        dx, dy = bx - ax, by - ay
        seg = math.hypot(dx, dy)
        t = 0.0 if seg < 0.01 else min(1.0, max(0.0, -(ax * dx + ay * dy) / (seg * seg)))
        d = math.hypot(ax + t * dx, ay + t * dy)
        if d < best[0]:
            best = (d, offset + t * seg, bearing(a, b))
        offset += seg
    return best


class GridIndex:
    """Spatial hash of densified points for fast proximity queries."""

    def __init__(self, points, cell=40.0):
        self.cell = cell
        self.cells = {}
        for i, (p, along) in enumerate(points):
            self.cells.setdefault(self._key(p), []).append((p, along, i))

    def _key(self, p):
        return (int(p[0] * 111_195 // self.cell), int(p[1] * 69_000 // self.cell))

    def near(self, p, radius):
        kx, ky = self._key(p)
        span = int(radius // self.cell) + 1
        for dx in range(-span, span + 1):
            for dy in range(-span, span + 1):
                for q, along, i in self.cells.get((kx + dx, ky + dy), ()):
                    if distance(p, q) <= radius:
                        yield q, along, i


def overlap(line_a, line_b, radius=20.0, step=25.0, exclude=None):
    """Fraction of line A's length that runs within `radius` of line B, ignoring
    any part within `exclude` = (point, metres)."""
    a = [(p, al) for p, al in densify(line_a, step) if not exclude or distance(p, exclude[0]) > exclude[1]]
    index = GridIndex(densify(line_b, step / 2))
    hits = sum(1 for p, _ in a if next(index.near(p, radius), None) is not None)
    return hits / max(1, len(a))


def self_overlap(line, radius=15.0, step=25.0, gap=300.0, exclude=None):
    """Fraction of the route that revisits road already driven earlier, ignoring
    any part within `exclude` = (point, metres)."""
    pts = densify(line, step)
    index = GridIndex(pts)
    counted = [(p, along) for p, along in pts if not exclude or distance(p, exclude[0]) > exclude[1]]
    hits = 0
    for p, along in counted:
        if any(along - other > gap for _, other, _ in index.near(p, radius)):
            hits += 1
    return hits / max(1, len(counted))


def encode_polyline(points, precision=5):
    factor = 10 ** precision
    out, prev = [], (0, 0)
    for lat, lon in points:
        cur = (round(lat * factor), round(lon * factor))
        for v in (cur[0] - prev[0], cur[1] - prev[1]):
            v = ~(v << 1) if v < 0 else v << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1F)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        prev = cur
    return "".join(out)


def decode_polyline(text, precision=5):
    factor = 10 ** precision
    points, index, lat, lon = [], 0, 0, 0
    while index < len(text):
        for axis in (0, 1):
            shift, result = 0, 0
            while True:
                b = ord(text[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if axis == 0:
                lat += delta
            else:
                lon += delta
        points.append((lat / factor, lon / factor))
    return points
