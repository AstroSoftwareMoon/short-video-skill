#!/usr/bin/env python3
"""Lint a video spec BEFORE rendering: hook, pacing, sentence length,
platform limits, caption and hashtags.

  python3 validate_script.py video.json            # human report
  python3 validate_script.py video.json --json     # machine report
Exit code 1 if there is any error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from common import load_json, load_preset, lang_base
from text_tools import sentences, spoken_words

ROLES = {"hook", "body", "proof", "twist", "payoff", "cta", "loop"}
DEFAULT_PACING = {"wpm": 140, "min_wpm": 130, "max_wpm": 150}
# Phrases that sound like reading, not talking (cheap heuristic, ES + EN).
WRITTEN_STYLE = [r"\bcabe destacar\b", r"\ben conclusión\b", r"\bpor consiguiente\b", r"\bcuyo\b",
                 r"\bfurthermore\b", r"\bmoreover\b", r"\bin conclusion\b", r"\bwhereas\b", r"\bthus\b"]
FORBIDDEN_KEYS = {"upload", "publish", "post", "schedule", "auto_post", "autopublish", "access_token"}


def pacing_of(spec: dict) -> dict:
    return {**DEFAULT_PACING, **spec.get("pacing", {})}


def validate(spec: dict) -> dict:
    issues: list[dict] = []

    def add(level: str, code: str, msg: str) -> None:
        issues.append({"level": level, "code": code, "msg": msg})

    platforms = load_preset("platforms")
    styles = load_preset("styles")
    lang = spec.get("language", "")
    if not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", lang or ""):
        add("error", "language", "Set `language` as a BCP-47 tag, e.g. es-ES, es-MX, en-US, pt-BR.")
        lang = lang or "en"
    plat_key = spec.get("platform", "universal")
    if plat_key not in platforms or plat_key.startswith("_"):
        add("error", "platform", f"Unknown platform '{plat_key}'. Use: universal, tiktok, reels, shorts.")
        plat_key = "universal"
    plat = platforms[plat_key]
    if spec.get("style", "bold-pop") not in styles:
        add("error", "style", f"Unknown style '{spec.get('style')}'. Use: {', '.join(styles)}.")

    bad = FORBIDDEN_KEYS & {k.lower() for k in spec}
    if bad:
        add("error", "no-upload", f"Spec contains {sorted(bad)}. This skill never uploads or publishes: remove them.")

    scenes = spec.get("scenes") or []
    if len(scenes) < 2:
        add("error", "scenes", "Need at least 2 scenes (hook + body/cta).")
    pace = pacing_of(spec)
    wps = pace["wpm"] / 60.0
    total_words = 0.0
    for i, sc in enumerate(scenes):
        text = (sc.get("text") or "").strip()
        tag = f"scene {i + 1}"
        if not text:
            add("error", "empty", f"{tag}: empty `text`.")
            continue
        role = sc.get("role", "hook" if i == 0 else "body")
        if role not in ROLES:
            add("warn", "role", f"{tag}: unusual role '{role}' (use {', '.join(sorted(ROLES))}).")
        w = spoken_words(text, lang)
        total_words += w
        for s in sentences(text):
            sw = spoken_words(s, lang)
            if sw > 16:
                add("warn", "long-sentence", f"{tag}: sentence of {sw:.0f} words. Split it — it is meant to be heard: “{s[:60]}…”")
        for pat in WRITTEN_STYLE:
            if re.search(pat, text, re.I):
                add("warn", "written-style", f"{tag}: '{re.search(pat, text, re.I).group(0)}' sounds written, not spoken.")
        if re.search(r"https?://|www\.", text):
            add("warn", "url", f"{tag}: URLs are unreadable when spoken. Say 'link in bio' or similar.")
        if re.search(r"#\w", text):
            add("warn", "hashtag-in-voice", f"{tag}: hashtags belong in the caption, not the voice-over.")
        if sc.get("title") and len(sc["title"]) > 32:
            add("warn", "title-long", f"{tag}: on-screen title has {len(sc['title'])} chars (keep ≤ 32).")

    if scenes:
        hook = (scenes[0].get("text") or "").strip()
        first = sentences(hook)[0] if hook else ""
        hw = spoken_words(first, lang)
        hook_secs = hw / wps
        if scenes[0].get("role", "hook") != "hook":
            add("warn", "hook-role", "First scene should have role 'hook'.")
        if hook_secs > 2.6:
            add("error" if hook_secs > 3.6 else "warn", "hook-length",
                f"Hook first sentence ≈ {hook_secs:.1f}s ({hw:.0f} words). It must land within 2 s: ≤ 6 words.")
        if re.match(r"^(hola|hello|hi|hey|bienvenid|welcome|en este video|in this video|today|hoy)\b", normalize_first(hook), re.I):
            add("warn", "hook-greeting", "Hook starts with a greeting/intro. Open with the payoff, a question or a bold claim.")
        last = scenes[-1]
        if last.get("role") not in ("cta", "loop"):
            add("info", "cta", "Last scene has no role 'cta' or 'loop'. A short CTA or a loop back to the hook boosts retention.")

    est = total_words / wps if wps else 0
    lo, hi = plat["recommended_seconds"]
    if est > plat["max_seconds"]:
        add("error", "too-long", f"Estimated {est:.0f}s exceeds {plat['label']} max {plat['max_seconds']}s.")
    elif est > hi:
        add("warn", "long", f"Estimated {est:.0f}s; sweet spot for {plat['label']} is {lo}-{hi}s.")
    elif est < 8:
        add("warn", "short", f"Estimated {est:.0f}s; under 8 s rarely tells a story.")
    if not (110 <= pace["wpm"] <= 180):
        add("warn", "wpm", f"pacing.wpm={pace['wpm']} is outside 110-180; spoken short-form sits at 130-150.")

    caption = spec.get("caption", "")
    tags = spec.get("hashtags") or []
    if not caption:
        add("error", "caption", "Write a proposed `caption` (description) for the post.")
    n_lo, n_hi = plat.get("hashtags", [3, 5])
    if not (n_lo <= len(tags) <= n_hi):
        add("error", "hashtags", f"Use {n_lo}-{n_hi} hashtags (got {len(tags)}).")
    for t in tags:
        if not re.fullmatch(r"#[^\s#]{2,40}", t):
            add("error", "hashtag-format", f"Bad hashtag '{t}' (must start with #, no spaces).")
    full = (caption + " " + " ".join(tags)).strip()
    if len(full) > plat["caption_max_chars"]:
        add("error", "caption-length", f"Caption+hashtags {len(full)} chars > {plat['caption_max_chars']}.")
    if spec.get("youtube_title") and len(spec["youtube_title"]) > plat.get("title_max_chars", 100):
        add("warn", "yt-title", "youtube_title longer than 100 chars.")

    voice = spec.get("voice", {})
    vname = str(voice.get("voice", ""))
    m = re.match(r"^([a-z]{2,3})-[A-Z]{2}-", vname)
    if m and m.group(1) != lang_base(lang) and "Multilingual" not in vname:
        add("error", "voice-language", f"Voice '{vname}' does not match language '{lang}'.")
    if voice.get("engine") == "espeak":
        add("info", "espeak", "espeak-ng is robotic: fine for drafts/CI, use edge/elevenlabs/openai for delivery.")

    stats = {"language": lang, "platform": plat_key, "scenes": len(scenes),
             "spoken_words": round(total_words, 1), "target_wpm": pace["wpm"],
             "estimated_seconds": round(est, 1)}
    return {"ok": not any(i["level"] == "error" for i in issues), "stats": stats, "issues": issues}


def normalize_first(text: str) -> str:
    return re.sub(r"^[¿¡\"'«“\s]+", "", text.lower())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = validate(load_json(args.spec))
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        s = rep["stats"]
        print(f"{'OK ' if rep['ok'] else 'FAIL'}  {s['language']} · {s['platform']} · {s['scenes']} scenes · "
              f"{s['spoken_words']} words · ≈{s['estimated_seconds']}s @ {s['target_wpm']} wpm")
        icon = {"error": "✖", "warn": "▲", "info": "•"}
        for i in rep["issues"]:
            print(f"  {icon[i['level']]} [{i['code']}] {i['msg']}")
    sys.exit(0 if rep["ok"] else 1)


if __name__ == "__main__":
    main()
