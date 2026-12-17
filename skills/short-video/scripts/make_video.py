#!/usr/bin/env python3
"""Render a vertical short (1080x1920, 30 fps, H.264/AAC) from a JSON spec.

  python3 make_video.py video.json                    # full render -> ./out/<slug>/
  python3 make_video.py video.json --preview          # fast 540x960 draft
  python3 make_video.py specs/*.json --out renders    # batch (e.g. one spec per language)
  python3 make_video.py video.json --dry-run          # validate + voice + timings, no video

Delivers: <slug>.mp4, script.md, caption.txt, subtitles.srt/.vtt/.ass, cover.jpg,
contact_sheet.jpg, report.json. It NEVER uploads or publishes anything.
"""
from __future__ import annotations

import argparse
import array
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from common import (FONTS_DIR, FPS, H, W, SkillError, ff_color, lang_base, load_json, load_preset,
                    require_binary, run, slugify, ts_human)
from subtitles import build_ass, build_srt, build_vtt, layout, calibrate_ratio
from text_tools import align_to_script, spoken_words, tokenize
import tts as ttsmod
from validate_script import pacing_of, validate
import qa_check

LATIN_MAX = 0x024F


# ----------------------------------------------------------------------------- fonts

def needs_fallback_font(text: str, font_file: str) -> bool:
    extra = {"Anton-Regular.ttf": range(0x0400, 0x0530)}.get(font_file, range(0))
    for ch in text:
        o = ord(ch)
        if ch.isalpha() and o > LATIN_MAX and o not in extra and not (0x1E00 <= o <= 0x1EFF):
            return True
    return False


def fc_font(lang: str) -> tuple[str, Path | None]:
    if not shutil.which("fc-match"):
        return "Noto Sans", None
    out = subprocess.run(["fc-match", f":lang={lang_base(lang)}:weight=bold", "family", "file", "-f", "%{family[0]}|%{file}"],
                         capture_output=True, text=True).stdout.strip()
    fam, _, path = out.partition("|")
    return fam or "Noto Sans", Path(path) if path else None


def resolve_fonts(style: dict, all_text: str, lang: str) -> dict:
    if needs_fallback_font(all_text, style["font_file"]) or needs_fallback_font(all_text, style["title_font_file"]):
        fam, path = fc_font(lang)
        return {"font": fam, "font_path": path, "title_font": fam, "title_font_path": path, "bold": -1, "fallback": True}
    return {"font": style["font"], "font_path": FONTS_DIR / style["font_file"], "title_font": style["title_font"],
            "title_font_path": FONTS_DIR / style["title_font_file"], "bold": 0, "fallback": False}


# ----------------------------------------------------------------------------- voice

def synth_all(spec: dict, work: Path, log) -> tuple[list[dict], dict]:
    lang = spec["language"]
    voice = dict(spec.get("voice") or {"engine": "edge"})
    pace = pacing_of(spec)
    scenes = spec["scenes"]
    results = []
    if voice.get("engine") == "file":
        return synth_from_file(spec, voice, work, log)
    for i, sc in enumerate(scenes):
        wav = work / f"voice_{i:02d}.wav"
        log(f"  voice {i + 1}/{len(scenes)} [{voice.get('engine', 'edge')}] {sc['text'][:50]}")
        dur, marks = ttsmod.synthesize(sc.get("say") or sc["text"], voice, lang, wav)
        results.append({"wav": wav, "dur": dur, "marks": marks})
    words = sum(spoken_words(sc["text"], lang) for sc in scenes)
    speech = sum(r["dur"] for r in results)
    wpm = words / (speech / 60) if speech else 0
    info = {"raw_wpm": round(wpm, 1), "tempo": 1.0}
    if pace.get("auto_tempo", True) and wpm and not (pace["min_wpm"] <= wpm <= pace["max_wpm"]):
        factor = max(0.8, min(1.25, pace["wpm"] / wpm))
        log(f"  pacing: {wpm:.0f} wpm -> target {pace['wpm']} (atempo x{factor:.3f})")
        for r in results:
            tmp = r["wav"].with_suffix(".tmp.wav")
            ttsmod.to_wav(r["wav"], tmp, tempo=factor)
            tmp.replace(r["wav"])
            r["dur"] = ttsmod.wav_duration(r["wav"])
            r["marks"] = [(w, s / factor, e / factor) for w, s, e in r["marks"]]
        info["tempo"] = round(factor, 3)
    if spec.get("align") == "whisper":
        for r in results:
            try:
                r["marks"] = ttsmod.whisper_marks(r["wav"], lang)
            except Exception as exc:  # optional dependency
                log(f"  whisper alignment unavailable ({exc}); using engine/estimated timings")
                break
    return results, info


