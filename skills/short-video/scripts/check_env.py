#!/usr/bin/env python3
"""Check everything the short-video skill needs and print how to fix what is missing."""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys

from common import FONTS_DIR

ok_all = True


def line(ok: bool, name: str, detail: str, required: bool = True) -> None:
    global ok_all
    mark = "✔" if ok else ("✖" if required else "•")
    if required and not ok:
        ok_all = False
    print(f"{mark} {name:<18} {detail}")


def main() -> None:
    line(sys.version_info >= (3, 10), "python", sys.version.split()[0] + " (need ≥ 3.10)")
    ff = shutil.which("ffmpeg")
    if ff:
        out = subprocess.run([ff, "-hide_banner", "-buildconf"], capture_output=True, text=True).stdout
        ver = subprocess.run([ff, "-version"], capture_output=True, text=True).stdout.split("\n")[0]
        line("--enable-libass" in out, "ffmpeg + libass", ver[:60] if "--enable-libass" in out else "ffmpeg lacks libass")
        line("--enable-libx264" in out, "libx264", "H.264 encoder")
    else:
        line(False, "ffmpeg", "install: apt install ffmpeg | brew install ffmpeg | winget install ffmpeg")
    line(bool(shutil.which("ffprobe")), "ffprobe", "comes with ffmpeg")
    line(importlib.util.find_spec("PIL") is not None, "Pillow", "pip install pillow")
    fonts = sorted(p.name for p in FONTS_DIR.glob("*.ttf"))
    line(len(fonts) >= 3, "bundled fonts", ", ".join(fonts))
    line(bool(shutil.which("fc-match")), "fontconfig", "font fallback for non-Latin scripts", required=False)
    print("\nVoices (at least one):")
    engines = {
        "edge": importlib.util.find_spec("edge_tts") is not None,
        "elevenlabs": bool(os.environ.get("ELEVENLABS_API_KEY")),
        "openai": bool(os.environ.get("OPENAI_API_KEY")),
        "piper": bool(shutil.which("piper")),
        "say": bool(shutil.which("say")),
        "espeak": bool(shutil.which("espeak-ng") or shutil.which("espeak")),
    }
    hints = {"edge": "pip install edge-tts", "elevenlabs": "export ELEVENLABS_API_KEY=…", "openai": "export OPENAI_API_KEY=…",
             "piper": "pip install piper-tts", "say": "macOS only", "espeak": "apt install espeak-ng (drafts)"}
    for k, v in engines.items():
        line(v, k, "ready" if v else hints[k], required=False)
    if not any(engines.values()):
        line(False, "voice engine", "install at least one engine above")
    print("\nOptional:")
    line(importlib.util.find_spec("faster_whisper") is not None, "faster-whisper", "exact word alignment (align: whisper)", required=False)
    line(bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
         "AI images", "OPENAI_API_KEY or GEMINI_API_KEY for ai-image scenes", required=False)
    emoji = any(os.path.exists(p) for p in ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
                                              "/System/Library/Fonts/Apple Color Emoji.ttc", "C:/Windows/Fonts/seguiemj.ttf"])
    line(emoji, "color emoji font", "stickers / emoji actors (fonts-noto-color-emoji)", required=False)
    print("\nREADY" if ok_all else "\nMISSING REQUIRED DEPENDENCIES")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
