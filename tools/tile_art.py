"""Unique key-face artwork for the DaVinci Resolve shortcuts plugin.

Every key gets a stable, slug-seeded look: a page colour with a per-key hue
shift, its own background pattern and glow position, a large faint watermark
and a small semantic icon chip. Labels and full key combinations stay readable.
"""
from __future__ import annotations

import colorsys
import hashlib
import math
import random
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT_CANDIDATES = {
    "bold": ["C:/Windows/Fonts/segoeuib.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "regular": ["C:/Windows/Fonts/segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
}
FONT_PATHS = {}
for _weight, _candidates in FONT_CANDIDATES.items():
    for _candidate in _candidates:
        if Path(_candidate).exists():
            FONT_PATHS[_weight] = _candidate
            break
    else:
        raise FileNotFoundError(f"No usable {_weight} font found")


@lru_cache(maxsize=None)
def font(size: float, weight: str = "bold") -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATHS[weight], max(1, int(round(size))))


def hx(value: str):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t: float):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def rgba(color, alpha: int):
    return (color[0], color[1], color[2], alpha)


def hsv_shift(rgb, hue_deg: float = 0.0, sat_delta: float = 0.0, val_delta: float = 0.0):
    h, s, v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    r, g, b = colorsys.hsv_to_rgb(
        (h + hue_deg / 360.0) % 1.0,
        min(1.0, max(0.0, s + sat_delta)),
        min(1.0, max(0.0, v + val_delta)),
    )
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def tile_seed(slug: str) -> int:
    return int.from_bytes(hashlib.sha1(slug.encode("utf-8")).digest()[:8], "big")


def gradient_bg(width: int, height: int, top=(27, 34, 50), bottom=(9, 13, 22)) -> Image.Image:
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        draw.line([(0, y), (width, y)], fill=mix(top, bottom, y / max(1, height - 1)))
    return img


def wrap_words(text: str, fnt: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    for word in words:
        trial = word if not current else f"{current} {word}"
        if probe.textlength(trial, font=fnt) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    # Avoid a lonely short word on the second line (for example "Lock Audio" / "1").
    if len(lines) == 2 and len(words) > 1:
        best = lines
        best_w = max(probe.textlength(line, font=fnt) for line in lines)
        for cut in range(1, len(words)):
            a, b = " ".join(words[:cut]), " ".join(words[cut:])
            wa, wb = probe.textlength(a, font=fnt), probe.textlength(b, font=fnt)
            if wa <= max_width and wb <= max_width and max(wa, wb) < best_w - 0.5:
                best, best_w = [a, b], max(wa, wb)
        lines = best
    return lines


class GlyphPen:
    """Draw a 24x24 line icon at any centre and size."""

    def __init__(self, draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float, color):
        self.d = draw
        self.cx = cx
        self.cy = cy
        self.s = size / 24.0
        self.color = color

    def pt(self, x: float, y: float):
        return (self.cx + (x - 12.0) * self.s, self.cy + (y - 12.0) * self.s)

    def _w(self, width: float) -> int:
        return max(1, int(round(width * self.s)))

    def line(self, pts, width: float = 2.1, closed: bool = False):
        pts = [self.pt(x, y) for x, y in pts]
        if closed:
            pts = pts + [pts[0]]
        w = self._w(width)
        self.d.line(pts, fill=self.color, width=w, joint="curve")
        if w >= 2:
            r = w / 2.0
            for x, y in (pts[0], pts[-1]):
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=self.color)

    def poly(self, pts, width: float = 2.1, fill: bool = False, closed: bool = True):
        if fill:
            self.d.polygon([self.pt(x, y) for x, y in pts], fill=self.color)
        else:
            self.line(pts, width, closed=closed)

    def circle(self, cx: float, cy: float, r: float, width: float = 2.1, fill: bool = False):
        x, y = self.pt(cx, cy)
        rr = r * self.s
        if fill:
            self.d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=self.color)
        else:
            self.d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=self.color, width=self._w(width))

    def pieslice(self, cx: float, cy: float, r: float, start: float, end: float):
        x, y = self.pt(cx, cy)
        rr = r * self.s
        self.d.pieslice([x - rr, y - rr, x + rr, y + rr], start=start, end=end, fill=self.color)

    def rect(self, x0: float, y0: float, x1: float, y1: float, r: float = 0.0,
             width: float = 2.1, fill: bool = False):
        p0, p1 = self.pt(x0, y0), self.pt(x1, y1)
        rr = r * self.s
        if fill:
            self.d.rounded_rectangle([p0[0], p0[1], p1[0], p1[1]], radius=rr, fill=self.color)
        else:
            self.d.rounded_rectangle([p0[0], p0[1], p1[0], p1[1]], radius=rr,
                                     outline=self.color, width=self._w(width))

    def arc(self, cx: float, cy: float, rx: float, ry: float, start: float, end: float,
            width: float = 2.1):
        x, y = self.pt(cx, cy)
        rxs, rys = rx * self.s, ry * self.s
        self.d.arc([x - rxs, y - rys, x + rxs, y + rys], start=start, end=end,
                   fill=self.color, width=self._w(width))

    def arc_pt(self, cx: float, cy: float, rx: float, ry: float, angle: float):
        a = math.radians(angle)
        return (cx + rx * math.cos(a), cy + ry * math.sin(a))

    def head(self, tip, dx: float, dy: float, size: float = 4.4):
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        px, py = -uy, ux
        bx, by = tip[0] - ux * size, tip[1] - uy * size
        pts = [tip, (bx + px * size * 0.62, by + py * size * 0.62),
               (bx - px * size * 0.62, by - py * size * 0.62)]
        self.d.polygon([self.pt(*pt) for pt in pts], fill=self.color)

    def arrow(self, start, tip, dx: float, dy: float, width: float = 2.2, size: float = 4.2):
        self.line([start, tip], width)
        self.head(tip, dx, dy, size)

    def pin(self, cx: float, cy: float, r: float, tip_y: float):
        pts = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
               for a in [125 + i * (270 / 12) for i in range(13)]]
        pts.append((cx, tip_y))
        self.poly(pts, width=2.0)
        self.circle(cx, cy, max(1.2, r * 0.34), fill=True)