def synth_from_file(spec: dict, voice: dict, work: Path, log) -> tuple[list[dict], dict]:
    """User recorded the voice-over: split it into scenes by aligning the script."""
    src = Path(voice["path"]).expanduser()
    wav = work / "voice_file.wav"
    ttsmod.to_wav(src, wav)
    lead, dur = ttsmod.trim_silence(wav)
    lang = spec["language"]
    all_tokens, owners = [], []
    for i, sc in enumerate(spec["scenes"]):
        toks = tokenize(sc["text"], lang)
        all_tokens += toks; owners += [i] * len(toks)
    marks = []
    try:
        marks = ttsmod.whisper_marks(wav, lang)
        log("  aligned recorded voice with faster-whisper")
    except Exception:
        log("  recorded voice: timings estimated from syllables (install faster-whisper for exact sync)")
    times = align_to_script(all_tokens, marks, 0.0, dur)
    results = []
    pcm = ttsmod.read_pcm(wav)
    n = len(spec["scenes"])
    bounds = []
    for i in range(n):
        idx = [k for k, o in enumerate(owners) if o == i]
        bounds.append((times[idx[0]][0], times[idx[-1]][1]))
    for i in range(n):
        s = 0.0 if i == 0 else (bounds[i - 1][1] + bounds[i][0]) / 2
        e = dur if i == n - 1 else (bounds[i][1] + bounds[i + 1][0]) / 2
        part = work / f"voice_{i:02d}.wav"
        ttsmod.write_pcm(part, pcm[int(s * ttsmod.SR):int(e * ttsmod.SR)])
        idx = [k for k, o in enumerate(owners) if o == i]
        rel = [(all_tokens[k], times[k][0] - s, times[k][1] - s) for k in idx]
        results.append({"wav": part, "dur": e - s, "marks": rel, "exact": True})
    return results, {"raw_wpm": None, "tempo": 1.0, "recorded": str(src)}


def build_timeline(spec: dict, voices: list[dict], gap: float) -> tuple[list[dict], float]:
    lang = spec["language"]
    timeline, cursor = [], 0.0
    for i, (sc, v) in enumerate(zip(spec["scenes"], voices)):
        toks = tokenize(sc["text"], lang)
        rel = v["marks"]
        if v.get("exact"):
            times = [(s, e) for _, s, e in rel]
        else:
            times = align_to_script(toks, rel, 0.0, v["dur"])
        words = [{"text": t, "start": cursor + s, "end": cursor + e} for t, (s, e) in zip(toks, times)]
        timeline.append({"index": i, "role": sc.get("role", "hook" if i == 0 else "body"), "text": sc["text"],
                         "title": sc.get("title", ""), "start": cursor, "voice_end": cursor + v["dur"],
                         "words": words, "spec": sc})
        cursor += v["dur"] + (gap if i < len(voices) - 1 else 0)
    # end of the hook's first sentence (what must land within ~2 s)
    first = timeline[0]["words"]
    hook_end = first[-1]["end"] if first else 0.0
    for w in first:
        if w["text"].rstrip("\"'»”’)]")[-1:] in ".!?…。！？":
            hook_end = w["end"]; break
    timeline[0]["hook_end"] = hook_end
    tail = float(spec.get("pacing", {}).get("tail", 0.45))
    total = cursor + tail
    for i, sc in enumerate(timeline):
        sc["end"] = timeline[i + 1]["start"] if i + 1 < len(timeline) else total
    return timeline, total


