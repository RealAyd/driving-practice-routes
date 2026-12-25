"""Logo concepts for Driving Test Routes Practice. Writes SVGs at 1024 x 1024."""
import math, pathlib, sys

OUT = pathlib.Path(__file__).parent / "svg"; OUT.mkdir(exist_ok=True)
S = 1024
NAVY_TOP, NAVY_BOT = "#103056", "#0A1C35"
TEAL = "#36C3D9"        # close to iOS system teal used as the app's tint
RED = "#E0262E"         # L-plate red
WHITE = "#FFFFFF"

def lplate(cx, cy, side, radius=None, red=RED, plate=WHITE, shadow=False):
    """A learner plate: white rounded square with a red L, centred at cx, cy."""
    r = radius if radius is not None else side * 0.14
    x, y = cx - side / 2, cy - side / 2
    stem_w = side * 0.2; stem_h = side * 0.6; foot_w = side * 0.42
    lx = cx - side * 0.17; ly = cy - stem_h / 2
    sh = f'<rect x="{x+side*0.03:.1f}" y="{y+side*0.05:.1f}" width="{side:.1f}" height="{side:.1f}" rx="{r:.1f}" fill="#000" opacity="0.18"/>' if shadow else ""
    return (sh + f'<rect x="{x:.1f}" y="{y:.1f}" width="{side:.1f}" height="{side:.1f}" rx="{r:.1f}" fill="{plate}"/>'
            f'<path d="M{lx:.1f} {ly:.1f}h{stem_w:.1f}v{stem_h-stem_w:.1f}h{foot_w-stem_w:.1f}v{stem_w:.1f}h{-foot_w:.1f}z" fill="{red}"/>')

def pin_points(cx, cy, R, tip_y):
    d = tip_y - cy
    a = math.acos(R / d)                      # angle between CT and CP
    p1 = (cx - R * math.sin(a), cy + R * math.cos(a))
    p2 = (cx + R * math.sin(a), cy + R * math.cos(a))
    return p1, p2


def route_geometry(cx, cy, R, tip):
    """Point at distance t along the closed pin route: tip -> left tangent -> over the top -> right tangent -> tip."""
    p1, p2 = pin_points(cx, cy, R, tip)
    l1 = math.dist((cx, tip), p1)
    a1 = math.atan2(p1[1] - cy, p1[0] - cx); a2 = math.atan2(p2[1] - cy, p2[0] - cx)
    sweep = (a2 - a1) % (2 * math.pi)          # clockwise on screen, over the top
    la = R * sweep; total = 2 * l1 + la
    def at(t):
        if t <= l1:
            k = t / l1; return (cx + (p1[0] - cx) * k, tip + (p1[1] - tip) * k)
        if t <= l1 + la:
            a = a1 + (t - l1) / R; return (cx + R * math.cos(a), cy + R * math.sin(a))
        k = (t - l1 - la) / l1; return (p2[0] + (cx - p2[0]) * k, p2[1] + (tip - p2[1]) * k)
    return at, total

def polyline(at, t0, t1, step=3.0):
    n = max(2, int((t1 - t0) / step) + 1)
    pts = [at(t0 + (t1 - t0) * i / (n - 1)) for i in range(n)]
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)

def centre_line(cx, cy, R, tip, dash=36.0, gap=32.0, short=46.0, long=104.0):
    """The road's dashed centre line, ending at the tip in a tick: a short arm in from the left, a long arm out to the right."""
    at, total = route_geometry(cx, cy, R, tip)
    tick = f"M{at(short)[0]:.1f} {at(short)[1]:.1f} L{cx} {tip} L{at(total - long)[0]:.1f} {at(total - long)[1]:.1f}"
    start, end = short + gap, total - long - gap
    n = round((end - start + gap) / (dash + gap))
    g = (end - start - n * dash) / (n - 1)       # spread the gaps evenly
    dashes = " ".join(polyline(at, start + i * (dash + g), start + i * (dash + g) + dash) for i in range(n))
    return dashes, tick

def svg(body, bg):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}">{bg}{body}</svg>'

def navy_bg(top=NAVY_TOP, bot=NAVY_BOT, gid="bg"):
    return (f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/>'
            f'<stop offset="1" stop-color="{bot}"/></linearGradient></defs><rect width="{S}" height="{S}" fill="url(#{gid})"/>')

# ---------- A: Round trip pin ----------
A_GEOM = dict(cx=512, cy=414, R=236, tip=878)
def concept_a(small=False, variant="default", stroke=None):
    cx, cy, R, tip = A_GEOM["cx"], A_GEOM["cy"], A_GEOM["R"], A_GEOM["tip"]
    w = stroke or (106 if not small else 128)
    p1, p2 = pin_points(cx, cy, R, tip)
    path = f"M{cx} {tip} L{p1[0]:.1f} {p1[1]:.1f} A{R} {R} 0 1 1 {p2[0]:.1f} {p2[1]:.1f} Z"
    plate, red, dash = WHITE, RED, "#FFFFFF"
    defs = ('<linearGradient id="rt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5ADBEB"/>'
            '<stop offset="1" stop-color="#1FA6C1"/></linearGradient>')
    route = "url(#rt)"
    if variant == "dark":
        bg = f'<rect width="{S}" height="{S}" fill="#000"/>'
    elif variant == "tinted":
        bg = f'<rect width="{S}" height="{S}" fill="#000"/>'; route = "#FFFFFF"; plate = "#BDBDBD"; red = "#000000"; dash = "#000000"
    elif variant == "light":
        bg = f'<rect width="{S}" height="{S}" fill="#F3F6F9"/>'
        defs = ('<linearGradient id="rt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1B9DB8"/>'
                '<stop offset="1" stop-color="#0E6F86"/></linearGradient>'); plate = "#0F2B4C"; red = "#FFFFFF"
    else:
        bg = navy_bg("#12365F", "#0A1A31")
    body = f'<defs>{defs}</defs><path d="{path}" fill="none" stroke="{route}" stroke-width="{w}" stroke-linejoin="round"/>'
    if not small:
        dashes, tick = centre_line(cx, cy, R, tip)
        body += (f'<path d="{dashes}" fill="none" stroke="{dash}" stroke-width="11" stroke-linecap="round"/>'
                 f'<path d="{tick}" fill="none" stroke="{dash}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>')
    side = 214 if not small else 236
    body += lplate(cx, cy, side, red=red, plate=plate)
    return svg(body, bg)