# === GLYPHS ===
def draw_glyph(draw: ImageDraw.ImageDraw, glyph: str, cx: float, cy: float,
               size: float, color):
    """Draw one named 24x24 icon with its centre at (cx, cy)."""
    p = GlyphPen(draw, cx, cy, size, color)

    if glyph == "play":
        p.poly([(8, 5), (19, 12), (8, 19)], fill=True)
    elif glyph == "reverse":
        p.poly([(16, 5), (5, 12), (16, 19)], fill=True)
    elif glyph == "stop":
        p.rect(6.8, 6.8, 17.2, 17.2, r=1.6, fill=True)
    elif glyph == "pause":
        p.rect(6.5, 6, 10.3, 18, r=1.1, fill=True)
        p.rect(13.7, 6, 17.5, 18, r=1.1, fill=True)
    elif glyph == "step-back":
        p.rect(4.6, 5, 7.4, 19, r=1.0, fill=True)
        p.poly([(18.4, 5), (8.6, 12), (18.4, 19)], fill=True)
    elif glyph == "step-fwd":
        p.poly([(5.6, 5), (15.4, 12), (5.6, 19)], fill=True)
        p.rect(16.6, 5, 19.4, 19, r=1.0, fill=True)
    elif glyph == "skip-back":
        p.line([(12.5, 5.5), (6, 12), (12.5, 18.5)], 2.7)
        p.line([(20, 5.5), (13.5, 12), (20, 18.5)], 2.7)
    elif glyph == "skip-fwd":
        p.line([(11.5, 5.5), (18, 12), (11.5, 18.5)], 2.7)
        p.line([(4, 5.5), (10.5, 12), (4, 18.5)], 2.7)
    elif glyph == "fast-back":
        p.poly([(12, 5), (4.5, 12), (12, 19)], fill=True)
        p.poly([(20.2, 5), (12.7, 12), (20.2, 19)], fill=True)
    elif glyph == "fast-fwd":
        p.poly([(11.8, 5), (19.3, 12), (11.8, 19)], fill=True)
        p.poly([(3.6, 5), (11.1, 12), (3.6, 19)], fill=True)
    elif glyph == "loop":
        p.arc(12, 12, 7.2, 7.2, 20, 155, 2.2)
        end = p.arc_pt(12, 12, 7.2, 7.2, 155)
        tx, ty = -math.sin(math.radians(155)), math.cos(math.radians(155))
        p.head((end[0] + tx * 1.7, end[1] + ty * 1.7), tx, ty, 4.8)
        p.arc(12, 12, 7.2, 7.2, 200, 335, 2.2)
        end2 = p.arc_pt(12, 12, 7.2, 7.2, 335)
        tx2, ty2 = -math.sin(math.radians(335)), math.cos(math.radians(335))
        p.head((end2[0] + tx2 * 1.7, end2[1] + ty2 * 1.7), tx2, ty2, 4.8)
    elif glyph == "reset":
        p.arc(12, 12, 7.3, 7.3, 35, 320, 2.2)
        end = p.arc_pt(12, 12, 7.3, 7.3, 320)
        tx, ty = -math.sin(math.radians(320)), math.cos(math.radians(320))
        p.head((end[0] + tx * 1.6, end[1] + ty * 1.6), tx, ty, 4.8)
    elif glyph == "range-play":
        p.line([(8.2, 4.5), (5.2, 4.5), (5.2, 19.5), (8.2, 19.5)], 2.0)
        p.line([(15.8, 4.5), (18.8, 4.5), (18.8, 19.5), (15.8, 19.5)], 2.0)
        p.poly([(10.2, 8.2), (15.2, 12), (10.2, 15.8)], fill=True)
    elif glyph == "clock":
        p.circle(12, 12, 8.0, 2.1)
        p.line([(12, 7.2), (12, 12), (16.2, 12)], 2.1)
    elif glyph == "gauge":
        p.arc(12, 15, 8.0, 8.0, 180, 360, 2.3)
        p.line([(12, 15), (17.2, 9.0)], 2.2)
        p.circle(12, 15, 1.7, fill=True)
    elif glyph == "freeze":
        p.line([(12, 3.5), (12, 20.5)], 2.0)
        p.line([(4.5, 7.8), (19.5, 16.2)], 2.0)
        p.line([(19.5, 7.8), (4.5, 16.2)], 2.0)
        for x, y, dx, dy in ((12, 3.5, -1, 1), (12, 3.5, 1, 1), (12, 20.5, -1, -1), (12, 20.5, 1, -1)):
            p.line([(x, y), (x + dx * 2.2, y + dy * 2.2 * 0.45)], 1.7)
    elif glyph == "scissors":
        p.circle(6.8, 7.2, 3.0, 2.0)
        p.circle(6.8, 16.8, 3.0, 2.0)
        p.line([(9.2, 9.3), (19.2, 16.2)], 2.0)
        p.line([(9.2, 14.7), (19.2, 7.8)], 2.0)
    elif glyph == "blade":
        p.line([(18.2, 3.5), (18.2, 20.5)], 1.8)
        p.poly([(4.4, 16.7), (13.4, 6.7), (17.4, 10.2), (8.4, 20.2)], fill=True)
    elif glyph == "cut-point":
        p.line([(12, 3.5), (12, 20.5)], 2.4)
        p.arrow((9.4, 12), (4.6, 12), -1, 0, 2.2, 4.0)
        p.arrow((14.6, 12), (19.4, 12), 1, 0, 2.2, 4.0)
    elif glyph == "ripple":
        for idx, y0 in enumerate((6.8, 12.0, 17.2)):
            pts = []
            x = 3.4
            while x <= 20.7:
                pts.append((x, y0 + 1.9 * math.sin(x * 0.72 + idx * 1.15 + 0.5)))
                x += 0.75
            p.line(pts, 1.8)
    elif glyph == "trash":
        p.line([(5, 6.8), (19, 6.8)], 2.2)
        p.line([(9, 6.8), (9, 4.4), (15, 4.4), (15, 6.8)], 2.0)
        p.line([(6.8, 6.8), (7.7, 20.4), (16.3, 20.4), (17.2, 6.8)], 2.1)
        p.line([(10.1, 10), (10.6, 17.6)], 1.8)
        p.line([(13.9, 10), (13.4, 17.6)], 1.8)
    elif glyph == "trim":
        p.line([(8.2, 4.5), (4.6, 4.5), (4.6, 19.5), (8.2, 19.5)], 2.1)
        p.line([(15.8, 4.5), (19.4, 4.5), (19.4, 19.5), (15.8, 19.5)], 2.1)
        p.line([(9.4, 12), (14.6, 12)], 2.1)
        p.head((9.0, 12), -1, 0, 3.3)
        p.head((15.0, 12), 1, 0, 3.3)
    elif glyph == "trim-start":
        p.line([(8.2, 4.5), (4.6, 4.5), (4.6, 19.5), (8.2, 19.5)], 2.2)
        p.arrow((8.6, 12), (19.5, 12), 1, 0, 2.2, 4.3)
    elif glyph == "trim-end":
        p.line([(15.8, 4.5), (19.4, 4.5), (19.4, 19.5), (15.8, 19.5)], 2.2)
        p.arrow((15.4, 12), (4.5, 12), -1, 0, 2.2, 4.3)
    elif glyph == "extend":
        p.line([(19.2, 4.5), (19.2, 19.5)], 2.3)
        p.arrow((3.8, 12), (16.6, 12), 1, 0, 2.2, 4.3)
    elif glyph == "slip":
        p.rect(4.6, 5, 7.4, 19, r=1.0, fill=True)
        p.rect(16.6, 5, 19.4, 19, r=1.0, fill=True)
        p.arrow((8.8, 9), (15.2, 9), 1, 0, 2.0, 3.4)
        p.arrow((15.2, 15), (8.8, 15), -1, 0, 2.0, 3.4)
    elif glyph == "insert":
        p.rect(4.0, 16.2, 10.2, 20.2, r=1.2, fill=True)
        p.rect(13.8, 16.2, 20.0, 20.2, r=1.2, fill=True)
        p.arrow((12, 3.4), (12, 14.2), 0, 1, 2.2, 4.2)
    elif glyph == "overwrite":
        p.rect(4.8, 16.6, 19.2, 20.3, r=1.3, fill=True)
        p.arrow((12, 3.4), (12, 14.0), 0, 1, 2.2, 4.2)
    elif glyph == "append":
        p.rect(17.0, 4.6, 20.0, 19.4, r=1.1, fill=True)
        p.arrow((3.6, 12), (15.8, 12), 1, 0, 2.2, 4.3)
    elif glyph == "fit":
        for pts in ([(4, 8.5), (4, 4), (8.5, 4)], [(15.5, 4), (20, 4), (20, 8.5)],
                    [(20, 15.5), (20, 20), (15.5, 20)], [(8.5, 20), (4, 20), (4, 15.5)]):
            p.line(pts, 2.1)
        p.rect(9, 9, 15, 15, r=1.6, fill=True)
    elif glyph == "expand":
        p.arrow((9.8, 9.8), (4.6, 4.6), -1, -1, 2.1, 3.8)
        p.arrow((14.2, 9.8), (19.4, 4.6), 1, -1, 2.1, 3.8)
        p.arrow((9.8, 14.2), (4.6, 19.4), -1, 1, 2.1, 3.8)
        p.arrow((14.2, 14.2), (19.4, 19.4), 1, 1, 2.1, 3.8)
    elif glyph == "collapse":
        p.arrow((4.4, 4.4), (9.2, 9.2), 1, 1, 2.1, 3.8)
        p.arrow((19.6, 4.4), (14.8, 9.2), -1, 1, 2.1, 3.8)
        p.arrow((4.4, 19.6), (9.2, 14.8), 1, -1, 2.1, 3.8)
        p.arrow((19.6, 19.6), (14.8, 14.8), -1, -1, 2.1, 3.8)
    elif glyph in ("zoom-in", "zoom-out"):
        p.circle(10.4, 10.4, 6.2, 2.1)
        p.line([(15.1, 15.1), (20.4, 20.4)], 2.4)
        p.line([(7.6, 10.4), (13.2, 10.4)], 2.1)
        if glyph == "zoom-in":
            p.line([(10.4, 7.6), (10.4, 13.2)], 2.1)
    elif glyph == "magnet":
        p.line([(5.2, 4.2), (5.2, 12.8)], 2.5)
        p.line([(18.8, 4.2), (18.8, 12.8)], 2.5)
        p.arc(12, 12.8, 6.8, 6.8, 0, 180, 2.5)
        p.rect(3.6, 3.0, 6.8, 6.2, r=0.8, fill=True)
        p.rect(17.2, 3.0, 20.4, 6.2, r=0.8, fill=True)
    elif glyph == "link":
        p.rect(3.4, 8.6, 13.2, 15.4, r=3.3, width=2.0)
        p.rect(10.8, 8.6, 20.6, 15.4, r=3.3, width=2.0)
    elif glyph == "group":
        p.circle(6.4, 17.2, 2.8, 2.0)
        p.circle(12, 6.6, 2.8, 2.0)
        p.circle(17.6, 17.2, 2.8, 2.0)
        p.line([(8.4, 15.2), (10.4, 9.2)], 1.8)
        p.line([(13.6, 9.2), (15.6, 15.2)], 1.8)
        p.line([(9.2, 17.6), (14.8, 17.6)], 1.8)
    elif glyph == "lock":
        p.arc(12, 10.0, 4.2, 4.6, 180, 360, 2.2)
        p.line([(7.8, 10.0), (7.8, 12.4)], 2.2)
        p.line([(16.2, 10.0), (16.2, 12.4)], 2.2)
        p.rect(5.4, 11.6, 18.6, 20.4, r=2.2, width=2.1)
        p.circle(12, 15.4, 1.5, fill=True)
        p.line([(12, 16.2), (12, 18.0)], 1.9)
    elif glyph == "flag":
        p.line([(6, 3.4), (6, 20.8)], 2.2)
        p.poly([(6.2, 4.7), (19, 7.6), (6.2, 11.0)], fill=True)
    elif glyph in ("marker-add", "marker-del", "marker-nav", "marker"):
        if glyph == "marker":
            p.pin(12, 9.3, 4.8, 20.6)
        else:
            p.pin(8.9, 9.7, 4.1, 20.0)
            if glyph == "marker-add":
                p.line([(15.4, 6.2), (20.8, 6.2)], 2.2)
                p.line([(18.1, 3.5), (18.1, 8.9)], 2.2)
            elif glyph == "marker-del":
                p.line([(15.6, 3.9), (20.4, 8.7)], 2.1)
                p.line([(20.4, 3.9), (15.6, 8.7)], 2.1)
            else:
                p.arrow((14.2, 12.4), (20.2, 12.4), 1, 0, 2.2, 4.0)
    elif glyph == "mark-in":
        p.line([(9, 4.5), (5.2, 4.5), (5.2, 19.5), (9, 19.5)], 2.2)
        p.circle(12.4, 12, 2.1, fill=True)
    elif glyph == "mark-out":
        p.line([(15, 4.5), (18.8, 4.5), (18.8, 19.5), (15, 19.5)], 2.2)
        p.circle(11.6, 12, 2.1, fill=True)
    elif glyph == "mark-clip":
        p.line([(8.2, 4.5), (4.6, 4.5), (4.6, 19.5), (8.2, 19.5)], 2.1)
        p.line([(15.8, 4.5), (19.4, 4.5), (19.4, 19.5), (15.8, 19.5)], 2.1)
        p.circle(12, 12, 2.0, fill=True)
    elif glyph == "mark-selection":
        for pts in ([(4, 8.5), (4, 4), (8.5, 4)], [(15.5, 4), (20, 4), (20, 8.5)],
                    [(20, 15.5), (20, 20), (15.5, 20)], [(8.5, 20), (4, 20), (4, 15.5)]):
            p.line(pts, 2.0)
        p.poly([(12, 9.3), (14.7, 12), (12, 14.7), (9.3, 12)], fill=True)
    elif glyph == "erase":
        p.line([(8.2, 4.5), (4.6, 4.5), (4.6, 19.5), (8.2, 19.5)], 2.1)
        p.line([(11.4, 8.6), (19.4, 15.4)], 2.1)
        p.line([(19.4, 8.6), (11.4, 15.4)], 2.1)
    elif glyph == "cursor":
        p.poly([(5.2, 3.4), (18.6, 11.4), (12.1, 13.0), (9.1, 20.0)], fill=True)
    elif glyph == "cursor-x":
        p.poly([(4.2, 3.4), (13.6, 8.8), (9.2, 10.2), (7.2, 15.8)], fill=True)
        p.line([(14.4, 14.8), (20.2, 20.4)], 2.1)
        p.line([(20.2, 14.8), (14.4, 20.4)], 2.1)
    elif glyph == "playhead":
        p.line([(12, 3.6), (12, 20.6)], 2.0)
        p.poly([(7.8, 3.2), (16.2, 3.2), (12, 8.4)], fill=True)
        p.line([(6.2, 15.6), (17.8, 15.6)], 2.1)
    elif glyph == "keyframe":
        p.line([(12, 4.5), (19.5, 12), (12, 19.5), (4.5, 12)], 2.2, closed=True)
        p.circle(12, 12, 1.7, fill=True)
    elif glyph == "keyframe-add":
        p.line([(12, 4.8), (19.2, 12), (12, 19.2), (4.8, 12)], 2.1, closed=True)
        p.line([(9.4, 12), (14.6, 12)], 2.0)
        p.line([(12, 9.4), (12, 14.6)], 2.0)
    elif glyph == "keyframe-del":
        p.line([(12, 4.8), (19.2, 12), (12, 19.2), (4.8, 12)], 2.1, closed=True)
        p.line([(9.5, 9.5), (14.5, 14.5)], 2.0)
        p.line([(14.5, 9.5), (9.5, 14.5)], 2.0)
    elif glyph == "keyframe-prev":
        p.line([(15.2, 7.8), (19.6, 12), (15.2, 16.2), (10.8, 12)], 2.1, closed=True)
        p.line([(7.8, 7.2), (3.8, 12), (7.8, 16.8)], 2.3)
    elif glyph == "keyframe-next":
        p.line([(8.8, 7.8), (13.2, 12), (8.8, 16.2), (4.4, 12)], 2.1, closed=True)
        p.line([(16.2, 7.2), (20.2, 12), (16.2, 16.8)], 2.3)
    elif glyph == "swap":
        p.arrow((4.5, 8.2), (18.8, 8.2), 1, 0, 2.1, 4.0)
        p.arrow((19.5, 15.8), (5.2, 15.8), -1, 0, 2.1, 4.0)
    elif glyph == "arrow-left":
        p.arrow((20, 12), (4.8, 12), -1, 0, 2.3, 4.6)
    elif glyph == "arrow-right":
        p.arrow((4, 12), (19.2, 12), 1, 0, 2.3, 4.6)
    elif glyph == "arrow-up":
        p.arrow((12, 20), (12, 4.8), 0, -1, 2.3, 4.6)
    elif glyph == "arrow-down":
        p.arrow((12, 4), (12, 19.2), 0, 1, 2.3, 4.6)
    elif glyph == "gap":
        p.rect(4.6, 5, 7.4, 19, r=1.0, fill=True)
        p.rect(16.6, 5, 19.4, 19, r=1.0, fill=True)
        p.arrow((8.6, 12), (15.0, 12), 1, 0, 2.0, 3.4)
    elif glyph == "undo":
        p.line([(8.8, 4.2), (4.4, 8.6), (8.8, 13.0)], 2.2)
        p.line([(4.4, 8.6), (13.8, 8.6)], 2.2)
        p.arc(13.8, 14.2, 5.6, 5.6, -90, 90, 2.2)
        p.line([(13.8, 19.8), (10.8, 19.8)], 2.2)
    elif glyph == "redo":
        p.line([(15.2, 4.2), (19.6, 8.6), (15.2, 13.0)], 2.2)
        p.line([(19.6, 8.6), (10.2, 8.6)], 2.2)
        p.arc(10.2, 14.2, 5.6, 5.6, 90, 270, 2.2)
        p.line([(10.2, 19.8), (13.2, 19.8)], 2.2)
    elif glyph == "save":
        p.rect(4.0, 4.0, 20.0, 20.0, r=2.4, width=2.1)
        p.rect(8.4, 4.4, 14.9, 8.9, r=0.8, fill=True)
        p.rect(7.8, 13.0, 16.2, 19.6, r=1.0, width=1.8)
        p.line([(9.6, 16.2), (14.4, 16.2)], 1.7)
    elif glyph == "new":
        p.rect(4.4, 4.4, 19.6, 19.6, r=3.0, width=2.2)
        p.line([(12, 8.0), (12, 16.0)], 2.2)
        p.line([(8.0, 12), (16.0, 12)], 2.2)
    elif glyph == "import":
        p.line([(5.0, 12.8), (5.0, 19.8), (19.0, 19.8), (19.0, 12.8)], 2.1)
        p.arrow((12, 3.6), (12, 16.0), 0, 1, 2.2, 4.3)
    elif glyph == "export":
        p.line([(5.0, 12.8), (5.0, 19.8), (19.0, 19.8), (19.0, 12.8)], 2.1)
        p.arrow((12, 16.8), (12, 4.0), 0, -1, 2.2, 4.3)
    elif glyph == "folder":
        p.line([(3.6, 7.2), (9.4, 7.2), (11.4, 9.6), (20.4, 9.6), (20.4, 19.4), (3.6, 19.4)], 2.1, closed=True)
    elif glyph == "folder-plus":
        p.line([(3.6, 8.4), (9.2, 8.4), (11.2, 10.8), (20.4, 10.8), (20.4, 20.0), (3.6, 20.0)], 2.1, closed=True)
        p.line([(12, 12.4), (12, 17.4)], 2.1)
        p.line([(9.5, 14.9), (14.5, 14.9)], 2.1)
    elif glyph == "search":
        p.circle(10.4, 10.4, 6.1, 2.2)
        p.line([(15.0, 15.0), (20.4, 20.4)], 2.5)
    elif glyph == "pencil":
        p.line([(4.2, 20.0), (6.1, 14.5), (15.5, 5.0), (19.0, 8.5), (9.6, 18.0)], 2.0, closed=True)
        p.line([(6.1, 14.5), (9.5, 18.0)], 1.7)
        p.line([(13.5, 7.0), (17.0, 10.5)], 1.7)
    elif glyph == "copy":
        p.rect(4.0, 7.4, 14.4, 19.5, r=2.0, width=2.0)
        p.rect(8.6, 4.4, 19.5, 16.5, r=2.0, width=2.0)
    elif glyph == "paste":
        p.rect(5.0, 5.2, 19.0, 20.4, r=2.2, width=2.1)
        p.rect(8.6, 3.4, 15.4, 7.6, r=1.4, fill=True)
        p.line([(8.6, 11.0), (15.4, 11.0)], 1.7)
        p.line([(8.6, 14.6), (15.4, 14.6)], 1.7)
        p.line([(8.6, 18.2), (12.8, 18.2)], 1.7)
    elif glyph == "close":
        p.circle(12, 12, 8.0, 2.2)
        p.line([(8.8, 8.8), (15.2, 15.2)], 2.2)
        p.line([(15.2, 8.8), (8.8, 15.2)], 2.2)
    elif glyph == "settings":
        p.circle(12, 12, 5.6, 2.2)
        p.circle(12, 12, 2.0, 1.8)
        for a in range(0, 360, 45):
            rad = math.radians(a)
            p.line([(12 + 6.0 * math.cos(rad), 12 + 6.0 * math.sin(rad)),
                    (12 + 9.6 * math.cos(rad), 12 + 9.6 * math.sin(rad))], 2.5)
    elif glyph == "keyboard":
        p.rect(3.0, 6.4, 21.0, 17.6, r=2.6, width=2.1)
        for row in range(2):
            for col in range(4 if row == 0 else 3):
                x = 6.4 + col * 3.5 + (0.0 if row == 0 else 1.7)
                y = 9.3 + row * 3.6
                p.rect(x, y, x + 2.0, y + 1.7, r=0.4, fill=True)
        p.line([(8.0, 15.4), (16.0, 15.4)], 1.8)
    elif glyph == "record":
        p.circle(12, 12, 8.2, 2.3)
        p.circle(12, 12, 4.3, fill=True)
    elif glyph == "photo":
        p.rect(3.4, 5.4, 20.6, 19.0, r=2.5, width=2.1)
        p.circle(8.5, 9.4, 1.7, fill=True)
        p.line([(4.5, 17.4), (10.0, 12.0), (13.5, 15.4), (16.5, 12.5), (20.0, 16.8)], 2.0)
    elif glyph == "photo-x":
        p.rect(3.4, 5.8, 20.6, 19.2, r=2.5, width=2.1)
        p.circle(7.8, 9.8, 1.5, fill=True)
        p.line([(4.6, 17.6), (9.0, 13.2), (12.4, 16.4), (14.8, 14.0)], 2.0)
        p.line([(15.2, 3.4), (20.8, 9.0)], 2.2)
        p.line([(20.8, 3.4), (15.2, 9.0)], 2.2)
    elif glyph == "film":
        p.rect(3.0, 7.4, 15.4, 17.0, r=2.0, width=2.0)
        p.poly([(15.2, 10.8), (20.8, 7.8), (20.8, 16.6), (15.2, 13.6)], fill=True)
    elif glyph == "monitor":
        p.rect(3.0, 4.6, 21.0, 16.4, r=2.4, width=2.1)
        p.line([(12, 16.4), (12, 20.0)], 2.0)
        p.line([(8.0, 20.4), (16.0, 20.4)], 2.0)
        p.poly([(10.0, 7.6), (15.0, 10.5), (10.0, 13.4)], fill=True)
    elif glyph == "camera":
        p.rect(3.0, 7.0, 21.0, 18.6, r=2.5, width=2.1)
        p.line([(7.8, 7.0), (9.3, 4.8), (14.7, 4.8), (16.2, 7.0)], 2.0)
        p.circle(12, 12.8, 3.3, 2.0)
        p.circle(18.0, 9.8, 0.9, fill=True)
    elif glyph == "scopes":
        p.rect(3.0, 4.2, 21.0, 19.8, r=2.2, width=2.0)
        p.rect(6.2, 11.8, 8.4, 16.8, r=0.7, fill=True)
        p.rect(10.8, 7.4, 13.0, 16.8, r=0.7, fill=True)
        p.rect(15.4, 9.8, 17.6, 16.8, r=0.7, fill=True)
    elif glyph == "layers":
        p.line([(12, 3.6), (20.0, 8.0), (12, 12.4), (4.0, 8.0)], 2.1, closed=True)
        p.line([(4.2, 11.8), (12, 16.0), (19.8, 11.8)], 2.0)
        p.line([(4.2, 15.6), (12, 19.8), (19.8, 15.6)], 2.0)
    elif glyph == "grid":
        for x0, y0 in ((4, 4), (13, 4), (4, 13), (13, 13)):
            p.rect(x0, y0, x0 + 7, y0 + 7, r=1.5, width=2.0)
    elif glyph == "list":
        for y, x1 in ((6.6, 20.0), (12.0, 20.0), (17.4, 16.4)):
            p.circle(5.0, y, 1.35, fill=True)
            p.line([(9.0, y), (x1, y)], 2.1)
    elif glyph == "sliders":
        for x, knob in ((6.4, 14.6), (12.0, 8.4), (17.6, 12.6)):
            p.line([(x, 4.2), (x, 19.8)], 2.0)
            p.circle(x, knob, 2.2, fill=True)
    elif glyph == "sort":
        p.rect(4.0, 5.4, 14.2, 8.0, r=1.1, fill=True)
        p.rect(4.0, 10.8, 11.0, 13.4, r=1.1, fill=True)
        p.rect(4.0, 16.2, 8.0, 18.8, r=1.1, fill=True)
        p.arrow((18.4, 5.2), (18.4, 19.4), 0, 1, 2.0, 3.8)
    elif glyph == "sparkles":
        p.poly([(9.5, 2.8), (11.2, 6.9), (15.3, 8.6), (11.2, 10.3), (9.5, 14.4),
                (7.8, 10.3), (3.7, 8.6), (7.8, 6.9)], fill=True)
        p.poly([(17.6, 13.4), (18.6, 15.6), (20.8, 16.6), (18.6, 17.6), (17.6, 19.8),
                (16.6, 17.6), (14.4, 16.6), (16.6, 15.6)], fill=True)
    elif glyph == "wand":
        p.line([(3.8, 20.2), (16.2, 7.8)], 2.4)
        p.line([(18.0, 3.2), (18.0, 8.8)], 1.9)
        p.line([(15.2, 6.0), (20.8, 6.0)], 1.9)
        p.line([(18.0, 12.2), (18.0, 15.4)], 1.6)
        p.line([(16.4, 13.8), (19.6, 13.8)], 1.6)
    elif glyph == "clip-off":
        p.rect(3.0, 6.0, 21.0, 18.0, r=2.5, width=2.1)
        p.line([(5.0, 19.6), (19.0, 4.4)], 2.3)
    elif glyph == "contrast":
        p.pieslice(12, 12, 7.3, -90, 90)
        p.circle(12, 12, 8.1, 2.1)
    elif glyph == "split":
        p.poly([(5.6, 5.6), (18.4, 18.4), (5.6, 18.4)], fill=True)
        p.rect(4.0, 4.0, 20.0, 20.0, r=2.4, width=2.1)
    elif glyph == "version":
        p.line([(4.0, 11.0), (11.0, 4.0), (20.0, 4.0), (20.0, 13.0), (13.0, 20.0)], 2.1, closed=True)
        p.circle(16.0, 8.0, 1.6, fill=True)
    elif glyph == "wave":
        for x0, h in ((3.7, 8.0), (7.45, 14.0), (11.2, 10.0), (14.95, 17.0), (18.7, 7.0)):
            p.rect(x0, 12 - h / 2, x0 + 2.4, 12 + h / 2, r=1.1, fill=True)
    elif glyph == "speaker":
        p.poly([(3.4, 9.0), (7.4, 9.0), (12.4, 5.0), (12.4, 19.0), (7.4, 15.0), (3.4, 15.0)], fill=True)
        p.arc(12.4, 12, 4.6, 4.6, -55, 55, 2.0)
        p.arc(12.4, 12, 7.8, 7.8, -50, 50, 1.8)
    elif glyph in ("volume-up", "volume-down"):
        p.poly([(3.0, 9.5), (6.6, 9.5), (11.0, 5.5), (11.0, 18.5), (6.6, 14.5), (3.0, 14.5)], fill=True)
        p.line([(15.2, 7.0), (21.0, 7.0)], 2.1)
        if glyph == "volume-up":
            p.line([(18.1, 4.1), (18.1, 9.9)], 2.1)
    elif glyph == "wheel":
        p.circle(12, 12, 8.0, 2.1)
        p.circle(12, 12, 2.4, 1.8)
        for a in range(0, 360, 60):
            rad = math.radians(a)
            p.line([(12 + 3.0 * math.cos(rad), 12 + 3.0 * math.sin(rad)),
                    (12 + 7.4 * math.cos(rad), 12 + 7.4 * math.sin(rad))], 1.8)
    elif glyph == "timeline":
        p.rect(4.0, 5.2, 20.0, 8.2, r=1.2, fill=True)
        p.rect(4.0, 10.5, 20.0, 13.5, r=1.2, width=1.9)
        p.rect(10.4, 10.9, 15.4, 13.1, r=0.8, fill=True)
        p.rect(4.0, 15.8, 20.0, 18.8, r=1.2, width=1.8)
        p.rect(4.0, 15.8, 9.0, 18.8, r=1.0, fill=True)
        p.line([(15.4, 3.5), (15.4, 20.5)], 1.9)
        p.poly([(13.5, 3.2), (17.7, 3.2), (15.6, 6.2)], fill=True)
    elif glyph == "node":
        p.circle(6.4, 12, 3.1, 2.0)
        p.circle(17.6, 12, 3.1, 2.0)
        p.line([(9.5, 12), (14.5, 12)], 2.0)
    elif glyph == "nodes":
        p.circle(12, 5.8, 2.8, 2.0)
        p.circle(6.2, 17.4, 2.8, 2.0)
        p.circle(17.8, 17.4, 2.8, 2.0)
        p.line([(10.6, 8.2), (8.2, 14.9)], 1.8)
        p.line([(13.4, 8.2), (15.8, 14.9)], 1.8)
        p.line([(9.0, 17.6), (15.0, 17.6)], 1.8)
    elif glyph == "node-serial":
        p.circle(6.6, 6.6, 3.0, 2.0)
        p.circle(17.4, 17.4, 3.0, 2.0)
        p.line([(8.7, 8.7), (15.3, 15.3)], 2.0)
    elif glyph == "node-parallel":
        p.circle(5.2, 12, 2.7, 2.0)
        p.line([(7.9, 12), (11.8, 12)], 2.0)
        p.line([(11.8, 12), (15.5, 6.2)], 2.0)
        p.line([(11.8, 12), (15.5, 17.8)], 2.0)
        p.circle(18.1, 6.0, 2.5, 2.0)
        p.circle(18.1, 18.0, 2.5, 2.0)
    elif glyph == "node-outside":
        p.circle(12, 12, 7.8, 2.0)
        p.circle(18.4, 6.4, 2.8, fill=True)
    elif glyph == "node-split":
        p.circle(4.4, 12, 1.7, fill=True)
        p.line([(6.1, 12), (11.2, 12)], 2.0)
        p.line([(11.2, 12), (16.2, 6.4)], 2.0)
        p.line([(11.2, 12), (16.2, 17.6)], 2.0)
        p.circle(18.2, 5.8, 2.5, 2.0)
        p.circle(18.2, 18.2, 2.5, 2.0)
    elif glyph == "window-circle":
        p.rect(4.0, 4.0, 20.0, 20.0, r=1.8, width=1.9)
        p.circle(12, 12, 5.1, 2.1)
    elif glyph == "window-linear":
        p.poly([(5.2, 5.2), (12.0, 5.2), (12.0, 18.8), (5.2, 18.8)], fill=True)
        p.rect(4.0, 4.0, 20.0, 20.0, r=1.8, width=1.9)
    elif glyph == "window-polygon":
        p.line([(12, 4.4), (18.6, 8.0), (18.6, 16.0), (12, 19.6), (5.4, 16.0), (5.4, 8.0)], 2.1, closed=True)
    elif glyph == "window-curve":
        p.rect(4.0, 4.0, 20.0, 20.0, r=1.8, width=1.9)
        p.line([(6.2, 17.0), (8.2, 17.0), (10.4, 12.0), (13.6, 12.0), (15.8, 7.0), (17.8, 7.0)], 2.1)
    elif glyph == "window-box":
        p.rect(4.2, 4.2, 19.8, 19.8, r=1.6, width=2.1)
        for x, y in ((4.2, 4.2), (19.8, 4.2), (4.2, 19.8), (19.8, 19.8)):
            p.circle(x, y, 1.8, fill=True)
    elif glyph == "transition":
        p.circle(8.8, 12, 5.6, 2.1)
        p.circle(15.2, 12, 5.6, 2.1)
    elif glyph in ("memory", "memory-save", "memory-load"):
        p.line([(6.4, 3.6), (17.6, 3.6), (17.6, 20.4), (12, 16.4), (6.4, 20.4)], 2.1, closed=True)
        if glyph == "memory-save":
            p.line([(9.4, 9.0), (14.6, 9.0)], 2.1)
            p.line([(12, 6.4), (12, 11.6)], 2.1)
        elif glyph == "memory-load":
            p.arrow((12, 12.6), (12, 6.6), 0, -1, 2.1, 3.6)
    elif glyph == "tracks":
        p.rect(4.0, 5.2, 20.0, 8.4, r=1.1, width=1.8)
        p.rect(4.0, 10.4, 20.0, 13.6, r=1.1, fill=True)
        p.rect(4.0, 15.6, 20.0, 18.8, r=1.1, width=1.8)
    elif glyph == "track-target":
        p.line([(10.8, 6.6), (20.0, 6.6)], 2.1)
        p.line([(10.8, 12.0), (20.0, 12.0)], 2.1)
        p.line([(10.8, 17.4), (20.0, 17.4)], 2.1)
        p.arrow((3.2, 12), (9.6, 12), 1, 0, 2.1, 3.9)
    elif glyph == "track-check":
        p.line([(11.2, 6.6), (20.0, 6.6)], 2.0)
        p.line([(11.2, 12.0), (20.0, 12.0)], 2.0)
        p.line([(11.2, 17.4), (20.0, 17.4)], 2.0)
        p.line([(3.4, 11.8), (6.0, 14.6), (10.4, 8.8)], 2.3)
    elif glyph == "target":
        p.circle(12, 12, 7.8, 2.0)
        for pts in ([(12, 2.8), (12, 6.8)], [(12, 17.2), (12, 21.2)],
                    [(2.8, 12), (6.8, 12)], [(17.2, 12), (21.2, 12)]):
            p.line(pts, 2.0)
        p.circle(12, 12, 1.8, fill=True)
    elif glyph == "live":
        p.circle(12, 12, 2.2, fill=True)
        p.arc(12, 12, 5.8, 5.8, -42, 42, 2.0)
        p.arc(12, 12, 5.8, 5.8, 138, 222, 2.0)
        p.arc(12, 12, 8.7, 8.7, -38, 38, 1.8)
        p.arc(12, 12, 8.7, 8.7, 142, 218, 1.8)
    elif glyph == "toggle":
        p.rect(4.0, 8.0, 20.0, 16.0, r=4.0, width=2.0)
        p.circle(16.0, 12.0, 2.4, fill=True)
    elif glyph == "render":
        p.rect(4.2, 11.0, 19.8, 20.0, r=1.8, width=2.1)
        p.line([(4.0, 8.8), (18.0, 4.4), (19.2, 7.2), (5.2, 11.6)], 2.0, closed=True)
    elif glyph == "spark":
        p.poly([(12, 3.2), (14.2, 9.8), (20.8, 12), (14.2, 14.2), (12, 20.8),
                (9.8, 14.2), (3.2, 12), (9.8, 9.8)], fill=True)
    elif glyph == "bolt":
        p.poly([(13.4, 3.2), (5.4, 13.4), (11.0, 13.4), (9.6, 20.8), (19.0, 10.4), (13.0, 10.4)], fill=True)
    elif glyph == "hex":
        p.line([(12, 3.8), (19.2, 7.9), (19.2, 16.1), (12, 20.2), (4.8, 16.1), (4.8, 7.9)], 2.2, closed=True)
    elif glyph == "prism":
        p.line([(12, 4.0), (20.2, 19.8), (3.8, 19.8)], 2.1, closed=True)
        p.line([(12, 4.0), (12, 19.8)], 1.8)
    elif glyph == "chevrons":
        p.line([(5.0, 5.5), (11.8, 12), (5.0, 18.5)], 2.6)
        p.line([(12.2, 5.5), (19.0, 12), (12.2, 18.5)], 2.6)
    elif glyph == "rings":
        p.circle(12, 12, 8.0, 2.1)
        p.circle(12, 12, 4.0, 2.1)
    elif glyph == "orbit":
        p.circle(12, 12, 8.0, 2.0)
        p.circle(17.4, 6.6, 2.3, fill=True)
    elif glyph == "diamond":
        p.line([(12, 3.8), (20.2, 12), (12, 20.2), (3.8, 12)], 2.2, closed=True)
        p.poly([(12, 8.2), (15.8, 12), (12, 15.8), (8.2, 12)], fill=True)
    elif glyph == "pinwheel":
        p.poly([(12, 12), (12, 3.8), (16.2, 8.2)], fill=True)
        p.poly([(12, 12), (20.2, 12), (15.8, 16.2)], fill=True)
        p.poly([(12, 12), (12, 20.2), (7.8, 15.8)], fill=True)
        p.poly([(12, 12), (3.8, 12), (8.2, 7.8)], fill=True)
    else:
        p.circle(12, 12, 6.5, 2.2)