def write_voice_track(voices: list[dict], timeline: list[dict], total: float, out: Path) -> None:
    track = array.array("h", bytes(2 * int(total * ttsmod.SR + 1)))
    for v, sc in zip(voices, timeline):
        pcm = ttsmod.read_pcm(v["wav"])
        off = int(sc["start"] * ttsmod.SR)
        end = min(len(track), off + len(pcm))
        track[off:end] = pcm[:end - off]
    ttsmod.write_pcm(out, track)


# ----------------------------------------------------------------------------- visuals

def bg_for_scene(spec: dict, style: dict, i: int) -> tuple[dict, bool]:
    sc = spec["scenes"][i]
    if sc.get("background"):
        return sc["background"], False
    g = spec.get("background")
    if g:
        return g, g.get("type") == "video"
    pal = style["palette"]
    return {"type": "gradient", "colors": pal[i % len(pal)]}, False


def bg_input(bg: dict, dur: float, offset: float, i: int, base_dir: Path, *, spec: dict | None = None,
             work: Path | None = None, scene: dict | None = None) -> tuple[list[str], str]:
    t = bg.get("type", "gradient")
    if t == "cartoon":  # offline 2D animation with characters, lip-synced to this scene's words
        import cartoon
        words = [(w["start"] - scene["start"], w["end"] - scene["start"]) for w in scene["words"]] if scene else []
        clip = cartoon.render_clip(bg, dur, work / f"cartoon_{i:02d}.mp4", words=words,
                                   defaults=(spec or {}).get("cartoon", {}), seed=i + 1)
        bg = {"type": "video", "path": str(clip), "darken": bg.get("darken", 0.0)}
        t, offset = "video", 0.0
    elif t == "ai-image":  # AI still (3D cartoon characters etc.), animated with Ken Burns
        import ai_visuals
        img = ai_visuals.generate(spec or {}, bg["prompt"], base_dir / "generated")
        bg = {**bg, "type": "image", "path": str(img), "darken": bg.get("darken", 0.12)}
        t = "image"
    tail = f"trim=duration={dur:.3f},setpts=PTS-STARTPTS,fps={FPS},format=yuv420p,setsar=1"
    cover = (f"scale=w='if(gt(a,{W}/{H}),-2,{{w}})':h='if(gt(a,{W}/{H}),{{h}},-2)'")
    dark = bg.get("darken", 0.0 if t in ("gradient", "color") else 0.3)
    post = f",drawbox=c=black@{dark:.2f}:t=fill" if dark else ""
    if bg.get("blur"):
        post = f",gblur=sigma={float(bg['blur'])}" + post
    if t == "color":
        return ["-f", "lavfi", "-i", f"color=c={ff_color(bg.get('color', '#111111'))}:s={W}x{H}:r={FPS}:d={dur:.3f}"], tail + post
    if t == "gradient":
        cols = bg.get("colors") or ["#111827", "#4F46E5"]
        cs = ":".join(f"c{k}={ff_color(c)}" for k, c in enumerate(cols[:8]))
        speed = bg.get("speed", 0.015)
        src = (f"gradients=s={W}x{H}:r={FPS}:d={dur:.3f}:{cs}:n={len(cols[:8])}:speed={speed}"
               f":x0=0:y0=0:x1={W}:y1={H}:seed={bg.get('seed', 7 + i)}")
        return ["-f", "lavfi", "-i", src], "noise=alls=2:allf=t," + tail + post
    path = Path(bg["path"]).expanduser()
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    if not path.exists():
        raise SkillError(f"Background not found: {path}")
    if t == "image":
        motion = bg.get("motion", "zoom-in")
        args = ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(path)]
        big_w, big_h = int(W * 1.18) // 2 * 2, int(H * 1.18) // 2 * 2
        if motion == "zoom-in" or motion == "zoom-out":
            z = f"(1+0.12*t/{dur:.3f})" if motion == "zoom-in" else f"(1.12-0.12*t/{dur:.3f})"
            chain = (cover.format(w=W, h=H) + f",scale=w='trunc({W}*{z}/2)*2':h=-2:eval=frame,"
                     f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2")
        else:
            xs = {"pan-left": f"(iw-{W})*(1-t/{dur:.3f})", "pan-right": f"(iw-{W})*t/{dur:.3f}"}.get(motion, f"(iw-{W})/2")
            ys = {"pan-up": f"(ih-{H})*(1-t/{dur:.3f})", "pan-down": f"(ih-{H})*t/{dur:.3f}"}.get(motion, f"(ih-{H})/2")
            chain = cover.format(w=big_w, h=big_h) + f",crop={W}:{H}:x='{xs}':y='{ys}'"
        return args, chain + "," + tail + post
    if t == "video":
        start = float(bg.get("start", 0.0)) + offset
        args = ["-stream_loop", "-1", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(path)]
        chain = cover.format(w=W, h=H) + f",crop={W}:{H}"
        return args, chain + "," + tail + post
    raise SkillError(f"Unknown background type '{t}' (color, gradient, image, video)")


def render_sticker(value: str, out: Path, base_dir: Path, size: int) -> Path | None:
    p = Path(value).expanduser()
    if not p.is_absolute():
        p = base_dir / p
    if p.suffix.lower() in (".png", ".webp", ".jpg", ".jpeg") and p.exists():
        return p
    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
    except ImportError:
        return None
    emoji_font = None
    for cand in ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", "/System/Library/Fonts/Apple Color Emoji.ttc",
                 "C:/Windows/Fonts/seguiemj.ttf"]:
        if Path(cand).exists():
            emoji_font = cand; break
    if not emoji_font:
        return None
    try:
        font = ImageFont.truetype(emoji_font, 109 if "Noto" in emoji_font else 160)
        im = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), value, font=font, embedded_color=True)
        bbox = im.getbbox()
        if not bbox:
            return None
        im = im.crop(bbox)
        ratio = size / max(im.size)
        im = im.resize((int(im.width * ratio), int(im.height * ratio)), Image.LANCZOS)
        im.save(out)
        return out
    except Exception:
        return None


