"""Shared helpers for the short-video skill (stdlib only)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
PRESETS_DIR = ASSETS_DIR / "presets"

W, H, FPS = 1080, 1920, 30


class SkillError(RuntimeError):
    """A user-facing error with a readable message."""


def load_json(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_preset(name: str) -> dict:
    return load_json(PRESETS_DIR / f"{name}.json")


def run(cmd: list[str], *, capture: bool = True, input_bytes: bytes | None = None) -> subprocess.CompletedProcess:
    """Run a command; raise SkillError with the tail of stderr on failure."""
    proc = subprocess.run(cmd, input=input_bytes, capture_output=capture)
    if proc.returncode != 0:
        tail = (proc.stderr or b"").decode("utf-8", "replace")[-2500:]
        raise SkillError(f"Command failed ({proc.returncode}): {' '.join(map(str, cmd[:6]))} ...\n{tail}")
    return proc


def require_binary(name: str, hint: str = "") -> str:
    path = shutil.which(name)
    if not path:
        raise SkillError(f"'{name}' not found in PATH. {hint}".strip())
    return path


def ffprobe_json(path: str | Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    return json.loads(out.stdout)


def media_duration(path: str | Path) -> float:
    info = ffprobe_json(path)
    return float(info["format"].get("duration", 0.0))


def lang_base(lang: str) -> str:
    return (lang or "en").replace("_", "-").split("-")[0].lower()


def slugify(text: str, max_len: int = 48) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return (text[:max_len].rstrip("-")) or "video"


def _hex_parts(color: str) -> tuple[int, int, int, int]:
    """'#RRGGBB' or '#RRGGBBAA' -> (r, g, b, a) where a is opacity 0-255."""
    c = color.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) not in (6, 8):
        raise SkillError(f"Invalid color '{color}' (use #RRGGBB or #RRGGBBAA)")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    a = int(c[6:8], 16) if len(c) == 8 else 255
    return r, g, b, a


def ass_color(color: str) -> str:
    """#RRGGBB[AA] -> ASS &HAABBGGRR (ASS alpha: 00 opaque, FF transparent)."""
    r, g, b, a = _hex_parts(color)
    return f"&H{255 - a:02X}{b:02X}{g:02X}{r:02X}"


def ass_inline_color(color: str) -> str:
    """#RRGGBB -> &HBBGGRR& for inline override tags (\\c, \\3c)."""
    r, g, b, _ = _hex_parts(color)
    return f"&H{b:02X}{g:02X}{r:02X}&"


def ff_color(color: str) -> str:
    """#RRGGBB[AA] -> ffmpeg color syntax 0xRRGGBB[@alpha]."""
    r, g, b, a = _hex_parts(color)
    base = f"0x{r:02X}{g:02X}{b:02X}"
    return base if a == 255 else f"{base}@{a / 255:.3f}"


def ts_srt(sec: float) -> str:
    sec = max(0.0, sec)
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ts_ass(sec: float) -> str:
    sec = max(0.0, sec)
    cs = int(round(sec * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def ts_human(sec: float) -> str:
    m, s = divmod(max(0.0, sec), 60)
    return f"{int(m):02d}:{s:04.1f}"
