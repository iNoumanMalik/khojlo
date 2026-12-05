"""Tiny SVG toolkit for the Khojlo UML figures (architecture, package, component, deployment, behavioural).

Every figure script imports this, draws with the helpers and calls save(); render_all.py turns the SVGs into PNGs
with headless Chrome. Style follows the FYP report template: plain black lines, light fills, Arial.
"""
from html import escape

FONT = "Arial, 'Segoe UI', sans-serif"
INK = "#1B1F23"
GREY = "#5B636B"
LIGHT = "#F2F2F2"
TIER = "#FAFAFA"
BLUE = "#EDEDED"
GREEN = "#FFFFFF"
AMBER = "#DEDEDE"
ROSE = "#F6F6F6"
PURPLE = "#FFFFFF"


class Svg:
    def __init__(self, w, h, title=None, subtitle=None):
        self.w, self.h, self.parts = w, h, []
        self.defs = """
<marker id="open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M1 1 L11 6 L1 11" fill="none" stroke="#1B1F23" stroke-width="1.4"/></marker>
<marker id="filled" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M1 1 L11 6 L1 11 Z" fill="#1B1F23"/></marker>
<marker id="tri" viewBox="0 0 14 14" refX="13" refY="7" markerWidth="14" markerHeight="14" markerUnits="userSpaceOnUse" orient="auto"><path d="M1 1 L13 7 L1 13 Z" fill="#fff" stroke="#1B1F23" stroke-width="1.3"/></marker>
<marker id="hdia" viewBox="0 0 16 12" refX="1" refY="6" markerWidth="16" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto"><path d="M1 6 L8 1 L15 6 L8 11 Z" fill="#fff" stroke="#1B1F23" stroke-width="1.3"/></marker>
<marker id="dia" viewBox="0 0 16 12" refX="1" refY="6" markerWidth="16" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto"><path d="M1 6 L8 1 L15 6 L8 11 Z" fill="#1B1F23"/></marker>
"""
        if title:
            self.text(40, 42, title, size=24, anchor="start", weight="bold")
        if subtitle:
            self.text(40, 66, subtitle, size=14, anchor="start", fill=GREY)

    # ---- primitives
    def add(self, s):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill="#fff", stroke=INK, sw=1.4, rx=6, dash=None, opacity=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' opacity="{opacity}"' if opacity else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{o}/>')

    def text(self, x, y, s, size=14, anchor="middle", weight="normal", fill=INK, italic=False, halo=False, rotate=None):
        st = ' font-style="italic"' if italic else ""
        hl = ' stroke="#fff" stroke-width="4" paint-order="stroke" stroke-linejoin="round"' if halo else ""
        rt = f' transform="rotate({rotate} {x} {y})"' if rotate else ""
        self.add(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}"{st}{hl}{rt}>{escape(str(s))}</text>')

    def lines(self, x, y, items, size=13, lh=None, anchor="middle", weight="normal", fill=INK, first_bold=False):
        lh = lh or size + 4
        for i, s in enumerate(items):
            self.text(x, y + i * lh, s, size=size, anchor=anchor, weight="bold" if (first_bold and i == 0) else weight, fill=fill)

    def path(self, d, stroke=INK, sw=1.4, dash=None, end=None, start=None, fill="none"):
        a = f' stroke-dasharray="{dash}"' if dash else ""
        e = f' marker-end="url(#{end})"' if end else ""
        s = f' marker-start="url(#{start})"' if start else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"{a}{e}{s}/>')

    def poly(self, pts, **kw):
        self.path("M" + " L".join(f"{x} {y}" for x, y in pts), **kw)

    def line(self, x1, y1, x2, y2, **kw):
        self.poly([(x1, y1), (x2, y2)], **kw)

    # ---- UML shapes
    def box(self, x, y, w, h, items, fill="#fff", dash=None, size=13, head=None, sw=1.4, rx=8, stroke=INK, sub=None, subsize=11.5):
        """Rounded box. items: list of lines (first one bold). sub: grey small lines under."""
        self.rect(x, y, w, h, fill=fill, dash=dash, sw=sw, rx=rx, stroke=stroke)
        lines = list(items)
        total = len(lines) * (size + 4) + (len(sub or []) * (subsize + 3))
        ty = y + (h - total) / 2 + size
        for i, s in enumerate(lines):
            self.text(x + w / 2, ty + i * (size + 4), s, size=size, weight="bold" if i == 0 else "normal")
        for j, s in enumerate(sub or []):
            self.text(x + w / 2, ty + len(lines) * (size + 4) + j * (subsize + 3) - 2, s, size=subsize, fill=GREY)

    def package(self, x, y, w, h, name, fill="#fff", dash=None, tabw=None, size=14, items=None, stereo=None):
        tabw = tabw or min(w * 0.55, max(70, len(name) * 9 + 24))
        self.add(f'<path d="M{x} {y} H{x + tabw} V{y + 24} H{x + w} V{y + h} H{x} Z" fill="{fill}" stroke="{INK}" stroke-width="1.4" stroke-linejoin="round"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")
        self.add(f'<line x1="{x}" y1="{y + 24}" x2="{x + tabw}" y2="{y + 24}" stroke="{INK}" stroke-width="1.4"/>')
        self.text(x + tabw / 2, y + 17, name, size=size - 1, weight="bold")
        if stereo:
            self.text(x + w / 2, y + 44, f"«{stereo}»", size=11.5, fill=GREY)
        for i, s in enumerate(items or []):
            self.text(x + w / 2, y + 48 + (14 if stereo else 0) + i * 16, s, size=12, fill=INK)

    def component(self, x, y, w, h, items, fill="#fff", dash=None, size=13, sub=None, stereo=True, top=False):
        self.rect(x, y, w, h, fill=fill, dash=dash, rx=3, sw=1.4)
        # component icon
        ix, iy = x + w - 26, y + 7
        self.rect(ix, iy, 18, 12, fill="#fff", rx=1, sw=1.1)
        self.rect(ix - 4, iy + 2, 8, 3.5, fill="#fff", rx=0.5, sw=1)
        self.rect(ix - 4, iy + 7, 8, 3.5, fill="#fff", rx=0.5, sw=1)
        total = len(items) * (size + 4) + len(sub or []) * 15
        ty = y + (h - total) / 2 + size + (6 if stereo else 0)
        if top:
            ty = y + 40
        if stereo:
            self.text(x + w / 2 - 6, y + 16, "«component»", size=10.5, fill=GREY)
        for i, s in enumerate(items):
            self.text(x + w / 2 - 6, ty + i * (size + 4), s, size=size, weight="bold" if i == 0 else "normal")
        for j, s in enumerate(sub or []):
            self.text(x + w / 2 - 6, ty + len(items) * (size + 4) + j * 15 - 2, s, size=11.5, fill=GREY)

    def node3d(self, x, y, w, h, stereo, name, fill=LIGHT, d=14):
        """UML 3-D node box. Interior is (x, y+d, w-d, h-d)."""
        self.add(f'<path d="M{x} {y + d} L{x + d} {y} H{x + w} V{y + h - d} L{x + w - d} {y + h} H{x} Z" fill="{fill}" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>')
        self.add(f'<path d="M{x} {y + d} H{x + w - d} L{x + w} {y} M{x + w - d} {y + d} V{y + h}" fill="none" stroke="{INK}" stroke-width="1.5"/>')
        self.text(x + (w - d) / 2, y + d + 20, f"«{stereo}»", size=11.5, fill=GREY)
        self.text(x + (w - d) / 2, y + d + 38, name, size=14, weight="bold")

    def artifact(self, x, y, w, h, name, stereo="artifact", sub=None, fill="#fff", size=12.5):
        self.rect(x, y, w, h, fill=fill, rx=2, sw=1.3)
        # folded corner
        self.add(f'<path d="M{x + w - 14} {y} V{y + 14} H{x + w}" fill="#fff" stroke="{INK}" stroke-width="1.2"/>')
        self.text(x + w / 2 - 4, y + 16, f"«{stereo}»", size=10.5, fill=GREY)
        self.text(x + w / 2 - 4, y + 33, name, size=size, weight="bold")
        for j, s in enumerate(sub or []):
            self.text(x + w / 2 - 4, y + 49 + j * 14, s, size=11, fill=GREY)

    def label(self, x, y, s, size=11.5, anchor="middle", fill=GREY, italic=True):
        self.text(x, y, s, size=size, anchor=anchor, fill=fill, italic=italic, halo=True)

    def assembly(self, x_left, x_right, y, name, ball_back=50, label_dy=-14):
        """Ball-and-socket assembly: consumer edge at x_left, provider edge at x_right (provider on the right)."""
        cx = x_right - ball_back
        self.line(x_left, y, cx - 10, y, sw=1.4)
        self.line(cx + 7, y, x_right, y, sw=1.4)
        self.lollipop(cx, y)
        self.socket(cx, y, "right", r=10)
        self.label(cx, y + label_dy - 4, name, size=11)

    def lollipop(self, cx, cy, r=7):
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="{INK}" stroke-width="1.4"/>')

    def socket(self, cx, cy, direction="right", r=9):
        """Required-interface half circle opening towards `direction`."""
        if direction == "right":
            d = f"M{cx} {cy - r} A{r} {r} 0 0 0 {cx} {cy + r}"
        elif direction == "left":
            d = f"M{cx} {cy - r} A{r} {r} 0 0 1 {cx} {cy + r}"
        elif direction == "down":
            d = f"M{cx - r} {cy} A{r} {r} 0 0 0 {cx + r} {cy}"
        else:
            d = f"M{cx - r} {cy} A{r} {r} 0 0 1 {cx + r} {cy}"
        self.add(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.5"/>')

    def cylinder(self, x, y, w, h, items, fill="#fff", sub=None):
        ry = 16
        self.add(f'<path d="M{x} {y + ry} V{y + h - ry} A{w / 2} {ry} 0 0 0 {x + w} {y + h - ry} V{y + ry}" fill="{fill}" stroke="{INK}" stroke-width="1.5"/>')
        self.add(f'<ellipse cx="{x + w / 2}" cy="{y + ry}" rx="{w / 2}" ry="{ry}" fill="{fill}" stroke="{INK}" stroke-width="1.5"/>')
        ty = y + 2 * ry + 22
        for i, s in enumerate(items):
            self.text(x + w / 2, ty + i * 18, s, size=14, weight="bold" if i == 0 else "normal")
        for j, s in enumerate(sub or []):
            self.text(x + w / 2, ty + len(items) * 18 + j * 15, s, size=11.5, fill=GREY)

    def actor(self, cx, cy, name, scale=1.0):
        s = scale
        self.add(f'<circle cx="{cx}" cy="{cy - 26 * s}" r="{8 * s}" fill="#fff" stroke="{INK}" stroke-width="1.5"/>')
        self.line(cx, cy - 18 * s, cx, cy + 8 * s, sw=1.5)
        self.line(cx - 14 * s, cy - 8 * s, cx + 14 * s, cy - 8 * s, sw=1.5)
        self.line(cx, cy + 8 * s, cx - 12 * s, cy + 26 * s, sw=1.5)
        self.line(cx, cy + 8 * s, cx + 12 * s, cy + 26 * s, sw=1.5)
        self.text(cx, cy + 44 * s, name, size=13, weight="bold")

    def save(self, path):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
               f'<defs>{self.defs}</defs><rect width="100%" height="100%" fill="#fff"/>' + "".join(self.parts) + "</svg>")
        open(path, "w", encoding="utf-8").write(svg)