# ----------------------------------------------------------------------------- render

def render(spec_path: Path, out_root: Path, *, preview: bool = False, dry_run: bool = False, force: bool = False,
           keep: bool = False, debug_safe: bool = False, engine: str | None = None, log=print) -> dict:
    t0 = time.time()
    require_binary("ffmpeg", "Install ffmpeg >= 5 (apt/brew/winget install ffmpeg).")
    spec = load_json(spec_path)
    if engine:  # e.g. --engine espeak for offline drafts / CI
        spec["voice"] = {"engine": engine}
    base_dir = spec_path.resolve().parent
    rep = validate(spec)
    for i in rep["issues"]:
        log(f"  {i['level'].upper():5} [{i['code']}] {i['msg']}")
    if not rep["ok"] and not force:
        raise SkillError("Spec has errors (see above). Fix them or pass --force.")

    styles, platforms = load_preset("styles"), load_preset("platforms")
    style = dict(styles[spec.get("style", "bold-pop")])
    style.update(spec.get("style_overrides", {}))
    plat_key = spec.get("platform", "universal")
    plat = platforms[plat_key]
    safe = plat["safe"]
    sub_cfg = spec.get("subtitles", {})
    lang = spec["language"]
    slug = spec.get("slug") or slugify(spec.get("title") or spec["scenes"][0]["text"])
    out_dir = out_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=f"sv-{slug}-"))
    log(f"▶ {slug}  ({lang}, {plat['label']}, style {spec.get('style', 'bold-pop')})")

    voices, vinfo = synth_all(spec, work, log)
    gap = float(pacing_of(spec).get("gap", 0.12))
    timeline, total = build_timeline(spec, voices, gap)
    voice_wav = work / "voice.wav"
    write_voice_track(voices, timeline, total, voice_wav)
    words = sum(spoken_words(s["text"], lang) for s in timeline)
    speech = sum(v["dur"] for v in voices)
    final_wpm = words / (speech / 60) if speech else 0

    fonts = resolve_fonts(style, " ".join(s["text"] + " " + s["title"] for s in timeline), lang)
    lines = layout(timeline, lang=lang, style=style, sub_cfg=sub_cfg, safe=safe, font_path=fonts["font_path"])
    ass = build_ass(lines, timeline, style=style, sub_cfg=sub_cfg, safe=safe, font_name=fonts["font"],
                    title_font_name=fonts["title_font"], bold_flag=fonts["bold"],
                    size_ratio=calibrate_ratio(fonts["font"], fonts["font_path"], FONTS_DIR, work),
                    title_ratio=calibrate_ratio(fonts["title_font"], fonts["title_font_path"], FONTS_DIR, work))
    (out_dir / "subtitles.ass").write_text(ass, encoding="utf-8")
    (out_dir / "subtitles.srt").write_text(build_srt(lines), encoding="utf-8")
    (out_dir / "subtitles.vtt").write_text(build_vtt(lines), encoding="utf-8")

    mp4 = out_dir / f"{slug}.mp4"
    if not dry_run:
        log(f"  rendering {total:.1f}s video{' (preview)' if preview else ''} …")
        audio = mix_audio(spec, style, timeline, total, voice_wav, work, base_dir, log)
        cmd = ffmpeg_command(spec, style, plat, timeline, total, audio, out_dir / "subtitles.ass", work,
                             base_dir, mp4, preview=preview, debug_safe=debug_safe)
        (work / "ffmpeg_cmd.txt").write_text(" ".join(cmd))
        run(cmd)
        qa_check.make_cover_and_sheet(mp4, out_dir, total, hook_t=min(0.9, timeline[0]["voice_end"] * 0.6))
    qa = qa_check.check(mp4, platform=plat_key, timeline=timeline, lines=lines, preview=preview) if not dry_run else {}

    report = {
        "file": str(mp4) if not dry_run else None, "slug": slug, "language": lang, "platform": plat_key,
        "style": spec.get("style", "bold-pop"), "duration_s": round(total, 2), "spoken_words": round(words, 1),
        "wpm": round(final_wpm, 1), "voice": {**{k: v for k, v in (spec.get("voice") or {}).items() if "key" not in k.lower()}, **vinfo},
        "font": fonts["font"], "font_fallback": fonts["fallback"], "subtitle_lines": len(lines),
        "max_words_per_line": max((len(l["words"]) for l in lines), default=0),
        "hook_ends_at_s": round(timeline[0]["hook_end"], 2), "validation": rep, "qa": qa,
        "render_seconds": round(time.time() - t0, 1), "uploaded": False,
    }
    write_deliverables(spec, timeline, report, out_dir)
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    if keep:
        report["work_dir"] = str(work)
    else:
        shutil.rmtree(work, ignore_errors=True)
    log(f"✔ {out_dir}  ({total:.1f}s, {final_wpm:.0f} wpm, {len(lines)} subtitle lines, {report['render_seconds']}s)")
    return report


