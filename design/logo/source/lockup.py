"""Wordmark lockups with the text converted to outlines (no font needed to open them)."""
import pathlib, re, base64
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

FONTS = pathlib.Path("/usr/share/fonts/opentype/inter")
OUT = pathlib.Path(__file__).parent / "svg"

def text_path(text, font_file, size, x, y, tracking=0.0):
    """SVG path data for `text` set in `font_file` at `size` px, baseline at (x, y). Returns (d, width)."""
    blob = hb.Blob.from_file_path(str(font_file)); face = hb.Face(blob); font = hb.Font(face)
    upem = face.upem; font.scale = (upem, upem)
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    tt = TTFont(str(font_file)); gs = tt.getGlyphSet(); order = tt.getGlyphOrder()
    k = size / upem; pen = SVGPathPen(gs); cursor = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        t = TransformPen(pen, (k, 0, 0, -k, x + (cursor + pos.x_offset) * k, y - pos.y_offset * k))
        gs[name].draw(t)
        cursor += pos.x_advance + tracking * upem
    return pen.getCommands(), (cursor - tracking * upem) * k

def icon_tile(href, x, y, size):
    r = size * 0.2237
    return (f'<clipPath id="tile"><rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{r:.1f}"/></clipPath>'
            f'<image href="{href}" x="{x}" y="{y}" width="{size}" height="{size}" clip-path="url(#tile)"/>')

def inline_svg(name):
    s = (OUT / name).read_text()
    return 'data:image/svg+xml;base64,' + base64.b64encode(s.encode()).decode()

def lockup(dark=False):
    ink = "#FFFFFF" if dark else "#0F2B4C"
    teal = "#5ADBEB" if dark else "#0E7C93"
    size = 200; gap = 44; x = size + gap
    d1, w1 = text_path("Driving Test Routes", FONTS / "InterDisplay-Bold.otf", 78, x, 100, tracking=-0.012)
    d2, w2 = text_path("Practice", FONTS / "InterDisplay-SemiBold.otf", 78, x, 186, tracking=-0.012)
    width = x + max(w1, w2) + 8; height = size
    bg = f'<rect width="{width:.0f}" height="{height}" fill="#0A1A31"/>' if dark else ""
    mark = (f'<image href="{inline_svg("mark.svg")}" x="{size*0.14:.1f}" y="0" width="{size*0.726*0.98:.1f}" height="{size:.1f}"/>' if dark
            else icon_tile(inline_svg("a.svg"), 0, 0, size))
    body = mark + f'<path d="{d1}" fill="{ink}"/><path d="{d2}" fill="{teal}"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height}" width="{width:.0f}" height="{height}">{bg}{body}</svg>'

def stacked(dark=False):
    ink = "#FFFFFF" if dark else "#0F2B4C"; teal = "#5ADBEB" if dark else "#0E7C93"
    size = 240
    d1, w1 = text_path("Driving Test Routes", FONTS / "InterDisplay-Bold.otf", 64, 0, 0, tracking=-0.012)
    d2, w2 = text_path("Practice", FONTS / "InterDisplay-SemiBold.otf", 64, 0, 0, tracking=-0.012)
    width = max(w1, w2, size) + 40; cx = width / 2
    d1, _ = text_path("Driving Test Routes", FONTS / "InterDisplay-Bold.otf", 64, cx - w1 / 2, size + 96, tracking=-0.012)
    d2, _ = text_path("Practice", FONTS / "InterDisplay-SemiBold.otf", 64, cx - w2 / 2, size + 170, tracking=-0.012)
    height = size + 196
    bg = f'<rect width="{width:.0f}" height="{height}" fill="#0A1A31"/>' if dark else ""
    mark = (f'<image href="{inline_svg("mark.svg")}" x="{cx - size*0.363:.1f}" y="0" width="{size*0.726:.1f}" height="{size:.1f}"/>' if dark
            else icon_tile(inline_svg("a.svg"), cx - size / 2, 0, size))
    body = mark + f'<path d="{d1}" fill="{ink}"/><path d="{d2}" fill="{teal}"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height}" width="{width:.0f}" height="{height}">{bg}{body}</svg>'

(OUT / "lockup-horizontal.svg").write_text(lockup())
(OUT / "lockup-horizontal-dark.svg").write_text(lockup(dark=True))
(OUT / "lockup-stacked.svg").write_text(stacked())
(OUT / "lockup-stacked-dark.svg").write_text(stacked(dark=True))
print("lockups written")