# Ordered keyword rules. Specific actions come before generic families.
GLYPH_RULES = [
    (r"custom[- ]shortcut|record keys", "record"),
    # Page switches
    (r"\bproject manager\b", "grid"),
    (r"\bmedia page\b", "film"),
    (r"\bcut page\b", "scissors"),
    (r"\bedit page\b", "timeline"),
    (r"\bfusion page\b", "nodes"),
    (r"\bcolor page\b", "wheel"),
    (r"\bfairlight page\b", "wave"),
    (r"\bdeliver page\b", "export"),
    # Settings, keys, bins, viewer navigation
    (r"customize keys", "keyboard"),
    (r"project settings|preferences", "settings"),
    (r"new bin", "folder-plus"),
    (r"close bin tab|close polyline", "close"),
    (r"find in pool|find source clip|find node|\bfind\b", "search"),
    (r"open in source|source tape|create subclip|subclip", "film"),
    (r"bin list|pool focus|\bpool\b|\bbin\b", "folder"),
    (r"rename", "pencil"),
    (r"clear poster frame", "photo-x"),
    (r"set poster frame|poster frame", "photo"),
    (r"remove clips|delete clips|delete clip|remove clip|delete node", "trash"),
    # Markers
    (r"marker list", "list"),
    (r"delete marker", "marker-del"),
    (r"add marker|marker \+ dialog|marker dialog|place marker", "marker-add"),
    (r"edit marker", "pencil"),
    (r"previous marker|next marker|prev clip / marker|next clip / marker|previous clip / marker|next clip / marker", "marker-nav"),
    # Clear / erase
    (r"clear viewer|clear in|clear out|clear video|clear audio|\bclear\b", "erase"),
    # Ripple, keyframes, edits, trims, cuts
    (r"ripple delete|ripple cut|ripple overwrite", "ripple"),
    (r"delete keyframe", "keyframe-del"),
    (r"previous keyframe|prev keyframe|keyframe left", "keyframe-prev"),
    (r"next keyframe|keyframe right", "keyframe-next"),
    (r"add keyframe|add spline key", "keyframe-add"),
    (r"keyframes editor|keyframe editor|dynamic keyframe|static keyframe|keyframe", "keyframe"),
    (r"splitter / combiner", "node-split"),
    (r"split wipe|invert wipe|split screen|still wipe", "split"),
    (r"split clip|add edit", "cut-point"),
    (r"razor|blade mode", "blade"),
    (r"cut nodes|cut clips|cut clip|\bcut\b", "scissors"),
    (r"add dissolve|add transition|video transition|audio transition|cross fade|\btransition\b", "transition"),
    (r"trim start", "trim-start"),
    (r"trim end", "trim-end"),
    (r"trim mode|dynamic trim|trim to selection|quick trim|\btrim\b", "trim"),
    (r"extend edit|\bextend\b", "extend"),
    (r"\bslip\b|\bslide\b", "slip"),
    (r"smart insert|paste insert|insert & modify|\binsert\b", "insert"),
    (r"\boverwrite\b|\breplace\b|place on top", "overwrite"),
    (r"append node|append to end|click append|draw append|\bappend\b", "append"),
    (r"paste grade|paste value|paste nodes|paste attributes|paste clips|paste clip|linked paste|\bpaste\b", "paste"),
    (r"copy nodes|copy grade|copy clips|copy clip|clone overlay|\bcopy\b", "copy"),
    (r"disable clip|bypass node|bypass grades", "clip-off"),
    # Fit, zoom, viewer and timeline tools
    (r"exit full screen", "collapse"),
    (r"full screen|fullscreen", "expand"),
    (r"viewer 200%|\b200%", "zoom-in"),
    (r"spline zoom in|zoom in", "zoom-in"),
    (r"spline zoom out|zoom out", "zoom-out"),
    (r"zoom rectangle|fit to fill|fit image|fit spline|fit timeline|smart zoom|zoom to fit|viewer fit|viewer 100%|node zoom 100%|\b100%|\bfit\b", "fit"),
    (r"viewer controls", "sliders"),
    (r"viewer guides", "grid"),
    (r"viewer overlay", "layers"),
    (r"swap viewers|swap inputs|swap timelines|source / timeline|\bswap\b", "swap"),
    (r"source timeline", "monitor"),
    (r"cinema viewer|enhanced viewer|cinema mode|\bviewer\b", "monitor"),
    (r"video scopes|\bscopes\b", "scopes"),
    (r"\boverlay\b", "layers"),
    (r"a buffer|b buffer", "layers"),
    (r"new timeline", "new"),
    (r"timeline focus", "timeline"),
    (r"timeline backup", "save"),
    (r"nearest edit|clip at playhead|clips at playhead|timeline after edit|match frame|\bplayhead\b", "playhead"),
    (r"lift|leave gap", "gap"),
    # Playback, clock, frame stepping and navigation
    (r"loop playback|play again|cycle edit", "loop"),
    (r"play around|play in to out|play to out", "range-play"),
    (r"play reverse|reverse segment", "reverse"),
    (r"play slow", "gauge"),
    (r"retime controls", "gauge"),
    (r"play / stop|play forward|\bplay\b", "play"),
    (r"fast forward", "fast-fwd"),
    (r"fast reverse", "fast-back"),
    (r"resolve live(?! freeze| snapshot)", "live"),
    (r"stop & return|stop analysis|stop track|\bstop\b", "stop"),
    (r"go to timecode|clip duration|\b1 sec\b|\btimecode\b", "clock"),
    (r"track \+1 frame", "step-fwd"),
    (r"track -1 frame", "step-back"),
    (r"track forward|track reverse", "target"),
    (r"freeze frame|live freeze|\bfreeze\b", "freeze"),
    (r"frame back|subframe back", "step-back"),
    (r"frame forward|subframe fwd|subframe forward", "step-fwd"),
    (r"nudge[^\n]*(right|forward|fwd|\+5)", "arrow-right"),
    (r"\bnudge\b", "arrow-left"),
    (r"first clip frame|timeline start|global start", "skip-back"),
    (r"last clip frame|timeline end|global end", "skip-fwd"),
    (r"prev angle|next angle|previous angle|next angle|\bangle\b", "camera"),
    (r"previous polyline|previous node|previous still|previous clip|previous edit|prev clip", "step-back"),
    (r"next polyline|next node|next still|next clip|next edit", "step-fwd"),
    (r"reference \+1", "arrow-right"),
    (r"reference -1", "arrow-left"),
    (r"clip up 1 track|track select up", "arrow-up"),
    (r"clip down 1 track|track select down", "arrow-down"),
    (r"previous gap|next gap", "gap"),
    # In / out points and video/audio points
    (r"mark clip|range mode", "mark-clip"),
    (r"mark selection", "mark-selection"),
    (r"mark in|go to in|render range in|render in", "mark-in"),
    (r"mark out|go to out|render range out|render out", "mark-out"),
    (r"video in|video out", "camera"),
    (r"audio in|audio out", "speaker"),
    # Save, version, reset, undo
    (r"save memory", "memory-save"),
    (r"load memory", "memory-load"),
    (r"preview memory|original memory|node bookmark|\bmemory\b", "memory"),
    (r"save project as|save project|\bsave\b", "save"),
    (r"new version|grade from prior", "version"),
    (r"default version|update node|reset node|reset all grades|reset grades|\breset\b", "reset"),
    (r"\bundo\b", "undo"),
    (r"\bredo\b", "redo"),
    (r"render cache", "render"),
    (r"\bimport\b", "import"),
    (r"quick export|\bexport\b", "export"),
    # Colour tools, nodes and windows
    (r"shape box|window outline", "window-box"),
    (r"circle window node|circle window", "window-circle"),
    (r"linear window node|linear window", "window-linear"),
    (r"polygon window node|polygon window", "window-polygon"),
    (r"curve window node|curve window", "window-curve"),
    (r"smooth point|ease in / out|ease in", "window-curve"),
    (r"linear point", "window-linear"),
    (r"serial node|serial node before", "node-serial"),
    (r"parallel node", "node-parallel"),
    (r"layer node", "layers"),
    (r"outside node", "node-outside"),
    (r"node types", "grid"),
    (r"node navigator", "node"),
    (r"toggle node|toggle all nodes", "toggle"),
    (r"toggle groups|toggle all group|track group|group nodes|open group|\bgroup\b", "group"),
    (r"extract node", "export"),
    (r"highlight b/w", "contrast"),
    (r"\bhighlight\b", "sparkles"),
    (r"grab still|live snapshot", "camera"),
    (r"wheels / log|printer lights|inspector focus", "sliders"),
    (r"auto color|add tool", "wand"),
    (r"merge tools", "node-split"),
    (r"c mode sort|\bsort\b", "sort"),
    (r"\blive\b", "live"),
    # Selection, linking, grouping, snapping
    (r"auto select|all video auto|all audio auto", "track-check"),
    (r"deselect", "cursor-x"),
    (r"select all|selection mode|select / pan|select automation|pointer mode|point editor|\bselect\b", "cursor"),
    (r"link clips|linked selection|\blink\b", "link"),
    (r"\bsnapping\b", "magnet"),
    # Audio, lock and tracks
    (r"audio \+", "volume-up"),
    (r"audio -", "volume-down"),
    (r"audio scrubbing|clips / automation|\bautomation\b", "wave"),
    (r"lock audio|lock video|lock all|lock node|\block\b", "lock"),
    (r"audio dest|video dest", "track-target"),
    (r"enable video|enable all video|video track", "tracks"),
    (r"video / audio", "swap"),
    (r"\baudio\b", "speaker"),
    (r"\bvideo\b", "film"),
    # Flags, focus, effects
    (r"add flag|\bflag\b", "flag"),
    (r"effects focus", "sparkles"),
    (r"index focus", "list"),
    (r"focus mode|\bfocus\b", "target"),
    # Step in / out and remaining node fallback
    (r"step in", "step-fwd"),
    (r"step out", "step-back"),
    (r"\btimeline\b", "timeline"),
    (r"\bnode\b", "node"),
]
_COMPILED_RULES = [(re.compile(pattern), glyph) for pattern, glyph in GLYPH_RULES]
ABSTRACT_GLYPHS = ["spark", "bolt", "hex", "prism", "chevrons", "rings", "orbit", "diamond", "pinwheel"]


