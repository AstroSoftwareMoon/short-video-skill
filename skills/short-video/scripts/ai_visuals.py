#!/usr/bin/env python3
"""AI-generated scene visuals (the "little 3D characters explain it" look).

Background type in a spec scene:
  {"type": "ai-image", "prompt": "{luna} watches steam rise from the sea", "motion": "zoom-in"}

`{name}` placeholders are replaced with the character bible in spec["characters"],
so the same character looks the same in every scene. A style suffix from
spec["visual_style"] (see STYLES) is appended to every prompt.

Providers (spec["image_provider"] or --provider):
  openai   gpt-image-1        needs OPENAI_API_KEY
  google   Gemini image model needs GEMINI_API_KEY (or GOOGLE_API_KEY)
Images are cached in <spec dir>/generated/ by prompt hash: re-renders cost nothing.

  python3 ai_visuals.py video.json            # pre-generate every ai-image scene
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from common import SkillError, load_json

STYLES = {
    "3d-cartoon": ("3D animated cartoon still, modern animated-feature look, cute expressive characters with big eyes, "
                   "soft global illumination, vibrant saturated colors, simple readable background, cinematic depth of field"),
    "flat-illustration": "flat vector illustration, bold shapes, soft gradients, friendly characters, clean minimal background",
    "claymation": "stop-motion claymation style, handmade plasticine characters and props, soft studio lighting",
    "anime": "anime key visual, clean line art, cel shading, expressive characters, bright sky colors",
    "realistic": "photorealistic, natural light, shallow depth of field, documentary feel",
    "whiteboard": "hand-drawn whiteboard explainer sketch, black marker lines with a few accent colors, white background",
}
COMPOSITION = ("vertical 9:16 composition, main subject in the upper two thirds, empty lower third for subtitles, "
               "no text, no letters, no captions, no logos, no watermark")


def build_prompt(spec: dict, prompt: str) -> str:
    chars = spec.get("characters", {})
    def sub(m: re.Match) -> str:
        return chars.get(m.group(1), m.group(0))
    body = re.sub(r"\{(\w+)\}", sub, prompt)
    style = STYLES.get(spec.get("visual_style", "3d-cartoon"), spec.get("visual_style", ""))
    return f"{body}. {style}. {COMPOSITION}."


def _post(url: str, payload: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        raise SkillError(f"Image API HTTP {exc.code}: {exc.read()[:500]!r}") from exc


def gen_openai(prompt: str) -> bytes:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise SkillError("OPENAI_API_KEY is not set")
    body = _post("https://api.openai.com/v1/images/generations",
                 {"model": os.environ.get("SHORT_VIDEO_OPENAI_IMAGE_MODEL", "gpt-image-1"), "prompt": prompt,
                  "size": "1024x1536", "n": 1},
                 {"Authorization": f"Bearer {key}"})
    return base64.b64decode(body["data"][0]["b64_json"])


def gen_google(prompt: str) -> bytes:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise SkillError("GEMINI_API_KEY is not set")
    model = os.environ.get("SHORT_VIDEO_GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
    body = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                 {"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}},
                 {"x-goog-api-key": key})
    for cand in body.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            data = part.get("inlineData") or part.get("inline_data")
            if data and data.get("data"):
                return base64.b64decode(data["data"])
    raise SkillError(f"Gemini returned no image: {json.dumps(body)[:400]}")


PROVIDERS = {"openai": gen_openai, "google": gen_google}


def generate(spec: dict, prompt: str, out_dir: Path, provider: str | None = None) -> Path:
    provider = provider or spec.get("image_provider", "openai")
    if provider not in PROVIDERS:
        raise SkillError(f"Unknown image_provider '{provider}' ({', '.join(PROVIDERS)})")
    full = build_prompt(spec, prompt)
    h = hashlib.sha1(f"{provider}|{full}".encode()).hexdigest()[:16]
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{provider}-{h}.png"
    if path.exists():
        return path
    path.write_bytes(PROVIDERS[provider](full))
    (out_dir / f"{provider}-{h}.txt").write_text(full, encoding="utf-8")
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", type=Path)
    ap.add_argument("--provider", choices=list(PROVIDERS))
    ap.add_argument("--print-prompts", action="store_true", help="only print the final prompts")
    args = ap.parse_args()
    spec = load_json(args.spec)
    for i, sc in enumerate(spec.get("scenes", [])):
        bg = sc.get("background") or {}
        if bg.get("type") != "ai-image":
            continue
        if args.print_prompts:
            print(f"[scene {i + 1}] {build_prompt(spec, bg['prompt'])}\n")
            continue
        p = generate(spec, bg["prompt"], args.spec.resolve().parent / "generated", args.provider)
        print(f"scene {i + 1}: {p}")


if __name__ == "__main__":
    try:
        main()
    except SkillError as e:
        sys.exit(f"error: {e}")
