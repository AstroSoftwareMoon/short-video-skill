#!/usr/bin/env python3
"""Text-to-speech engines with word timings.

Every engine returns a 48 kHz mono 16-bit WAV plus, when the engine exposes
them, word timings. Engines:
  edge        Microsoft Edge neural voices (free, `pip install edge-tts`), word boundaries
  openai      OpenAI TTS (OPENAI_API_KEY), style `instructions` supported
  elevenlabs  ElevenLabs (ELEVENLABS_API_KEY), character-level timestamps
  piper       Local neural TTS (`pip install piper-tts` + a .onnx voice model)
  say         macOS built-in voices
  espeak      espeak-ng, fully offline (robotic: drafts, CI, no-network)
  file        Your own recorded voice-over (spec.voice.path), aligned to the script

CLI smoke test:
  python3 tts.py --engine edge --voice es-ES-AlvaroNeural --text "Hola" --out hola.wav
"""
from __future__ import annotations

import argparse
import array
import asyncio
import base64
import json
import os
import shutil
import sys
import urllib.request
import wave
from pathlib import Path

from common import SkillError, lang_base, load_preset, run

SR = 48000
Marks = list[tuple[str, float, float]]


def to_wav(src: Path, dst: Path, tempo: float = 1.0) -> None:
    af = ["-af", f"atempo={tempo:.4f}"] if abs(tempo - 1.0) > 1e-3 else []
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), *af, "-ac", "1", "-ar", str(SR),
         "-sample_fmt", "s16", str(dst)])


def read_pcm(path: Path) -> array.array:
    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != 2 or wf.getnchannels() != 1:
            raise SkillError(f"{path} must be mono 16-bit")
        data = array.array("h")
        data.frombytes(wf.readframes(wf.getnframes()))
    if sys.byteorder == "big":
        data.byteswap()
    return data


def write_pcm(path: Path, data: array.array) -> None:
    out = array.array("h", data)
    if sys.byteorder == "big":
        out.byteswap()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes(out.tobytes())


def trim_silence(path: Path, threshold_db: float = -42.0, pad: float = 0.03) -> tuple[float, float]:
    """Trim leading/trailing silence in place. Returns (lead_trimmed_s, new_duration_s)."""
    pcm = read_pcm(path)
    if not pcm:
        return 0.0, 0.0
    thr = int(32767 * 10 ** (threshold_db / 20))
    win = SR // 100  # 10 ms
    n = len(pcm)
    first, last = None, None
    for i in range(0, n, win):
        if max(map(abs, pcm[i:i + win])) > thr:
            first = i; break
    for i in range(n - (n % win or win), -1, -win):
        if max(map(abs, pcm[i:i + win]), default=0) > thr:
            last = min(n, i + win); break
    if first is None or last is None:
        return 0.0, n / SR
    p = int(pad * SR)
    a, b = max(0, first - p), min(n, last + p)
    write_pcm(path, pcm[a:b])
    return a / SR, (b - a) / SR


# --------------------------------------------------------------------------- engines