def glyph_for(entry: dict, seed: int) -> str:
    text = f"{entry['short']} {entry['name']}".lower()
    for rx, glyph in _COMPILED_RULES:
        if rx.search(text):
            return glyph
    return ABSTRACT_GLYPHS[(seed >> 23) % len(ABSTRACT_GLYPHS)]


PAGE_PATTERNS = {
    "global": ["orbit", "arcs", "beams", "dots"],
    "media": ["film", "beams", "dots", "grid"],
    "cut": ["slash", "beams", "tri", "dots"],
    "edit": ["timeline", "grid", "beams", "dots", "slash"],
    "fusion": ["nodes", "orbit", "arcs", "dots", "grid"],
    "color": ["arcs", "halftone", "orbit", "dots", "grid"],
    "fairlight": ["waves", "bars", "dots", "beams"],
    "deliver": ["chevrons", "grid", "beams", "dots", "orbit"],
    "custom": ["arcs", "orbit", "dots"],
}


def pattern_for(page: str, seed: int, variant: int = 0) -> str:
    choices = PAGE_PATTERNS.get(page, PAGE_PATTERNS["edit"])
    return choices[((seed >> 17) + variant) % len(choices)]


def pattern_layer(pattern: str, seed: int, accent, secondary, ss: int) -> Image.Image:
    """Draw a low-contrast page pattern on a transparent overlay."""
    w = 144 * ss
    layer = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    rng = random.Random(seed ^ 0xA11A)
    px = lambda v: int(round(v * ss))
    col = lambda rgb, alpha: (rgb[0], rgb[1], rgb[2], alpha)

    if pattern == "beams":
        for i in range(3):
            x = 76 + i * 34 + rng.uniform(-10, 10)
            width = 12 + rng.uniform(0, 8)
            c = secondary if i == 0 else accent
            d.polygon([(px(x), 0), (px(x + width), 0), (px(x + width - 118), w), (px(x - 118), w)],
                      fill=col(c, 36 if i == 0 else 44))
    elif pattern == "arcs":
        anchors = [(0, 144), (144, 0), (144, 144), (0, 0)]
        ax, ay = anchors[rng.randrange(4)]
        for i, r in enumerate((38, 60, 82, 104, 126)):
            c = accent if i % 2 == 0 else secondary
            d.ellipse([px(ax - r), px(ay - r), px(ax + r), px(ay + r)],
                      outline=col(c, 42 - i * 4), width=px(9 + (i % 2) * 5))
    elif pattern == "orbit":
        cx, cy = 72 + rng.uniform(-10, 10), 72 + rng.uniform(-10, 10)
        for i in range(4):
            rx, ry = 44 + i * 22, 20 + i * 13
            c = accent if i % 2 == 0 else secondary
            d.ellipse([px(cx - rx), px(cy - ry), px(cx + rx), px(cy + ry)],
                      outline=col(c, 50 - i * 6), width=px(1.8))
        for i in range(2):
            a = rng.uniform(0, 2 * math.pi)
            rx, ry = 44 + rng.randrange(3) * 22, 20 + rng.randrange(3) * 13
            sx, sy = cx + rx * math.cos(a), cy + ry * math.sin(a)
            d.ellipse([px(sx - 3), px(sy - 3), px(sx + 3), px(sy + 3)], fill=col(accent, 150))
    elif pattern == "dots":
        step = 15
        ox, oy = rng.uniform(0, step), rng.uniform(0, step)
        ax, ay = rng.choice([0, 144]), rng.choice([0, 144])
        for gy in range(-1, 11):
            for gx in range(-1, 11):
                x, y = ox + gx * step, oy + gy * step
                if not (-4 <= x <= 148 and -4 <= y <= 148):
                    continue
                dist = math.hypot(x - ax, y - ay)
                rad = 1.0 + 1.8 * max(0.0, 1 - dist / 170) + rng.uniform(0, 0.4)
                c = accent if (gx + gy) % 3 else secondary
                alpha = int(36 + 36 * max(0.0, 1 - dist / 180))
                d.ellipse([px(x - rad), px(y - rad), px(x + rad), px(y + rad)], fill=col(c, alpha))
    elif pattern == "slash":
        offset = rng.uniform(0, 20)
        for i, x in enumerate(range(int(-164 + offset), 170, 20)):
            strong = i % 3 == 0
            c = accent if strong else secondary
            d.line([(px(x), 0), (px(x - 144), w)], fill=col(c, 54 if strong else 30),
                   width=max(2, px(2.0 if strong else 4.2)))
    elif pattern == "tri":
        corner = rng.randrange(4)
        flip_x, flip_y = corner in (1, 3), corner in (2, 3)
        tp = lambda x, y: (px(144 - x if flip_x else x), px(144 - y if flip_y else y))
        d.polygon([tp(144, 0), tp(78, 0), tp(144, 66)], fill=col(accent, 46))
        d.polygon([tp(144, 66), tp(104, 66), tp(144, 106)], fill=col(secondary, 36))
        d.line([tp(144, 0), tp(60, 84)], fill=col(accent, 52), width=px(1.8))
    elif pattern == "timeline":
        highlight = rng.randrange(5)
        for i in range(5):
            y = 18 + i * 25 + rng.uniform(-2, 2)
            x0, x1 = rng.uniform(38, 84), 140 - rng.uniform(0, 16)
            c = accent if i % 2 == 0 else secondary
            box = [px(x0), px(y), px(x1), px(y + 9)]
            if i == highlight:
                d.rounded_rectangle(box, radius=px(4), fill=col(accent, 58))
            else:
                d.rounded_rectangle(box, radius=px(4), fill=col(c, 16), outline=col(c, 52), width=px(1.8))
        hx = rng.uniform(96, 126)
        d.line([(px(hx), px(12)), (px(hx), px(132))], fill=col(secondary, 46), width=px(1.6))
    elif pattern == "nodes":
        pts = [(rng.uniform(82, 104), rng.uniform(22, 38)), (rng.uniform(112, 132), rng.uniform(46, 64)),
               (rng.uniform(92, 116), rng.uniform(78, 98)), (rng.uniform(48, 78), rng.uniform(104, 126))]
        for i in range(len(pts) - 1):
            d.line([px(pts[i][0]), px(pts[i][1]), px(pts[i + 1][0]), px(pts[i + 1][1])],
                   fill=col(secondary, 54), width=px(1.8))
        for i, (x, y) in enumerate(pts):
            r = 4.6 + (i % 2) * 2.0
            c = accent if i % 2 == 0 else secondary
            d.ellipse([px(x - r), px(y - r), px(x + r), px(y + r)], outline=col(c, 80), width=px(1.9),
                      fill=col(c, 26) if i % 2 == 0 else None)
    elif pattern == "waves":
        for i in range(3):
            ymid = 58 + i * 22 + rng.uniform(-4, 4)
            amp, period, phase = rng.uniform(4.5, 7.5), rng.uniform(38, 56), rng.uniform(0, 6.28)
            pts, x = [], -4.0
            while x <= 148:
                pts.append((px(x), px(ymid + amp * math.sin(2 * math.pi * x / period + phase))))
                x += 2.0
            c = accent if i == 1 else secondary
            d.line(pts, fill=col(c, 54 if i == 1 else 38), width=px(2.2 if i == 1 else 1.7), joint="curve")
    elif pattern == "bars":
        for i in range(11):
            x = 6 + i * 12.4 + rng.uniform(-1.5, 1.5)
            height, width = rng.uniform(26, 92), rng.uniform(5.5, 8.0)
            c = accent if i % 3 == 1 else secondary
            d.rounded_rectangle([px(x), px(136 - height), px(x + width), px(136)], radius=px(3),
                                fill=col(c, 46 if i % 3 == 1 else 32))
    elif pattern == "film":
        y0 = 40 + rng.uniform(0, 4)
        for i in range(6):
            c = secondary if i % 2 else accent
            y = y0 + i * 15.5
            d.rounded_rectangle([px(5), px(y), px(14), px(y + 8)], radius=px(1.6), fill=col(c, 52))
            d.rounded_rectangle([px(130), px(y), px(139), px(y + 8)], radius=px(1.6), fill=col(c, 52))
        d.line([(px(17), px(38)), (px(17), px(132))], fill=col(secondary, 38), width=px(1.2))
        d.line([(px(127), px(38)), (px(127), px(132))], fill=col(secondary, 38), width=px(1.2))
    elif pattern == "grid":
        step = 25 + rng.choice([0, 4, 8])
        ox, oy = rng.uniform(0, step), rng.uniform(0, step)
        for x in range(int(-step), 160, step):
            d.line([(px(x + ox), 0), (px(x + ox), w)], fill=col(secondary, 34), width=max(2, px(1.0)))
        for y in range(int(-step), 160, step):
            d.line([(0, px(y + oy)), (w, px(y + oy))], fill=col(secondary, 34), width=max(2, px(1.0)))
        d.line([(0, px(rng.uniform(70, 120))), (w, px(rng.uniform(20, 70)))], fill=col(accent, 46), width=px(1.6))
    elif pattern == "halftone":
        ax, ay = rng.choice([(0, 0), (144, 0), (0, 144), (144, 144), (72, 0), (72, 144)])
        for i, r in enumerate((26, 46, 66, 86)):
            c = accent if i % 2 == 0 else secondary
            d.ellipse([px(ax - r), px(ay - r), px(ax + r), px(ay + r)], fill=col(c, 22 - i * 3))
    elif pattern == "chevrons":
        sx, sy = 76 + rng.uniform(-4, 8), 32 + rng.uniform(-4, 4)
        for i in range(4):
            x, y = sx + i * 15, sy + i * 13
            c = accent if i % 2 == 0 else secondary
            d.line([(px(x), px(y)), (px(x + 18), px(y + 18)), (px(x), px(y + 36))],
                   fill=col(c, 60 - i * 7), width=px(4.2), joint="curve")
    return layer


