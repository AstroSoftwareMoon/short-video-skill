#!/usr/bin/env python3
"""Tiny 2D cartoon engine for explainer shorts ("a little character explains why it rains").

Pure Pillow, no external assets: every actor is drawn as anti-aliased vector
shapes (supersampled sprites), then composited frame by frame and piped to ffmpeg.

Actors (`kind`):
  buddy     a little person: blinks, breathes, lip-syncs to the voice-over words,
            poses: idle | explain | point | wave | cheer; hair: short | long | bun | curly | none
  drop      a cute water-drop character (same face/lip-sync as buddy)
  sun       sun with rotating rays and an optional happy face
  cloud     puffy cloud (variant white | storm), optional face, can grow
  rain      falling raindrops inside an area
  vapor     rising evaporation particles
  sea       animated waves band
  arrow     curved arrow from -> to (pulses)
  hill      rounded island/hill (draw it after the sea to stand on it)
  tree      cartoon tree
  label     pill-shaped text tag (great for "EVAPORATION", "STEP 1"...)
  emoji     any emoji as a sprite (needs a color emoji font)
Static set: sky gradient, hills, mountains, trees (spec "set").

Common actor keys: x, y, scale, start, end, enter (pop|fade|slide-left|slide-right|slide-up|fall|none),
bob (px), path [[t, x, y], ...] for keyframed movement, grow [from, to] (scale over the scene).

Usage from make_video.py: background {"type": "cartoon", "set": {...}, "actors": [...]}.
Standalone preview:  python3 cartoon.py scene.json --duration 4 --out clip.mp4
"""
from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from common import FONTS_DIR, FPS, H, W

SS = 3  # supersampling factor for sprites


# ----------------------------------------------------------------------------- helpers

def rgba(color: str, alpha: int | None = None) -> tuple[int, int, int, int]:
    c = color.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    a = int(c[6:8], 16) if len(c) == 8 else 255
    return (r, g, b, a if alpha is None else alpha)


def mix(c1: str, c2: str, t: float) -> str:
    a, b = rgba(c1), rgba(c2)
    return "#" + "".join(f"{int(a[i] + (b[i] - a[i]) * t):02X}" for i in range(3))


class Pen:
    """ImageDraw wrapper that works in sprite units and draws at SS x resolution."""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def _b(self, box):
        return [v * SS for v in box]

    def _translucent(self, fill) -> bool:
        return not isinstance(fill, str) and len(fill) == 4 and fill[3] < 255

    def _over(self, fn):
        """Draw on a temp layer and alpha-blend it (ImageDraw would overwrite alpha)."""
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        fn(ImageDraw.Draw(layer))
        self.img.alpha_composite(layer)

    def ellipse(self, box, fill, outline=None, width=0):
        col = rgba(fill) if isinstance(fill, str) else fill
        if self._translucent(col):
            self._over(lambda d: d.ellipse(self._b(box), fill=col))
            return
        self.d.ellipse(self._b(box), fill=col, outline=rgba(outline) if outline else None, width=int(width * SS))

    def circle(self, cx, cy, r, fill, **kw):
        self.ellipse((cx - r, cy - r, cx + r, cy + r), fill, **kw)

    def rrect(self, box, r, fill):
        self.d.rounded_rectangle(self._b(box), radius=r * SS, fill=rgba(fill) if isinstance(fill, str) else fill)

    def poly(self, pts, fill):
        col = rgba(fill) if isinstance(fill, str) else fill
        scaled = [(x * SS, y * SS) for x, y in pts]
        if self._translucent(col):
            self._over(lambda d: d.polygon(scaled, fill=col))
            return
        self.d.polygon(scaled, fill=col)

    def line(self, pts, fill, width, round_caps=True):
        col = rgba(fill) if isinstance(fill, str) else fill
        if self._translucent(col):
            opaque = col[:3] + (255,)
            sub = Pen(self.w, self.h)
            sub.line(pts, opaque, width, round_caps)
            layer = sub.img
            layer.putalpha(layer.getchannel("A").point(lambda v: v * col[3] // 255))
            self.img.alpha_composite(layer)
            return
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=col, width=int(width * SS), joint="curve")
        if round_caps:
            for x, y in pts:
                self.circle(x, y, width / 2, col)

    def arc(self, box, start, end, fill, width):
        self.d.arc(self._b(box), start, end, fill=rgba(fill), width=int(width * SS))

    def pieslice(self, box, start, end, fill):
        self.d.pieslice(self._b(box), start, end, fill=rgba(fill))

    def chord(self, box, start, end, fill):
        self.d.chord(self._b(box), start, end, fill=rgba(fill))

    def text(self, xy, text, font, fill, anchor="mm"):
        self.d.text((xy[0] * SS, xy[1] * SS), text, font=font, fill=rgba(fill), anchor=anchor)

    def shaded(self, shape: str, args: tuple, color: str, off=(-0.09, -0.09), shade: float = 0.22,
               light: float = 0.0):
        """Flat shape with a soft-edged inner shadow (bottom-right) and optional highlight.
        shape: 'ellipse' | 'rrect' | 'poly'. Gives the 'animated explainer' volume look."""
        def draw(pen, fill, dx, dy, grow=0.0):
            if shape == "ellipse":
                x0, y0, x1, y1 = args[0]
                gx, gy = (x1 - x0) * grow, (y1 - y0) * grow
                pen.ellipse((x0 + dx - gx, y0 + dy - gy, x1 + dx + gx, y1 + dy + gy), fill)
            elif shape == "rrect":
                (x0, y0, x1, y1), r = args
                pen.rrect((x0 + dx, y0 + dy, x1 + dx, y1 + dy), r, fill)
            else:
                pen.poly([(x + dx, y + dy) for x, y in args[0]], fill)
        if shape == "ellipse":
            x0, y0, x1, y1 = args[0]
        elif shape == "rrect":
            x0, y0, x1, y1 = args[0]
        else:
            xs, ys = [q[0] for q in args[0]], [q[1] for q in args[0]]
            x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        w, h = x1 - x0, y1 - y0
        base = Pen(self.w, self.h); draw(base, mix(color, "#0B1020", shade), 0, 0)
        top = Pen(self.w, self.h); draw(top, color, off[0] * w, off[1] * h)
        mask = base.img.getchannel("A")
        top_img = top.img.filter(ImageFilter.GaussianBlur(radius=max(1, min(w, h) * 0.05 * SS)))
        top_img.putalpha(ImageChops.multiply(top_img.getchannel("A"), mask))
        self.img.alpha_composite(base.img)
        self.img.alpha_composite(top_img)
        if light:
            hl = Pen(self.w, self.h)
            hl.ellipse((x0 + w * 0.16, y0 + h * 0.1, x0 + w * 0.42, y0 + h * 0.3), (255, 255, 255, int(255 * light)))
            hi = hl.img.filter(ImageFilter.GaussianBlur(radius=max(1, min(w, h) * 0.04 * SS)))
            hi.putalpha(ImageChops.multiply(hi.getchannel("A"), mask))
            self.img.alpha_composite(hi)

    def done(self, shadow: bool = False) -> Image.Image:
        out = self.img.resize((self.w, self.h), Image.LANCZOS)
        if shadow:
            return drop_shadow(out)
        return out


def drop_shadow(img: Image.Image, offset=(0, 10), blur=10, opacity=0.28) -> Image.Image:
    pad = blur * 3
    canvas = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (8, 12, 30, 0))
    sh.putalpha(img.getchannel("A").point(lambda v: int(v * opacity)))
    canvas.alpha_composite(sh, (pad + offset[0], pad + offset[1]))
    canvas = canvas.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(img, (pad, pad))
    return canvas