# ---------- B: L-plate turn arrow ----------
def concept_b(small=False, variant="default"):
    bg = f'<rect width="{S}" height="{S}" fill="#FFFFFF"/>' if variant == "default" else f'<rect width="{S}" height="{S}" fill="#000"/>'
    red = RED if variant != "tinted" else "#FFFFFF"
    w = 188                      # road width
    x0 = 286                     # stem centre x
    ytop, ycorner = 214, 618     # stem from ytop to the corner
    xend = 690                   # foot runs to here, then the arrowhead
    r = 92                       # turn radius on the centreline
    centre = f"M{x0} {ytop} V{ycorner - r} Q{x0} {ycorner} {x0 + r} {ycorner} H{xend}"
    head = (f'<path d="M{xend-6} {ycorner - 176} L{xend + 170} {ycorner} L{xend-6} {ycorner + 176} Z" fill="{red}" '
            f'stroke="{red}" stroke-width="30" stroke-linejoin="round"/>')
    body = f'<path d="{centre}" fill="none" stroke="{red}" stroke-width="{w}" stroke-linejoin="round"/>' + head
    if not small:
        body += (f'<path d="M{x0} {ytop + 64} V{ycorner - r} Q{x0} {ycorner} {x0 + r} {ycorner} H{xend - 30}" fill="none" '
                 f'stroke="#FFFFFF" stroke-width="15" stroke-linecap="round" stroke-dasharray="42 38"/>')
    # The mark spans x 192..860 and y 214..794: shift it to the optical centre.
    return svg(f'<g transform="translate(-14 10)">{body}</g>', bg)

# ---------- C: Mirror check ----------
def concept_c(small=False, variant="default"):
    bg = navy_bg("#2BB3D0", "#137FA8", "bgc")
    # Wing mirror: a rounded, slightly tilted trapezoid.
    mirror = "M220 330 C220 270 268 236 330 240 L760 268 C826 272 860 312 858 372 L842 640 C838 700 800 736 740 734 L320 720 C258 718 214 680 214 620 Z"
    glass = "M262 352 C262 312 294 290 336 292 L752 318 C796 321 818 348 816 390 L802 616 C799 656 774 680 734 679 L326 667 C286 666 258 640 258 600 Z"
    road = "M330 668 C420 600 470 560 560 520 C640 486 700 440 726 380"
    body = (f'<path d="M846 450 L930 470 L924 590 L838 600 Z" fill="#0A1C35"/>'
            f'<path d="{mirror}" fill="#0A1C35"/>'
            f'<defs><linearGradient id="gl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#BFF1F8"/><stop offset="1" stop-color="#6FD3E4"/></linearGradient>'
            f'<clipPath id="cg"><path d="{glass}"/></clipPath></defs>'
            f'<path d="{glass}" fill="url(#gl)"/>'
            f'<g clip-path="url(#cg)"><path d="{road}" fill="none" stroke="#0A1C35" stroke-width="{120 if not small else 140}" stroke-linecap="round"/>'
            + ('' if small else f'<path d="{road}" fill="none" stroke="#FFFFFF" stroke-width="10" stroke-dasharray="30 26" stroke-linecap="round"/>')
            + '</g>' + lplate(726, 372, 120 if not small else 140, shadow=True))
    return svg(body, bg)

for name, fn in (("a", concept_a), ("b", concept_b)):
    (OUT / f"{name}.svg").write_text(fn())
    (OUT / f"{name}-small.svg").write_text(fn(small=True))
(OUT / "a-dark.svg").write_text(concept_a(variant="dark"))
(OUT / "a-tinted.svg").write_text(concept_a(variant="tinted"))
(OUT / "a-light.svg").write_text(concept_a(variant="light"))
print("written", sorted(p.name for p in OUT.glob("*.svg")))

# ---------- Final exports ----------
def mark_only():
    """The pin and plate on a transparent background, cropped to the mark."""
    full = concept_a()
    body = full.split('</rect>', 1)[-1] if '</rect>' in full else full
    inner = full[full.index('<defs><linearGradient id="rt"'):full.rindex('</svg>')]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="215 120 594 818" width="594" height="818">{inner}</svg>'

def layers():
    """Separate layers (each 1024 x 1024) for Apple's Icon Composer: background, route, plate."""
    full = concept_a()
    bg = navy_bg("#12365F", "#0A1A31")
    inner = full[full.index('<defs><linearGradient id="rt"'):full.rindex('</svg>')]
    route = inner[:inner.index('<rect x=')]
    plate = inner[inner.index('<rect x='):]
    wrap = lambda b: f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}">{b}</svg>'
    return {"layer-1-background.svg": wrap(bg), "layer-2-route.svg": wrap(route), "layer-3-plate.svg": wrap(plate)}

(OUT / "mark.svg").write_text(mark_only())
for name, content in layers().items():
    (OUT / name).write_text(content)
print("final exports written")