def add_glow(img: Image.Image, accent, seed: int, variant: int = 0):
    w = img.size[0]
    rng = random.Random(seed ^ 0x6100)
    anchors = [(0.92, 0.06), (0.08, 0.08), (0.94, 0.86), (0.08, 0.86), (0.5, -0.06), (1.0, 0.45)]
    idx = rng.randrange(len(anchors))
    ax, ay = anchors[(idx + variant) % len(anchors)]
    ax = (ax + rng.uniform(-0.07, 0.07)) * w
    ay = (ay + rng.uniform(-0.07, 0.07)) * w
    spread = rng.uniform(0.42, 0.55) + (0.0 if not variant else ((variant % 5) - 2) * 0.02)
    r = w * spread
    alpha = rng.randint(66, 94)
    if variant:
        alpha = max(56, min(104, alpha + (variant * 7) % 17 - 8))
    glow = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([ax - r, ay - r, ax + r, ay + r], fill=rgba(accent, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(w * 0.11))
    return Image.alpha_composite(img.convert("RGBA"), glow)


HERO_ANCHORS = [(102, 92), (42, 92), (102, 42), (72, 62), (40, 42), (100, 68)]


def add_watermark(img: Image.Image, glyph: str, seed: int, color, variant: int = 0):
    """Composite a large, faint, slightly rotated version of the key glyph."""
    ss = 2
    w = img.size[0]
    size_px = (76 + (((seed >> 37) + variant) % 3) * 6) * ss
    pad = int(size_px * 0.2)
    side = int(size_px + pad * 2)
    layer = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    draw_glyph(ImageDraw.Draw(layer), glyph, side / 2, side / 2, size_px, color)
    angle = (-14, -7, 0, 7, 14)[((seed >> 33) + variant) % 5]
    if angle:
        layer = layer.rotate(angle, resample=Image.Resampling.BICUBIC)
    ax, ay = HERO_ANCHORS[((seed >> 29) + variant) % len(HERO_ANCHORS)]
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    overlay.paste(layer, (int(ax * ss) - side // 2, int(ay * ss) - side // 2), layer)
    return Image.alpha_composite(img.convert("RGBA"), overlay)


def render_key(entry: dict) -> Image.Image:
    """Draw one 144x144 key face at 2x and downsample it."""
    S, SS = 144, 2
    W = S * SS
    P = lambda v: int(round(v * SS))
    is_custom = entry.get("page") == "custom" or entry.get("slug") == "custom-shortcut"
    base_accent = hx(entry["accent"])

    # Numbered families (Lock Video 1-8, Auto Select A1-A8, ...) share one
    # family seed and step each visual trait by the key number, so siblings
    # never land on the same pattern, glow slot or colour shift.
    slug = entry["slug"]
    numbered = re.match(r"^(.*)-(\d+)$", slug)
    if numbered:
        seed = tile_seed(numbered.group(1))
        variant = int(numbered.group(2)) - 1
    else:
        seed = tile_seed(slug)
        variant = 0
    pattern_seed = seed ^ (variant * 0x9E3779B97F4A7C15) if variant else seed

    # Each key gets its own shade in the page's colour family.
    if is_custom:
        accent = base_accent
    else:
        hue = ((seed >> 2) + variant * 4) % 31 - 15
        sat = ((seed >> 7) + variant * 3) % 17 - 8
        val = ((seed >> 11) + variant * 2) % 13 - 6
        accent = hsv_shift(base_accent, hue, sat / 100.0, val / 100.0)
    secondary = hsv_shift(accent, 150 + ((seed >> 15) + variant * 9) % 61 - 30, -0.10, 0.02)
    glyph = glyph_for(entry, seed)
    pattern = pattern_for(entry["page"], seed, variant)

    # Tinted gradient, unique pattern, moving glow, large faint glyph watermark.
    img = gradient_bg(W, W, mix((25, 32, 48), accent, 0.13), mix((8, 11, 19), accent, 0.04)).convert("RGBA")
    img = Image.alpha_composite(img, pattern_layer(pattern, pattern_seed, accent, secondary, SS))
    img = add_glow(img, accent, seed, variant)
    img = add_watermark(img, glyph, seed, rgba(mix(accent, (255, 255, 255), 0.25), 54), variant).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")

    # Coloured edge highlight.
    draw.rounded_rectangle([P(1), P(1), P(143), P(143)], radius=P(12),
                           outline=rgba(mix(accent, (255, 255, 255), 0.35), 54), width=P(1.1))

    # Page badge, top left.
    badge_font = font(8.4 * SS)
    badge_text = entry["badge"].upper()
    tw = draw.textlength(badge_text, font=badge_font)
    pill_w = 23 + tw + 7
    draw.rounded_rectangle([P(9), P(8), P(9 + pill_w), P(25)], radius=P(8.5),
                           fill=rgba(accent, 52), outline=rgba(accent, 175), width=P(1))
    draw.ellipse([P(14), P(13.2), P(19.8), P(19)], fill=rgba(mix(accent, (255, 255, 255), 0.15), 255))
    draw.text((P(23), P(16.4)), badge_text, font=badge_font,
              fill=rgba(mix(accent, (255, 255, 255), 0.55), 255), anchor="lm")

    # Per-key icon chip, top right.
    cx0, cy0, cs = 108.5, 8.0, 26.0
    draw.rounded_rectangle([P(cx0), P(cy0), P(cx0 + cs), P(cy0 + cs)], radius=P(8.5),
                           fill=rgba(mix((9, 13, 22), accent, 0.20), 242),
                           outline=rgba(accent, 190), width=P(1.1))
    draw_glyph(draw, glyph, P(cx0 + cs / 2), P(cy0 + cs / 2), P(17.0),
               rgba(mix(accent, (255, 255, 255), 0.55), 255))

    # Action label, fitted to at most four lines.
    label = entry["short"]
    chosen = None
    for max_lines, sizes in ((3, [21.5, 20.5, 19.5, 18.5, 17.5, 16.5, 15.5, 14.5, 13.5, 12.5]),
                             (4, [12.2, 11.4, 10.6, 10.0])):
        for size in sizes:
            fnt = font(size * SS)
            lines = wrap_words(label, fnt, 126 * SS)
            lh = size * 1.07
            widest = max(draw.textlength(line, font=fnt) for line in lines) / SS
            if len(lines) <= max_lines and widest <= 127.5 and len(lines) * lh <= 58:
                chosen = (size, fnt, lines, lh)
                break
        if chosen:
            break
    if chosen is None:
        size = 10.0
        fnt = font(size * SS)
        lines = wrap_words(label, fnt, 126 * SS)
        chosen = (size, fnt, lines, size * 1.06)
    size, fnt, lines, lh = chosen
    cy = 61.5
    for i, line in enumerate(lines):
        y = cy + (i - (len(lines) - 1) / 2) * lh
        draw.text((P(72), P(y + 1.15)), line, font=fnt, fill=(0, 0, 0, 115), anchor="mm")
        draw.text((P(72), P(y)), line, font=fnt, fill=(247, 250, 252, 255), anchor="mm")

    # Keycaps along the bottom.
    labels = entry["capLabels"]
    mods = entry["capMods"]

    def cap_width(text, cf, pad):
        return draw.textlength(text, font=font(cf * SS)) / SS + pad * 2

    def draw_cap(x, y, text, cf, cap_h, fill, text_fill, pad):
        w = cap_width(text, cf, pad)
        draw.rounded_rectangle([P(x + 0.4), P(y + 1.4), P(x + w + 0.4), P(y + cap_h + 1.4)],
                               radius=P(min(6, cap_h * 0.28)), fill=(0, 0, 0, 90))
        draw.rounded_rectangle([P(x), P(y), P(x + w), P(y + cap_h)], radius=P(min(6, cap_h * 0.28)), fill=fill)
        draw.text((P(x + w / 2), P(y + cap_h / 2 - 0.3)), text, font=font(cf * SS), fill=text_fill, anchor="mm")
        return w

    dark_text = (9, 14, 23, 255)
    cap_light = mix((240, 244, 250), accent, 0.05)
    if len(labels) == 1:
        cf, cap_h, pad, gap = 16.5, 29.0, 10.0, 0
        x = 72 - cap_width(labels[0], cf, pad) / 2
        draw_cap(x, 105.5, labels[0], cf, cap_h, rgba(cap_light, 255), dark_text, pad)
    else:
        def layout_rows(cf, cap_h, pad, gap, row_gap, rows):
            widths = [cap_width(t, cf, pad) for t in labels]
            if rows == 1:
                return [labels], [widths]
            best = None
            for cut in range(1, len(labels)):
                w1, w2 = sum(widths[:cut]) + gap * (cut - 1), sum(widths[cut:]) + gap * (len(labels) - cut - 1)
                score = max(w1, w2)
                if best is None or score < best[0]:
                    best = (score, cut, w1, w2)
            _, cut, _, _ = best
            return [labels[:cut], labels[cut:]], [widths[:cut], widths[cut:]]

        options = [
            (13.2, 24.0, 6.5, 4.5, 5.5, 1),
            (11.8, 22.0, 5.5, 4.0, 5.0, 1),
            (11.8, 20.5, 5.5, 4.2, 5.0, 2),
            (10.6, 19.0, 5.0, 3.8, 4.5, 2),
        ]
        cf, cap_h, pad, gap, row_gap, rows = options[-1]
        l_rows, w_rows = layout_rows(cf, cap_h, pad, gap, row_gap, rows)
        for opt in options:
            cf, cap_h, pad, gap, rg, rows = opt
            l_rows, w_rows = layout_rows(cf, cap_h, pad, gap, rg, rows)
            if all(sum(w) + gap * (len(w) - 1) <= 125.5 for w in w_rows):
                row_gap = rg
                break
        total_h = len(l_rows) * cap_h + (len(l_rows) - 1) * row_gap
        y0 = 135.5 - total_h
        for r, (row_labels, row_widths) in enumerate(zip(l_rows, w_rows)):
            row_w = sum(row_widths) + gap * (len(row_labels) - 1)
            x = 72 - row_w / 2
            y = y0 + r * (cap_h + row_gap)
            start = 0
            for rr in range(r):
                start += len(l_rows[rr])
            for j, text in enumerate(row_labels):
                is_mod = mods[start + j]
                fill = rgba(accent, 255) if is_mod else rgba(cap_light, 255)
                draw_cap(x, y, text, cf, cap_h, fill, dark_text, pad)
                x += row_widths[j] + gap

    return img.resize((S, S), Image.LANCZOS)