def mix_audio(spec, style, timeline, total, voice_wav, work, base_dir, log) -> Path:
    """Voice + ducked music + whooshes, then two-pass loudnorm to -14 LUFS / -1.5 dBTP."""
    inputs, fc, a_mix = ["-i", str(voice_wav)], [], []
    n_in = 1
    music = spec.get("music")
    if music and music.get("path"):
        mp = Path(music["path"]).expanduser()
        mp = mp if mp.is_absolute() else (base_dir / mp)
        if not mp.exists():
            raise SkillError(f"Music not found: {mp}")
        inputs += ["-stream_loop", "-1", "-i", str(mp)]
        vol = float(music.get("volume", 0.18))
        fc.append("[0:a]asplit=2[vo][vsc]")
        fc.append(f"[1:a]aresample=48000,aformat=channel_layouts=mono,atrim=0:{total:.3f},volume={vol},afade=t=in:d=0.4,"
                  f"afade=t=out:st={max(0, total - 1.2):.3f}:d=1.2[mus]")
        fc.append("[mus][vsc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350[duck]")
        a_mix += ["[vo]", "[duck]"]
        n_in += 1
    else:
        fc.append("[0:a]anull[vo]")
        a_mix.append("[vo]")
    cuts = [sc["start"] for sc in timeline[1:]]
    if spec.get("sfx", style.get("sfx")) and cuts:
        inputs += ["-f", "lavfi", "-t", "0.45", "-i", "anoisesrc=c=pink:r=48000:a=0.6"]
        fc.append(f"[{n_in}:a]highpass=f=500,lowpass=f=5000,afade=t=in:d=0.18:curve=exp,"
                  f"afade=t=out:st=0.18:d=0.27,volume=0.22,asplit={len(cuts)}" + "".join(f"[w{k}]" for k in range(len(cuts))))
        for k, c in enumerate(cuts):
            d = max(0, int((c - 0.22) * 1000))
            fc.append(f"[w{k}]adelay={d}|{d}[wd{k}]")
            a_mix.append(f"[wd{k}]")
        n_in += 1
    fc.append(f"{''.join(a_mix)}amix=inputs={len(a_mix)}:normalize=0:duration=first,apad,atrim=0:{total:.3f}[mix]")
    mix = work / "mix.wav"
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[mix]",
         "-ar", "48000", "-ac", "2", str(mix)])
    target = "I=-14:TP=-1.5:LRA=11"
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mix), "-af",
                            f"loudnorm={target}:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    final = work / "audio_final.wav"
    try:
        m = json.loads(probe.stderr[probe.stderr.rindex("{"):probe.stderr.rindex("}") + 1])
        af = (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
              f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    except (ValueError, KeyError):
        log("  loudnorm measurement failed; using single-pass normalization")
        af = f"loudnorm={target}"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(mix), "-af", af + ",aresample=48000", "-ar", "48000", str(final)])
    return final