def ease_out_back(t: float) -> float:
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def ease_in_out(t: float) -> float:
    return t * t * (3 - 2 * t)


def clamp01(t: float) -> float:
    return max(0.0, min(1.0, t))


def teardrop(cx: float, cy: float, r: float, tip: float = 1.9) -> list[tuple[float, float]]:
    """Polygon of a drop: circle of radius r at (cx, cy) with a pointed top."""
    d = tip * r
    py = -r * r / d
    px = math.sqrt(max(0.0, r * r - py * py))
    a0 = math.atan2(py, px)          # right tangent angle
    a1 = math.atan2(py, -px)         # left tangent angle
    pts = [(cx, cy - d)]
    # sweep the lower arc from right tangent clockwise (through bottom) to left tangent
    steps = 48
    start, end = a0, a1
    if end < start:
        end += 2 * math.pi
    for k in range(steps + 1):
        a = start + (end - start) * k / steps
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


# ----------------------------------------------------------------------------- faces

def draw_face(p: Pen, cx: float, cy: float, s: float, *, mouth: str, blink: bool, look: float,
              eye_color="#1F2937", cheeks=True):
    ex = 34 * s
    if blink:
        for sx in (-1, 1):
            p.arc((cx + sx * ex - 14 * s, cy - 8 * s, cx + sx * ex + 14 * s, cy + 10 * s), 200, 340, eye_color, 5 * s)
    else:
        for sx in (-1, 1):
            p.ellipse((cx + sx * ex - 15 * s, cy - 19 * s, cx + sx * ex + 15 * s, cy + 19 * s), "#FFFFFF")
            px = cx + sx * ex + look * 5 * s
            p.circle(px, cy + 3 * s, 10 * s, eye_color)
            p.circle(px + 3 * s, cy - 2 * s, 3.5 * s, "#FFFFFF")
    if cheeks:
        for sx in (-1, 1):
            p.ellipse((cx + sx * 58 * s - 14 * s, cy + 30 * s, cx + sx * 58 * s + 14 * s, cy + 44 * s), (244, 114, 182, 110))
    my = cy + 48 * s
    if mouth == "closed":
        p.arc((cx - 22 * s, my - 18 * s, cx + 22 * s, my + 8 * s), 20, 160, "#7F1D1D", 6 * s)
    elif mouth == "mid":
        p.ellipse((cx - 17 * s, my - 7 * s, cx + 17 * s, my + 11 * s), "#7F1D1D")
    else:  # open
        p.ellipse((cx - 21 * s, my - 10 * s, cx + 21 * s, my + 22 * s), "#7F1D1D")
        p.ellipse((cx - 12 * s, my + 8 * s, cx + 12 * s, my + 20 * s), "#F472B6")