def _edge(text: str, voice: dict, lang: str, out: Path) -> Marks:
    try:
        import edge_tts  # type: ignore
    except ImportError as exc:
        raise SkillError("edge-tts not installed: pip install edge-tts") from exc
    name = voice.get("voice") or load_preset("voices")["edge"].get(lang, [None])[0]
    if not name:
        raise SkillError(f"No edge voice for {lang}. Set voice.voice (edge-tts --list-voices).")
    kwargs = {k: voice[k] for k in ("rate", "pitch", "volume") if k in voice}
    marks: Marks = []
    audio = bytearray()

    async def go() -> None:
        try:
            comm = edge_tts.Communicate(text, name, boundary="WordBoundary", **kwargs)
        except TypeError:  # edge-tts < 7 emits word boundaries by default
            comm = edge_tts.Communicate(text, name, **kwargs)
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                audio.extend(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                s = chunk["offset"] / 1e7
                marks.append((chunk["text"], s, s + chunk["duration"] / 1e7))

    asyncio.run(go())
    if not audio:
        raise SkillError("edge-tts returned no audio (network blocked? voice name wrong?)")
    mp3 = out.with_suffix(".mp3")
    mp3.write_bytes(bytes(audio))
    to_wav(mp3, out)
    mp3.unlink(missing_ok=True)
    return marks


def _http_json(url: str, payload: dict, headers: dict) -> bytes:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:  # type: ignore[attr-defined]
        raise SkillError(f"TTS HTTP {exc.code}: {exc.read()[:400]!r}") from exc


def _openai(text: str, voice: dict, lang: str, out: Path) -> Marks:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise SkillError("OPENAI_API_KEY is not set")
    payload = {"model": voice.get("model", "gpt-4o-mini-tts"), "voice": voice.get("voice", "coral"),
               "input": text, "response_format": "wav"}
    if voice.get("instructions"):
        payload["instructions"] = voice["instructions"]
    if voice.get("speed"):
        payload["speed"] = voice["speed"]
    raw = out.with_suffix(".src.wav")
    raw.write_bytes(_http_json("https://api.openai.com/v1/audio/speech", payload, {"Authorization": f"Bearer {key}"}))
    to_wav(raw, out); raw.unlink(missing_ok=True)
    return []


def _elevenlabs(text: str, voice: dict, lang: str, out: Path) -> Marks:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise SkillError("ELEVENLABS_API_KEY is not set")
    vid = voice.get("voice_id") or voice.get("voice")
    if not vid:
        raise SkillError("ElevenLabs needs voice.voice_id")
    payload = {"text": text, "model_id": voice.get("model", "eleven_multilingual_v2"),
               "voice_settings": voice.get("voice_settings", {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3})}
    if voice.get("language_code"):
        payload["language_code"] = voice["language_code"]
    body = json.loads(_http_json(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128",
                                 payload, {"xi-api-key": key}))
    mp3 = out.with_suffix(".mp3")
    mp3.write_bytes(base64.b64decode(body["audio_base64"]))
    to_wav(mp3, out); mp3.unlink(missing_ok=True)
    al = body.get("alignment") or body.get("normalized_alignment") or {}
    marks: Marks = []
    word, ws, we = "", None, 0.0
    for ch, s, e in zip(al.get("characters", []), al.get("character_start_times_seconds", []),
                        al.get("character_end_times_seconds", [])):
        if ch.isspace():
            if word:
                marks.append((word, ws, we))
            word, ws = "", None
            continue
        if ws is None:
            ws = s
        word += ch; we = e
    if word:
        marks.append((word, ws, we))
    return marks


def _piper(text: str, voice: dict, lang: str, out: Path) -> Marks:
    exe = shutil.which("piper")
    model = voice.get("model") or voice.get("voice")
    if not exe or not model:
        raise SkillError("piper needs the `piper` binary and voice.model=/path/voice.onnx")
    raw = out.with_suffix(".src.wav")
    cmd = [exe, "--model", model, "--output_file", str(raw)]
    if voice.get("length_scale"):
        cmd += ["--length_scale", str(voice["length_scale"])]
    run(cmd, input_bytes=text.encode())
    to_wav(raw, out); raw.unlink(missing_ok=True)
    return []


def _say(text: str, voice: dict, lang: str, out: Path) -> Marks:
    exe = shutil.which("say")
    if not exe:
        raise SkillError("`say` is only available on macOS")
    raw = out.with_suffix(".aiff")
    cmd = [exe, "-o", str(raw)]
    if voice.get("voice"):
        cmd += ["-v", voice["voice"]]
    cmd += ["-r", str(int(voice.get("wpm", 165)))]
    run(cmd + [text])
    to_wav(raw, out); raw.unlink(missing_ok=True)
    return []


def _espeak(text: str, voice: dict, lang: str, out: Path) -> Marks:
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        raise SkillError("espeak-ng not installed (apt install espeak-ng / brew install espeak-ng)")
    table = load_preset("voices")["espeak"]
    v = voice.get("voice") or table.get(lang) or table.get(lang_base(lang)) or lang_base(lang)
    raw = out.with_suffix(".src.wav")
    run([exe, "-v", v, "-s", str(int(voice.get("wpm", 150))), "-g", str(int(voice.get("gap", 2))),
         "-w", str(raw), text])
    to_wav(raw, out); raw.unlink(missing_ok=True)
    return []


ENGINES = {"edge": _edge, "openai": _openai, "elevenlabs": _elevenlabs, "piper": _piper,
           "say": _say, "espeak": _espeak}


def synthesize(text: str, voice: dict, lang: str, out: Path, *, trim: bool = True) -> tuple[float, Marks]:
    """Synthesize `text` to `out` (48k mono wav). Returns (duration, marks relative to the trimmed audio)."""
    engine = voice.get("engine", "edge")
    if engine not in ENGINES:
        raise SkillError(f"Unknown TTS engine '{engine}'. Use one of: {', '.join(ENGINES)} or file")
    marks = ENGINES[engine](text, voice, lang, out)
    lead, dur = trim_silence(out) if trim else (0.0, wav_duration(out))
    marks = [(w, max(0.0, s - lead), max(0.0, e - lead)) for w, s, e in marks]
    return dur, marks


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / wf.getframerate()


def whisper_marks(path: Path, lang: str) -> Marks:
    """Optional word timestamps with faster-whisper (pip install faster-whisper)."""
    from faster_whisper import WhisperModel  # type: ignore
    model = WhisperModel(os.environ.get("SHORT_VIDEO_WHISPER_MODEL", "small"), compute_type="int8")
    segs, _ = model.transcribe(str(path), language=lang_base(lang), word_timestamps=True)
    return [(w.word.strip(), w.start, w.end) for s in segs for w in (s.words or [])]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", default="edge", choices=list(ENGINES))
    ap.add_argument("--voice", help="voice name / id")
    ap.add_argument("--lang", default="es-ES")
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", default="tts_test.wav")
    args = ap.parse_args()
    voice = {"engine": args.engine}
    if args.voice:
        voice["voice"] = args.voice
    dur, marks = synthesize(args.text, voice, args.lang, Path(args.out))
    print(json.dumps({"file": args.out, "duration": round(dur, 3), "word_marks": len(marks)}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except SkillError as e:
        sys.exit(f"error: {e}")
