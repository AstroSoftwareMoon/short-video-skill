#!/usr/bin/env python3
"""Quality gate for a rendered short: format, loudness, hook timing, subtitle density.

  python3 qa_check.py out/my-video/my-video.mp4 [--platform tiktok]
Also builds cover.jpg and contact_sheet.jpg (look at the sheet before delivering!).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from common import ffprobe_json, load_preset, run


def loudness(mp4: Path) -> float | None:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4), "-map", "0:a:0",
                           "-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", proc.stderr)
    return float(m[-1]) if m else None


def check(mp4: Path, *, platform: str = "universal", timeline: list | None = None, lines: list | None = None,
          preview: bool = False) -> dict:
    plat = load_preset("platforms")[platform]
    info = ffprobe_json(mp4)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), {})
    dur = float(info["format"].get("duration", 0))
    fps = eval(v.get("r_frame_rate", "0/1")) if v else 0  # noqa: S307 - "30/1"
    checks = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    want = (540, 960) if preview else (1080, 1920)
    add("resolution", (v.get("width"), v.get("height")) == want, f"{v.get('width')}x{v.get('height')} (want {want[0]}x{want[1]})")
    add("frame rate", abs(fps - 30) < 0.01, f"{fps:.2f} fps")
    add("video codec", v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p", f"{v.get('codec_name')} {v.get('pix_fmt')}")
    add("audio", a.get("codec_name") == "aac" and a.get("sample_rate") == "48000", f"{a.get('codec_name')} {a.get('sample_rate')} Hz")
    add("duration", 3 <= dur <= plat["max_seconds"], f"{dur:.1f}s (max {plat['max_seconds']}s for {plat['label']})")
    lufs = loudness(mp4)
    add("loudness", lufs is not None and -16.5 <= lufs <= -12.5, f"{lufs} LUFS integrated (target -14)")
    if timeline:
        first_word = timeline[0]["words"][0]["start"] if timeline[0]["words"] else 0
        add("voice starts immediately", first_word <= 0.35, f"first word at {first_word:.2f}s")
        hook_end = timeline[0].get("hook_end", timeline[0]["voice_end"])
        add("hook within 2 s", hook_end <= 2.6, f"hook sentence ends at {hook_end:.2f}s")
    if lines:
        mx = max(len(l["words"]) for l in lines)
        add("words per subtitle line", mx <= 6, f"max {mx} (limit 6)")
        first_sub = lines[0]["start"]
        add("subtitle on first frame", first_sub <= 0.35, f"first line at {first_sub:.2f}s")
        fast = [l for l in lines if (l["end"] - l["start"]) < 0.35]
        add("readable line durations", len(fast) <= max(1, len(lines) // 10), f"{len(fast)} lines shorter than 0.35s")
    size_mb = mp4.stat().st_size / 1e6
    add("file size", size_mb < 287, f"{size_mb:.1f} MB")
    return {"passed": all(c["ok"] for c in checks), "lufs": lufs, "checks": checks}


def make_cover_and_sheet(mp4: Path, out_dir: Path, total: float, hook_t: float = 0.8) -> dict:
    cover = out_dir / "cover.jpg"
    sheet = out_dir / "contact_sheet.jpg"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{hook_t:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(cover)])
    n = 8
    rate = n / max(total, 1)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(mp4), "-vf",
         f"fps={rate:.4f},scale=270:480,tile=4x2:padding=6:margin=6:color=0x111111", "-frames:v", "1", "-q:v", "3", str(sheet)])
    return {"cover": str(cover), "contact_sheet": str(sheet)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mp4", type=Path)
    ap.add_argument("--platform", default="universal")
    args = ap.parse_args()
    rep = check(args.mp4, platform=args.platform, preview=False)
    for c in rep["checks"]:
        print(f"{'✔' if c['ok'] else '✖'} {c['name']}: {c['detail']}")
    print(json.dumps({"passed": rep["passed"]}))
    sys.exit(0 if rep["passed"] else 1)


if __name__ == "__main__":
    main()