# ----------------------------------------------------------------------------- sprites

BUDDY_W, BUDDY_H = 360, 580
ARMS = {  # shoulder -> elbow -> hand, relative to centre x (cx = 180) ; right arm (viewer's right)
    "idle":    [(48, 240), (60, 300), (62, 362)],
    "explain": [(48, 240), (82, 310), (128, 290)],
    "point":   [(48, 240), (100, 205), (150, 150)],
    "wave0":   [(48, 240), (100, 190), (118, 112)],
    "wave1":   [(48, 240), (100, 190), (80, 108)],
    "cheer":   [(48, 240), (85, 175), (100, 100)],
}


@lru_cache(maxsize=256)
def buddy_sprite(skin: str, hair: str, hair_style: str, shirt: str, pants: str, shoes: str,
                 pose: str, mouth: str, blink: bool, look: float) -> Image.Image:
    p = Pen(BUDDY_W, BUDDY_H)
    cx, hy, hr = 180, 125, 96
    left_pose = {"point": "idle", "wave0": "idle", "wave1": "idle", "explain": "explain", "cheer": "cheer"}.get(pose, "idle")
    sleeve = mix(shirt, "#000000", 0.12)
    # long hair behind head
    if hair_style == "long":
        p.rrect((cx - hr - 6, hy - 20, cx + hr + 6, hy + 150), 60, hair)
    # legs + shoes
    p.shaded("rrect", ((cx - 52, 360, cx - 8, 525), 20), pants, off=(-0.25, 0))
    p.shaded("rrect", ((cx + 8, 360, cx + 52, 525), 20), pants, off=(-0.25, 0))
    p.shaded("ellipse", ((cx - 70, 505, cx - 2, 552),), shoes, light=0.25)
    p.shaded("ellipse", ((cx + 2, 505, cx + 70, 552),), shoes, light=0.25)
    # torso
    p.shaded("rrect", ((cx - 62, 212, cx + 62, 385), 48), shirt, off=(-0.12, -0.06))
    p.rrect((cx - 62, 350, cx + 62, 385), 18, mix(pants, "#000000", 0.25))
    # arms (left mirrored)
    for side, key in ((1, pose), (-1, left_pose)):
        pts = [(cx + side * x, y) for x, y in ARMS[key]]
        p.line(pts, sleeve, 34)
        p.circle(pts[-1][0], pts[-1][1], 21, skin)
        if key == "point" and side == 1:
            hx, hy2 = pts[-1]
            p.line([(hx, hy2), (hx + 22, hy2 - 22)], skin, 13)
    # neck + head
    p.rrect((cx - 20, 195, cx + 20, 230), 10, mix(skin, "#000000", 0.1))
    p.ellipse((cx - hr - 12, hy - 10, cx - hr + 14, hy + 30), skin)  # ears
    p.ellipse((cx + hr - 14, hy - 10, cx + hr + 12, hy + 30), mix(skin, "#0B1020", 0.15))
    p.shaded("ellipse", ((cx - hr, hy - hr, cx + hr, hy + hr),), skin, off=(-0.07, -0.08), shade=0.16, light=0.18)
    # hair on top
    if hair_style != "none":
        hair_pts = [(cx - hr - 6, hy - 14)]
        for k in range(0, 33):
            a = math.pi + k * math.pi / 32
            hair_pts.append((cx + (hr + 6) * math.cos(a), hy - 14 + (hr + 4) * math.sin(a)))
        hair_pts += [(cx + hr + 6, hy - 14), (cx + 50, hy - 46), (cx + 10, hy - 26), (cx - 30, hy - 44)]
        p.shaded("poly", (hair_pts,), hair, off=(-0.06, -0.1), shade=0.25, light=0.12)
        if hair_style == "bun":
            p.circle(cx, hy - hr - 18, 38, hair)
        if hair_style == "curly":
            for k in range(9):
                a = math.pi + k * math.pi / 8
                p.circle(cx + (hr + 4) * math.cos(a), hy - 18 + (hr - 10) * math.sin(a), 30, hair)
        if hair_style == "long":
            p.rrect((cx - hr - 6, hy - 30, cx - hr + 26, hy + 120), 16, hair)
            p.rrect((cx + hr - 26, hy - 30, cx + hr + 6, hy + 120), 16, hair)
    # eyebrows
    for sx in (-1, 1):
        p.arc((cx + sx * 34 - 15, hy - 36, cx + sx * 34 + 15, hy - 20), 205, 335, mix(hair, "#000000", 0.3), 4.5)
    draw_face(p, cx, hy + 8, 1.0, mouth=mouth, blink=blink, look=look)
    return p.done(shadow=True)