def ffmpeg_command(spec, style, plat, timeline, total, audio_wav, ass_path, work, base_dir, mp4, *, preview, debug_safe):
    inputs: list[str] = []
    fc: list[str] = []
    n_in = 0
    bg_labels = []
    for i, sc in enumerate(timeline):
        dur = sc["end"] - sc["start"]
        bg, continuous = bg_for_scene(spec, style, i)
        args, chain = bg_input(bg, dur, sc["start"] if continuous else 0.0, i, base_dir, spec=spec, work=work, scene=sc)
        inputs += args
        fc.append(f"[{n_in}:v]{chain}[bg{i}]")
        bg_labels.append(f"[bg{i}]")
        n_in += 1
    fc.append(f"{''.join(bg_labels)}concat=n={len(bg_labels)}:v=1:a=0[base0]")
    cur = "base0"

    # Stickers (emoji or PNG) per scene, gently floating.
    st_size = int(spec.get("sticker_size", 300))
    st_y = int(spec.get("sticker_y", 640))
    for i, sc in enumerate(timeline):
        val = sc["spec"].get("sticker")
        if not val:
            continue
        png = render_sticker(val, work / f"sticker_{i}.png", base_dir, st_size)
        if not png:
            continue
        dur = sc["end"] - sc["start"]
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(png)]
        fc.append(f"[{n_in}:v]format=rgba,scale={st_size}:-1,fade=t=in:st=0:d=0.2:alpha=1,"
                  f"setpts=PTS-STARTPTS+{sc['start']:.3f}/TB[st{i}]")
        fc.append(f"[{cur}][st{i}]overlay=x=(W-w)/2:y='{st_y}-h/2+10*sin(2*PI*t/1.8)':eof_action=pass[v_st{i}]")
        cur = f"v_st{i}"
        n_in += 1

    if spec.get("progress_bar", style.get("progress_bar")):
        inputs += ["-f", "lavfi", "-i", f"color=c={ff_color(style['accent'])}:s={W}x10:r={FPS}:d={total:.3f}"]
        fc.append(f"[{cur}][{n_in}:v]overlay=x='-w+w*t/{total:.3f}':y={H - 10}:eval=frame:shortest=1[v_pb]")
        cur = "v_pb"
        n_in += 1

    fontsdir = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")
    assp = str(ass_path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    post = f"ass='{assp}':fontsdir='{fontsdir}'"
    if debug_safe:
        s = plat["safe"]
        post += (f",drawbox=x=0:y=0:w={W}:h={s['top']}:c=red@0.35:t=fill"
                 f",drawbox=x=0:y={H - s['bottom']}:w={W}:h={s['bottom']}:c=red@0.35:t=fill"
                 f",drawbox=x={W - s['right']}:y={s['top']}:w={s['right']}:h={H - s['top'] - s['bottom']}:c=orange@0.35:t=fill"
                 f",drawbox=x=0:y={s['top']}:w={s['left']}:h={H - s['top'] - s['bottom']}:c=orange@0.35:t=fill")
    if preview:
        post += ",scale=540:960"
    fc.append(f"[{cur}]{post},format=yuv420p[vout]")

    inputs += ["-i", str(audio_wav)]
    a_in = n_in

    enc = (["-c:v", "libx264", "-preset", "ultrafast", "-crf", "28"] if preview else
           ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-profile:v", "high", "-level", "4.1"])
    return ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", f"{a_in}:a",
            *enc, "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-t", f"{total:.3f}", "-movflags", "+faststart", str(mp4)]


# ----------------------------------------------------------------------------- deliverables

def write_deliverables(spec: dict, timeline: list[dict], report: dict, out_dir: Path) -> None:
    tags = " ".join(spec.get("hashtags", []))
    caption = spec.get("caption", "").strip()
    (out_dir / "caption.txt").write_text(f"{caption}\n\n{tags}\n", encoding="utf-8")
    rows = "\n".join(
        f"| {ts_human(s['start'])} | {s['role']} | {s['text'].replace('|', '/')} | {s['title'].replace('|', '/') or '—'} |"
        for s in timeline)
    qa = report.get("qa") or {}
    checks = "\n".join(f"- {'✅' if c['ok'] else '⚠️'} {c['name']}: {c['detail']}" for c in qa.get("checks", []))
    yt = f"\n**YouTube Shorts title:** {spec['youtube_title']}\n" if spec.get("youtube_title") else ""
    notes = f"\n## Adaptation notes\n\n{spec['notes']}\n" if spec.get("notes") else ""
    md = f"""# {spec.get('title') or report['slug']}

| | |
|---|---|
| Language | `{report['language']}` |
| Platform | {report['platform']} |
| Duration | {report['duration_s']} s |
| Pace | {report['wpm']} words/min |
| Hook lands at | {report['hook_ends_at_s']} s |
| Style | {report['style']} |

## Script (voice-over)

| Time | Beat | Voice-over | On-screen title |
|---|---|---|---|
{rows}

### Plain text

{chr(10).join(s['text'] for s in timeline)}

## Proposed description
{yt}
{caption}

{tags}
{notes}
## QA

{checks or '- (dry run: no video rendered)'}

---
> Delivered as a file only. This video has **not** been uploaded or published anywhere.
"""
    (out_dir / "script.md").write_text(md, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("specs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--preview", action="store_true", help="fast 540x960 draft")
    ap.add_argument("--dry-run", action="store_true", help="voice + timings + subtitles only")
    ap.add_argument("--force", action="store_true", help="render even if validation has errors")
    ap.add_argument("--keep-work", action="store_true", help="keep temp files (voice clips, ffmpeg command)")
    ap.add_argument("--debug-safezones", action="store_true", help="paint platform UI zones in red")
    ap.add_argument("--engine", help="override the TTS engine (e.g. espeak for offline drafts)")
    args = ap.parse_args()
    failed = 0
    for sp in args.specs:
        try:
            render(sp, args.out, preview=args.preview, dry_run=args.dry_run, force=args.force,
                   keep=args.keep_work, debug_safe=args.debug_safezones, engine=args.engine)
        except SkillError as e:
            failed += 1
            print(f"✖ {sp}: {e}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
