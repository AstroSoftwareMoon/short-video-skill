#!/usr/bin/env python3
"""Build the README showcase images (banner, GIFs, style gallery, safe-zone guide)
from rendered example videos.

  python3 skills/short-video/scripts/make_video.py examples/*/video.json --out renders
  python3 tools/build_showcase.py --renders renders --out docs
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "short-video" / "scripts"
FONTS = ROOT / "skills" / "short-video" / "assets" / "fonts"
sys.path.insert(0, str(SCRIPTS))


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def frame_at(mp4: Path, t: float, width: int = 540) -> Image.Image:
    tmp = Path(tempfile.mktemp(suffix=".png"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1",
                    "-vf", f"scale={width}:-2", str(tmp)], check=True)
    im = Image.open(tmp).convert("RGBA")
    tmp.unlink()
    return im


def gif(mp4: Path, start: float, dur: float, out: Path, width: int = 320, fps: int = 12) -> None:
    vf = f"fps={fps},scale={width}:-2:flags=lanczos"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-t", str(dur), "-i", str(mp4), "-filter_complex",
                    f"[0:v]{vf},split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                    str(out)], check=True)


def phone(screen: Image.Image, width: int = 300) -> Image.Image:
    """Wrap a 9:16 frame in a simple phone mockup with shadow."""
    sw = width
    sh = int(sw * 16 / 9)
    scr = screen.resize((sw, sh), Image.LANCZOS)
    bez = 14
    W, H = sw + bez * 2, sh + bez * 2
    pad = 40
    out = Image.new("RGBA", (W + pad * 2, H + pad * 2), (0, 0, 0, 0))
    shadow = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((pad + 6, pad + 18, pad + W + 6, pad + H + 18), 46, fill=(0, 0, 0, 120))
    out.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
    body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(body)
    d.rounded_rectangle((0, 0, W - 1, H - 1), 44, fill=(17, 17, 24, 255), outline=(70, 70, 90, 255), width=3)
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, sw - 1, sh - 1), 32, fill=255)
    body.paste(scr, (bez, bez), mask)
    d.rounded_rectangle((W // 2 - 40, bez + 8, W // 2 + 40, bez + 26), 9, fill=(17, 17, 24, 255))
    out.alpha_composite(body, (pad, pad))
    return out


def gradient(w: int, h: int, c1: tuple, c2: tuple) -> Image.Image:
    col = Image.new("RGBA", (1, 2))
    col.putpixel((0, 0), c1 + (255,)); col.putpixel((0, 1), c2 + (255,))
    g = col.resize((w, h), Image.BILINEAR)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((w * 0.45, -h * 0.4, w * 1.3, h * 0.9), fill=(236, 72, 153, 70))
    ImageDraw.Draw(glow).ellipse((-w * 0.2, h * 0.5, w * 0.5, h * 1.4), fill=(59, 130, 246, 70))
    g.alpha_composite(glow.filter(ImageFilter.GaussianBlur(120)))
    return g


def chip(d: ImageDraw.ImageDraw, xy, text, f, bg, fg) -> int:
    x, y = xy
    w = int(f.getlength(text)) + 36
    d.rounded_rectangle((x, y, x + w, y + 52), 26, fill=bg)
    d.text((x + 18, y + 26), text, font=f, fill=fg, anchor="lm")
    return x + w + 12


def banner(frames: list[Image.Image], out: Path) -> None:
    W, H = 1600, 860
    img = gradient(W, H, (15, 12, 41), (49, 21, 92))
    d = ImageDraw.Draw(img)
    d.text((90, 150), "short-video", font=font("Anton-Regular.ttf", 128), fill=(255, 255, 255))
    d.text((94, 310), "Topic in. Vertical video out.", font=font("Poppins-ExtraBold.ttf", 46), fill=(255, 225, 77))
    lines = ["Hook-first script · natural voice-over in 25+ languages",
             "Animated characters or AI visuals · karaoke subtitles",
             "MP4 + script + caption + hashtags — never uploads"]
    for i, l in enumerate(lines):
        d.text((96, 400 + i * 48), l, font=font("Poppins-ExtraBold.ttf", 25), fill=(226, 232, 240))
    f = font("Poppins-ExtraBold.ttf", 24)
    x = 96
    for t, bg, fg in (("TikTok", (255, 255, 255), (15, 23, 42)), ("Reels", (236, 72, 153), (255, 255, 255)),
                      ("Shorts", (239, 68, 68), (255, 255, 255)), ("Claude Skill", (255, 225, 77), (15, 23, 42))):
        x = chip(d, (x, 600), t, f, bg, fg)
    d.text((96, 720), "1080×1920 · 30 fps · -14 LUFS · ES · EN · PT · FR · DE · IT · JA · ZH …",
           font=font("Poppins-ExtraBold.ttf", 22), fill=(148, 163, 184))
    xs = [910, 1115, 1320]
    ys = [120, 40, 120]
    for fr, x, y in zip(frames, xs, ys):
        p = phone(fr, 230)
        img.alpha_composite(p, (x - 40, y))
    img.convert("RGB").save(out, quality=92)


def labeled_row(items: list[tuple[Image.Image, str]], out: Path, width: int = 270, title: str | None = None) -> None:
    phones = [phone(im, width) for im, _ in items]
    pw, ph = phones[0].size
    top = 90 if title else 20
    W = pw * len(phones) + 40
    H = ph + top + 70
    img = gradient(W, H, (15, 12, 41), (30, 27, 75))
    d = ImageDraw.Draw(img)
    if title:
        d.text((W // 2, 50), title, font=font("Poppins-ExtraBold.ttf", 34), fill=(255, 255, 255), anchor="mm")
    for i, (p, (_, cap)) in enumerate(zip(phones, items)):
        img.alpha_composite(p, (20 + i * pw, top))
        d.text((20 + i * pw + pw // 2, top + ph + 22), cap, font=font("Poppins-ExtraBold.ttf", 24), fill=(255, 225, 77), anchor="mm")
    img.convert("RGB").save(out, quality=90)


def safezones(fr: Image.Image, out: Path) -> None:
    from common import load_preset
    s = load_preset("platforms")["universal"]["safe"]
    base = fr.resize((1080, 1920), Image.LANCZOS)
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    red, org = (239, 68, 68, 120), (249, 115, 22, 110)
    d.rectangle((0, 0, 1080, s["top"]), fill=red)
    d.rectangle((0, 1920 - s["bottom"], 1080, 1920), fill=red)
    d.rectangle((1080 - s["right"], s["top"], 1080, 1920 - s["bottom"]), fill=org)
    d.rectangle((0, s["top"], s["left"], 1920 - s["bottom"]), fill=org)
    d.rectangle((s["left"], s["top"], 1080 - s["right"], 1920 - s["bottom"]), outline=(34, 197, 94, 255), width=8)
    f = font("Poppins-ExtraBold.ttf", 40)
    d.text((540, s["top"] // 2), "TOP BAR · 220 px", font=f, fill="white", anchor="mm")
    d.text((540, 1920 - s["bottom"] // 2), "CAPTION / MUSIC · 480 px", font=f, fill="white", anchor="mm")
    d.text((1080 - s["right"] // 2, 960), "ICONS", font=font("Poppins-ExtraBold.ttf", 30), fill="white", anchor="mm")
    d.text((540, s["top"] + 50), "SAFE ZONE", font=f, fill=(34, 197, 94), anchor="mm")
    base.alpha_composite(ov)
    labeled_row([(fr, "Your video"), (base, "Universal safe zone")], out, width=300)


def style_previews(work: Path) -> list[tuple[Image.Image, str]]:
    import make_video
    res = []
    for style, text, lang in (("bold-pop", "Esto cambia todo para siempre.", "es-ES"),
                              ("boxed", "This changes everything forever.", "en-US"),
                              ("neon", "Isso muda tudo para sempre.", "pt-BR"),
                              ("clean", "Ça change tout pour toujours.", "fr-FR")):
        spec = {"title": style, "slug": f"style-{style}", "language": lang, "platform": "universal", "style": style,
                "voice": {"engine": "espeak"}, "sfx": False,
                "scenes": [{"role": "hook", "text": text, "title": style.upper(), "sticker": "✨"},
                           {"role": "cta", "text": text}],
                "caption": "Style preview", "hashtags": ["#a1", "#b2", "#c3"]}
        sp = work / f"{style}.json"
        sp.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        rep = make_video.render(sp, work, preview=True, log=lambda *_: None)
        mp4 = Path(rep["file"])
        lines = (mp4.parent / "subtitles.srt").read_text(encoding="utf-8").split("\n\n")
        t0 = lines[1].split("\n")[1].split(" --> ")[0] if len(lines) > 1 else "00:00:00,500"
        h, m, s = t0.replace(",", ".").split(":")
        res.append((frame_at(mp4, float(s) + 0.25), style))
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--renders", type=Path, default=Path("renders"))
    ap.add_argument("--out", type=Path, default=ROOT / "docs")
    ap.add_argument("--skip-styles", action="store_true")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    es = args.renders / "por-que-llueve" / "por-que-llueve.mp4"
    en = args.renders / "why-does-it-rain" / "why-does-it-rain.mp4"
    mx = args.renders / "la-regla-de-los-2-minutos" / "la-regla-de-los-2-minutos.mp4"

    gif(es, 0.0, 9.0, args.out / "demo-es-por-que-llueve.gif")
    gif(en, 9.0, 9.0, args.out / "demo-en-why-does-it-rain.gif")
    gif(mx, 0.0, 8.0, args.out / "demo-es-mx-neon.gif")
    banner([frame_at(es, 0.9), frame_at(en, 14.5), frame_at(mx, 6.5)], args.out / "banner.png")
    labeled_row([(frame_at(es, t), c) for t, c in ((0.9, "0:01 Hook"), (5.0, "0:05 Sun"), (12.5, "0:12 Evaporation"),
                                                    (20.0, "0:20 Cloud"), (29.5, "0:29 Rain!"))],
                args.out / "storyboard-es.jpg", width=230, title="¿Por qué llueve? — storyboard (es-ES)")
    labeled_row([(frame_at(es, 13.0), "Español (es-ES) · bold-pop"), (frame_at(en, 13.0), "English (en-US) · boxed")],
                args.out / "es-vs-en.jpg", width=300, title="Same story, transcreated — not translated")
    safezones(frame_at(es, 20.0, 1080), args.out / "safe-zones.jpg")
    if not args.skip_styles:
        work = Path(tempfile.mkdtemp())
        labeled_row(style_previews(work), args.out / "styles.jpg", width=240, title="Subtitle styles")
        shutil.rmtree(work, ignore_errors=True)
    for name, slug in (("es-por-que-llueve", "por-que-llueve"), ("en-why-does-it-rain", "why-does-it-rain"),
                       ("es-regla-2-minutos", "la-regla-de-los-2-minutos")):
        dst = ROOT / "examples" / name / "output"
        dst.mkdir(parents=True, exist_ok=True)
        for f in ("script.md", "caption.txt", "subtitles.srt", "subtitles.vtt", "cover.jpg", "contact_sheet.jpg", "report.json"):
            src = args.renders / slug / f
            if src.exists():
                shutil.copy(src, dst / f)
    print("showcase written to", args.out)


if __name__ == "__main__":
    main()