@lru_cache(maxsize=64)
def drop_char_sprite(color: str, mouth: str, blink: bool, look: float) -> Image.Image:
    p = Pen(300, 400)
    p.shaded("poly", (teardrop(150, 245, 132, 2.0),), color, off=(-0.1, -0.06), shade=0.3)
    p.ellipse((72, 160, 112, 228), (255, 255, 255, 130))
    draw_face(p, 150, 240, 1.0, mouth=mouth, blink=blink, look=look, eye_color="#0F172A")
    return p.done(shadow=True)


@lru_cache(maxsize=16)
def cloud_sprite(variant: str, face: bool, mouth: str = "closed", blink: bool = False) -> Image.Image:
    main, shade = {"storm": ("#94A3B8", "#64748B"), "dark": ("#64748B", "#475569")}.get(variant, ("#FFFFFF", "#CBD5E1"))
    p = Pen(560, 330)
    blobs = [(140, 200, 95), (250, 145, 120), (380, 170, 110), (460, 220, 75), (85, 240, 62)]
    for dy, col in ((18, shade), (0, main)):
        for x, y, r in blobs:
            p.circle(x, y + dy, r, col)
        p.rrect((80, 200 + dy, 480, 292 + dy), 46, col)
    hl = Pen(560, 330)
    for x, y, r in blobs[:3]:  # soft top highlights
        hl.circle(x - r * 0.2, y - r * 0.35, r * 0.42, (255, 255, 255, 60))
    p.img.alpha_composite(hl.img.filter(ImageFilter.GaussianBlur(14 * SS)))
    if face:
        draw_face(p, 270, 200, 0.75, mouth=mouth, blink=blink, look=0, cheeks=True)
    return p.done(shadow=True)


@lru_cache(maxsize=8)
def sun_parts(r: int, face: bool) -> tuple[Image.Image, Image.Image]:
    size = int(r * 3.2)
    c = size / 2
    rays = Pen(size, size)
    for k in range(12):
        a = k * math.pi / 6
        a1, a2 = a - 0.13, a + 0.13
        rays.poly([(c + (r + 12) * math.cos(a1), c + (r + 12) * math.sin(a1)),
                   (c + r * 1.55 * math.cos(a), c + r * 1.55 * math.sin(a)),
                   (c + (r + 12) * math.cos(a2), c + (r + 12) * math.sin(a2))], "#FBBF24")
    core = Pen(size, size)
    core.circle(c, c, r * 1.1, (251, 191, 36, 90))
    core.shaded("ellipse", ((c - r, c - r, c + r, c + r),), "#FCD34D", off=(-0.06, -0.06), shade=0.18, light=0.35)
    if face:
        s = r / 110
        for sx in (-1, 1):
            core.arc((c + sx * 36 * s - 18 * s, c - 22 * s, c + sx * 36 * s + 18 * s, c + 6 * s), 200, 340, "#92400E", 7 * s)
            core.ellipse((c + sx * 60 * s - 15 * s, c + 12 * s, c + sx * 60 * s + 15 * s, c + 28 * s), (244, 114, 82, 120))
        core.arc((c - 30 * s, c - 5 * s, c + 30 * s, c + 40 * s), 20, 160, "#92400E", 8 * s)
    return rays.done(), core.done()


@lru_cache(maxsize=8)
def sun_glow(r: int) -> Image.Image:
    size = int(r * 5)
    c = size / 2
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((c - r * 1.4, c - r * 1.4, c + r * 1.4, c + r * 1.4), fill=(253, 230, 120, 130))
    return glow.filter(ImageFilter.GaussianBlur(r * 0.45))


@lru_cache(maxsize=16)
def small_drop(size: int, color: str) -> Image.Image:
    p = Pen(size, int(size * 1.5))
    p.poly(teardrop(size / 2, size * 0.95, size * 0.42, 2.0), color)
    p.ellipse((size * 0.28, size * 0.72, size * 0.42, size * 0.95), (255, 255, 255, 150))
    return p.done()


@lru_cache(maxsize=16)
def hill_sprite(w: int, h: int, color: str) -> Image.Image:
    p = Pen(w, h)
    p.ellipse((0, 8, w, h * 2), mix(color, "#000000", 0.15))
    p.ellipse((0, 0, w, h * 2 - 8), color)
    return p.done()


@lru_cache(maxsize=8)
def tree_sprite(color: str) -> Image.Image:
    p = Pen(260, 340)
    p.rrect((112, 170, 148, 335), 12, "#92400E")
    for dx, dy, r, k in ((0, 95, 90, 0.0), (-60, 150, 62, 0.1), (60, 150, 62, 0.1), (0, 160, 70, 0.05)):
        p.circle(130 + dx, dy, r, mix(color, "#000000", k))
    p.circle(100, 70, 26, (255, 255, 255, 45))
    return p.done()


