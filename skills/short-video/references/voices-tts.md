# Voices and TTS engines

Set in the spec: `"voice": {"engine": "...", ...}`. Override for a quick draft with `make_video.py --engine espeak`.

| Engine | Quality | Cost | Word timings | Setup |
|---|---|---|---|---|
| `edge` (default) | Natural neural, 400+ voices | Free | ✅ exact | `pip install edge-tts` (needs internet) |
| `elevenlabs` | Best-in-class, expressive | Paid | ✅ exact (character level) | `ELEVENLABS_API_KEY`, `voice_id` |
| `openai` | Natural, steerable tone | Paid | estimated / Whisper | `OPENAI_API_KEY` |
| `piper` | Good, fully local | Free | estimated / Whisper | `pip install piper-tts` + `.onnx` voice |
| `say` | OK (macOS only) | Free | estimated | built in |
| `espeak` | Robotic — drafts/CI only | Free | estimated | `apt install espeak-ng` |
| `file` | Your own recording | — | Whisper or estimated | `"path": "voice.m4a"` |

Install `faster-whisper` and set `"align": "whisper"` in the spec for word-exact karaoke with any engine.

## Examples

```json
{"engine": "edge", "voice": "es-MX-DaliaNeural", "rate": "+5%", "pitch": "+0Hz"}
{"engine": "elevenlabs", "voice_id": "YOUR_VOICE_ID", "model": "eleven_multilingual_v2",
 "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3}}
{"engine": "openai", "voice": "coral", "model": "gpt-4o-mini-tts",
 "instructions": "Energetic Spanish (Spain) science communicator, warm and fast, smiling voice."}
{"engine": "piper", "model": "/models/es_ES-davefx-medium.onnx", "length_scale": 0.95}
{"engine": "file", "path": "my-voiceover.m4a"}
```

## Recommended voices

See `assets/presets/voices.json` (es-ES, es-MX, es-US, es-AR, es-CO, en-US, en-GB, en-AU, en-IN, pt-BR, pt-PT, fr-FR, fr-CA, de-DE, it-IT, ca-ES, nl-NL, pl-PL, tr-TR, ru-RU, uk-UA, ar-SA, hi-IN, id-ID, ja-JP, ko-KR, zh-CN). List every Edge voice with `edge-tts --list-voices`.

## Pacing

- Target: `pacing.wpm` (default 145) inside `pacing.min_wpm`-`pacing.max_wpm` (130-150).
- After synthesis each scene is trimmed of leading/trailing silence, scenes are joined with `pacing.gap` (0.12 s) and the real pace is measured. Outside the range → `atempo` time-stretch (0.8-1.25×), reported in `report.json → voice.tempo`.
- Prefer fixing the script length over large tempo changes; for Edge you can also set `rate` ("+8%").

## Pronunciation

Use the scene `say` field to make the voice read something different from the subtitle:

```json
{"text": "El CO₂ atrapa calor.", "say": "El ce o dos atrapa calor."}
{"text": "NASA found 2,000 planets.", "say": "NASA found two thousand planets."}
```