@lru_cache(maxsize=32)
def label_sprite(text: str, bg: str, fg: str, size: int) -> Image.Image:
    font = ImageFont.truetype(str(FONTS_DIR / "Poppins-ExtraBold.ttf"), size * SS)
    tw = font.getlength(text) / SS
    w, h = int(tw + size * 1.3), int(size * 1.75)
    p = Pen(w + 12, h + 16)
    p.rrect((6, 14, w + 6, h + 14), h // 2, mix(bg, "#000000", 0.35))
    p.rrect((6, 6, w + 6, h + 6), h // 2, bg)
    p.text(((w + 12) / 2, h / 2 + 8), text, font, fg)
    return p.done()


@lru_cache(maxsize=32)
def emoji_sprite(char: str, size: int) -> Image.Image | None:
    for cand in ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", "/System/Library/Fonts/Apple Color Emoji.ttc",
                 "C:/Windows/Fonts/seguiemj.ttf"]:
        if Path(cand).exists():
            try:
                font = ImageFont.truetype(cand, 109 if "Noto" in cand else 160)
                im = Image.new("RGBA", (420, 320), (0, 0, 0, 0))
                ImageDraw.Draw(im).text((10, 10), char, font=font, embedded_color=True)
                box = im.getbbox()
                if box:
                    im = im.crop(box)
                    k = size / max(im.size)
                    return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
            except OSError:
                continue
    return None


def arrow_layer(a: dict) -> Image.Image:
    (x0, y0), (x1, y1) = a["from"], a["to"]
    bend = a.get("bend", 0.25)
    color, width = a.get("color", "#FFFFFF"), a.get("width", 16)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    nx, ny = -(y1 - y0), (x1 - x0)
    cx, cy = mx + nx * bend, my + ny * bend
    pts = []
    for k in range(41):
        t = k / 40
        pts.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1))
    p = Pen(W, H)
    shadow = (0, 0, 0, 70)
    p.line([(x + 4, y + 6) for x, y in pts[:-4]], shadow, width)
    p.line(pts[:-4], color, width)
    ex, ey = pts[-1]
    dx, dy = ex - pts[-6][0], ey - pts[-6][1]
    ang = math.atan2(dy, dx)
    L = width * 3.2
    head = [(ex + math.cos(ang) * width, ey + math.sin(ang) * width),
            (ex - L * math.cos(ang - 0.55), ey - L * math.sin(ang - 0.55)),
            (ex - L * math.cos(ang + 0.55), ey - L * math.sin(ang + 0.55))]
    p.poly([(x + 4, y + 6) for x, y in head], shadow)
    p.poly(head, color)
    return p.done()


# ----------------------------------------------------------------------------- static set

def build_set(s: dict) -> Image.Image:
    """Static backdrop: sky gradient, sun haze, far clouds (blurred), mountains with
    atmospheric perspective, hills, ground, trees, vignette."""
    top, bottom = s.get("sky", ["#38BDF8", "#E0F2FE"])
    col = Image.new("RGBA", (1, 256))
    for y in range(256):
        col.putpixel((0, y), rgba(mix(top, bottom, ease_in_out(y / 255))))
    img = col.resize((W, H), Image.BICUBIC)
    # warm haze where the light comes from
    if s.get("haze", True):
        hz = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        hx, hy = s.get("light", [820, 380])
        ImageDraw.Draw(hz).ellipse((hx - 520, hy - 520, hx + 520, hy + 520), fill=(255, 244, 214, 70))
        img.alpha_composite(hz.filter(ImageFilter.GaussianBlur(160)))
    # far clouds, blurred for depth of field
    rng = random.Random(s.get("seed", 3))
    far = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(far)
    for _ in range(int(s.get("far_clouds", 4))):
        x, y, sc = rng.uniform(-100, W + 100), rng.uniform(150, 900), rng.uniform(0.6, 1.3)
        for dx, dy, r in ((0, 0, 60), (60, -25, 75), (130, 0, 58), (65, 20, 60)):
            fd.ellipse((x + dx * sc - r * sc, y + dy * sc - r * sc, x + dx * sc + r * sc, y + dy * sc + r * sc),
                       fill=(255, 255, 255, 120))
    img.alpha_composite(far.filter(ImageFilter.GaussianBlur(6)))
    p = Pen(W // 2, H // 2)  # half-size pen for big static shapes (still anti-aliased)
    k = 0.5
    sky_mid = mix(top, bottom, 0.7)
    for m in s.get("mountains", []):
        x, y, w, h = m["x"] * k, m["y"] * k, m["w"] * k, m["h"] * k
        color = mix(m.get("color", "#64748B"), sky_mid, float(m.get("haze", 0.35)))
        p.shaded("poly", ([(x - w / 2, y), (x, y - h), (x + w / 2, y)],), color, off=(-0.22, 0.0), shade=0.18)
        if m.get("snow", True):
            p.poly([(x - w * 0.14, y - h * 0.72), (x, y - h), (x + w * 0.14, y - h * 0.72), (x + w * 0.07, y - h * 0.68),
                    (x + w * 0.02, y - h * 0.75), (x - w * 0.05, y - h * 0.67)], mix("#FFFFFF", sky_mid, 0.15))
    for hl in s.get("hills", []):
        x, y, w, h = hl["x"] * k, hl["y"] * k, hl["w"] * k, hl["h"] * k
        p.shaded("ellipse", ((x - w / 2, y - h / 2, x + w / 2, y + h / 2),), hl.get("color", "#4ADE80"), off=(-0.05, -0.08),
                 shade=0.2, light=0.12)
    if s.get("ground"):
        g = s["ground"]
        p.rrect((-40, g["y"] * k, W * k + 40, H * k + 40), 30, g.get("color", "#22C55E"))
        p.rrect((-40, g["y"] * k, W * k + 40, g["y"] * k + 14), 7, mix(g.get("color", "#22C55E"), "#FFFFFF", 0.25))
    for t in s.get("trees", []):
        x, y, sc = t["x"] * k, t["y"] * k, t.get("scale", 1.0) * k
        p.rrect((x - 14 * sc, y - 120 * sc, x + 14 * sc, y), 8, "#92400E")
        for dx, dy, r in ((0, -190, 85), (-55, -140, 60), (55, -140, 60)):
            p.circle(x + dx * sc, y + dy * sc, r * sc, t.get("color", "#16A34A"))
    layer = p.done().resize((W, H), Image.LANCZOS)
    img.alpha_composite(layer)
    return img


@lru_cache(maxsize=2)
def vignette(strength: float = 0.35) -> Image.Image:
    small = Image.new("L", (108, 192), 0)
    d = ImageDraw.Draw(small)
    d.ellipse((-30, -20, 138, 212), fill=255)
    small = small.filter(ImageFilter.GaussianBlur(22))
    mask = small.resize((W, H), Image.BICUBIC).point(lambda v: int((255 - v) * strength))
    v = Image.new("RGBA", (W, H), (5, 8, 25, 0))
    v.putalpha(mask)
    return v


def sea_strip(color: str, amp: int, wavelength: int, height: int) -> Image.Image:
    w = W + wavelength
    p = Pen(w, height)
    pts = [(0, height)]
    for x in range(0, w + 1, 8):
        pts.append((x, amp + amp * math.sin(2 * math.pi * x / wavelength)))
    pts.append((w, height))
    p.poly(pts, color)
    return p.done()


# ----------------------------------------------------------------------------- actor runtime

class Actor:
    def __init__(self, a: dict, duration: float, words: list[tuple[float, float]], seed: int):
        self.a, self.duration, self.words = a, duration, words
        self.kind = a["kind"]
        self.start = float(a.get("start", 0.0))
        self.end = float(a.get("end", duration + 1))
        self.rng = random.Random(seed)
        if self.kind == "arrow":
            self.layer = arrow_layer(a)
        if self.kind in ("rain", "vapor"):
            n = int(a.get("count", 26 if self.kind == "rain" else 18))
            self.parts = [(self.rng.random(), self.rng.random(), 0.75 + self.rng.random() * 0.5) for _ in range(n)]
        if self.kind == "sea":
            amp, wl = a.get("amp", 18), a.get("wavelength", 260)
            h = H - int(a.get("y", 1500)) + amp * 2
            self.sea = [sea_strip(a.get("back", "#1D4ED8"), amp, wl, h), sea_strip(a.get("color", "#3B82F6"), amp, wl, h)]

    def talking(self, t: float) -> str:
        for s, e in self.words:
            if s - 0.02 <= t <= e + 0.02:
                return "open" if int(t * 11) % 2 == 0 else "mid"
        return "closed"

    def transform(self, t: float) -> tuple[float, float, float, float]:
        """Returns x, y, scale, alpha for time t (scene-relative)."""
        a = self.a
        x, y = float(a.get("x", W / 2)), float(a.get("y", H / 2))
        if a.get("path"):
            path = a["path"]
            if t <= path[0][0]:
                x, y = path[0][1], path[0][2]
            elif t >= path[-1][0]:
                x, y = path[-1][1], path[-1][2]
            else:
                for (t0, x0, y0), (t1, x1, y1) in zip(path, path[1:]):
                    if t0 <= t <= t1:
                        u = ease_in_out((t - t0) / max(1e-6, t1 - t0))
                        x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
                        break
        scale = float(a.get("scale", 1.0))
        if a.get("grow"):
            g0, g1 = a["grow"]
            gd = float(a.get("grow_time", max(0.5, self.duration * 0.6)))
            scale *= g0 + (g1 - g0) * ease_in_out(clamp01((t - self.start) / gd))
        alpha = 1.0
        lt = t - self.start
        enter, ed = a.get("enter", "pop"), float(a.get("enter_time", 0.4))
        u = clamp01(lt / ed)
        if enter == "pop":
            scale *= max(0.01, ease_out_back(u))
        elif enter == "fade":
            alpha = u
        elif enter == "slide-left":
            x -= (1 - ease_out_back(u)) * 700
        elif enter == "slide-right":
            x += (1 - ease_out_back(u)) * 700
        elif enter == "slide-up":
            y += (1 - ease_out_back(u)) * 900
        elif enter == "fall":
            y -= (1 - ease_out_back(u)) * 1000
        if a.get("bob"):
            y += math.sin(2 * math.pi * t / float(a.get("bob_period", 1.6)) + self.start) * float(a["bob"])
        return x, y, scale, alpha

    def draw(self, frame: Image.Image, t: float) -> None:
        if not (self.start <= t < self.end):
            return
        a, k = self.a, self.kind
        if k == "sea":
            ys = int(a.get("y", 1500))
            wl = a.get("wavelength", 260)
            for i, strip in enumerate(self.sea):
                off = int((t * a.get("speed", 60) * (1 + 0.6 * i)) % wl)
                frame.alpha_composite(strip, (-off if i else -(wl - off) % wl, ys - a.get("amp", 18) + i * 34))
            return
        if k in ("rain", "vapor"):
            self._particles(frame, t)
            return
        x, y, scale, alpha = self.transform(t)
        if k == "arrow":
            pulse = 0.9 + 0.1 * math.sin(t * 5)
            fade = clamp01((t - self.start) / 0.35)
            self._paste(frame, self.layer, W / 2, H / 2, 1.0, alpha * fade * pulse, anchor="center")
            return
        blink = (t + self.start * 1.7) % 3.3 < 0.13
        if k == "buddy":
            pose = a.get("pose", "idle")
            if pose == "wave":
                pose = "wave0" if int(t * 4) % 2 == 0 else "wave1"
            mouth = self.talking(t) if a.get("talk") else "closed"
            look = 1.0 if a.get("facing", "right") == "right" else -1.0
            spr = buddy_sprite(a.get("skin", "#F5C6A5"), a.get("hair", "#3B2314"), a.get("hair_style", "short"),
                               a.get("shirt", "#F97316"), a.get("pants", "#1E3A8A"), a.get("shoes", "#111827"),
                               pose, mouth, blink, look)
            if a.get("facing", "right") == "left":
                spr = spr.transpose(Image.FLIP_LEFT_RIGHT)
            breathe = 1 + 0.012 * math.sin(t * 2.4)
            self._paste(frame, spr, x, y, scale * breathe, alpha, anchor="bottom")
        elif k == "drop":
            mouth = self.talking(t) if a.get("talk") else "closed"
            spr = drop_char_sprite(a.get("color", "#3B82F6"), mouth, blink, 1.0 if a.get("facing", "right") == "right" else -1.0)
            self._paste(frame, spr, x, y, scale, alpha, anchor="bottom")
        elif k == "cloud":
            mouth = self.talking(t) if a.get("talk") else "closed"
            spr = cloud_sprite(a.get("variant", "white"), bool(a.get("face", False)), mouth, blink and a.get("face", False))
            self._paste(frame, spr, x, y, scale, alpha)
        elif k == "sun":
            r = int(a.get("r", 110))
            rays, core = sun_parts(r, bool(a.get("face", True)))
            self._paste(frame, sun_glow(r), x, y, scale * (1 + 0.05 * math.sin(t * 2)), alpha)
            self._paste(frame, rays.rotate(-t * a.get("spin", 18), resample=Image.BICUBIC), x, y, scale, alpha)
            self._paste(frame, core, x, y, scale * (1 + 0.02 * math.sin(t * 3)), alpha)
        elif k == "hill":
            spr = hill_sprite(int(a.get("w", 700)), int(a.get("h", 360)), a.get("color", "#4ADE80"))
            self._paste(frame, spr, x, y, scale, alpha)
        elif k == "tree":
            spr = tree_sprite(a.get("color", "#16A34A"))
            self._paste(frame, spr, x, y, scale, alpha, anchor="bottom")
        elif k == "label":
            spr = label_sprite(a["text"], a.get("bg", "#FFFFFF"), a.get("fg", "#0F172A"), int(a.get("size", 46)))
            self._paste(frame, spr, x, y, scale, alpha)
        elif k == "emoji":
            spr = emoji_sprite(a["char"], int(a.get("size", 220)))
            if spr:
                self._paste(frame, spr, x, y, scale, alpha)

    def _particles(self, frame: Image.Image, t: float) -> None:
        a = self.a
        x0, x1 = a.get("area", [200, 880])
        y0, y1 = float(a.get("y0", 600)), float(a.get("y1", 1500))
        lt = t - self.start
        ramp = clamp01(lt / 0.6)
        if self.kind == "rain":
            spr = small_drop(int(a.get("size", 30)), a.get("color", "#60A5FA"))
            speed = float(a.get("speed", 0.9))
            for i, (px, ph, sp) in enumerate(self.parts):
                if i / len(self.parts) > ramp:
                    continue
                u = (ph + lt * speed * sp) % 1.0
                frame.alpha_composite(spr, (int(x0 + px * (x1 - x0)), int(y0 + u * (y1 - y0))))
        else:  # vapor: soft wobbling bubbles rising and fading
            size = int(a.get("size", 26))
            speed = float(a.get("speed", 0.35))
            for i, (px, ph, sp) in enumerate(self.parts):
                if i / len(self.parts) > ramp:
                    continue
                u = (ph + lt * speed * sp) % 1.0
                xx = x0 + px * (x1 - x0) + math.sin(u * 9 + px * 20) * 26
                yy = y0 + (y1 - y0) * u
                al = int(200 * math.sin(math.pi * u))
                r = size * (0.6 + 0.6 * u)
                dot = _soft_dot(int(r), al)
                frame.alpha_composite(dot, (int(xx - r), int(yy - r)))

    @staticmethod
    def _paste(frame, spr, x, y, scale, alpha, anchor="center"):
        if scale <= 0.02 or alpha <= 0.01:
            return
        if abs(scale - 1) > 0.004:
            q = round(scale, 3)
            spr = spr.resize((max(1, int(spr.width * q)), max(1, int(spr.height * q))), Image.BILINEAR)
        if alpha < 0.999:
            al = spr.getchannel("A").point(lambda v: int(v * alpha))
            spr = spr.copy(); spr.putalpha(al)
        if anchor == "bottom":
            px, py = int(x - spr.width / 2), int(y - spr.height)
        else:
            px, py = int(x - spr.width / 2), int(y - spr.height / 2)
        # clip to frame
        if px >= W or py >= H or px + spr.width <= 0 or py + spr.height <= 0:
            return
        cx0, cy0 = max(0, -px), max(0, -py)
        cx1, cy1 = min(spr.width, W - px), min(spr.height, H - py)
        frame.alpha_composite(spr.crop((cx0, cy0, cx1, cy1)), (px + cx0, py + cy0))


@lru_cache(maxsize=128)
def _soft_dot(r: int, alpha: int) -> Image.Image:
    p = Pen(2 * r + 2, 2 * r + 2)
    p.circle(r + 1, r + 1, r, (255, 255, 255, alpha))
    p.circle(r + 1 - r * 0.3, r + 1 - r * 0.3, r * 0.3, (255, 255, 255, min(255, alpha + 40)))
    return p.done()


# ----------------------------------------------------------------------------- render

def render_clip(desc: dict, duration: float, out: Path, words: list[tuple[float, float]] | None = None,
                defaults: dict | None = None, fps: int = FPS, seed: int = 1) -> Path:
    """Render a cartoon scene to an MP4 clip (no audio)."""
    defaults = defaults or {}
    base_set = {**defaults.get("set", {}), **desc.get("set", {})}
    bg = build_set(base_set)
    actors = []
    for i, a in enumerate(desc.get("actors", [])):
        merged = {**defaults.get(a["kind"], {}), **a}
        actors.append(Actor(merged, duration, words or [], seed * 100 + i))
    n = max(1, int(round(duration * fps)))
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
                             "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        cam = desc.get("camera", defaults.get("camera", "zoom-in"))
        zoom_to = float(desc.get("zoom", defaults.get("zoom", 1.06)))
        vig = vignette(float(base_set.get("vignette", 0.32))) if base_set.get("vignette", 0.32) else None
        for f in range(n):
            t = f / fps
            frame = bg.copy()
            for act in actors:
                act.draw(frame, t)
            if vig is not None:
                frame.alpha_composite(vig)
            if cam in ("zoom-in", "zoom-out"):
                u = ease_in_out(t / max(duration, 1e-6))
                z = 1 + (zoom_to - 1) * (u if cam == "zoom-in" else 1 - u)
                cw, ch = W / z, H / z
                fx, fy = desc.get("focus", [W / 2, H * 0.42])
                x0 = min(max(0, fx - cw / 2), W - cw)
                y0 = min(max(0, fy - ch / 2), H - ch)
                frame = frame.transform((W, H), Image.EXTENT, (x0, y0, x0 + cw, y0 + ch), Image.BILINEAR)
            proc.stdin.write(frame.convert("RGB").tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding cartoon clip: " + proc.stderr.read().decode()[-800:])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene", type=Path, help="JSON with {set, actors} (a cartoon background)")
    ap.add_argument("--duration", type=float, default=4.0)
    ap.add_argument("--out", type=Path, default=Path("cartoon_preview.mp4"))
    ap.add_argument("--frame", type=float, help="instead of a clip, save a PNG at this time")
    args = ap.parse_args()
    desc = json.loads(args.scene.read_text(encoding="utf-8"))
    if args.frame is not None:
        bg = build_set(desc.get("set", {}))
        for i, a in enumerate(desc.get("actors", [])):
            Actor(a, args.duration, [], i).draw(bg, args.frame)
        bg.convert("RGB").save(args.out.with_suffix(".png"))
        print(args.out.with_suffix(".png"))
    else:
        print(render_clip(desc, args.duration, args.out))


if __name__ == "__main__":
    main()
