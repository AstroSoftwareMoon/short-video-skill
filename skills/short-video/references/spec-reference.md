# Video spec (`video.json`) reference

```jsonc
{
  "title": "¿Por qué llueve?",            // used for the slug and script.md
  "slug": "por-que-llueve",              // optional output folder name
  "language": "es-ES",                   // BCP-47, required
  "platform": "universal",               // universal | tiktok | reels | shorts
  "style": "bold-pop",                   // bold-pop | boxed | neon | clean
  "style_overrides": {"highlight": "#FF4D8D"},
  "voice": {"engine": "edge", "voice": "es-ES-AlvaroNeural", "rate": "+4%"},
  "align": "whisper",                    // optional: exact word timings with faster-whisper
  "pacing": {"wpm": 145, "min_wpm": 130, "max_wpm": 150, "gap": 0.12, "tail": 0.45, "auto_tempo": true},
  "subtitles": {"max_words": 4, "max_lines": 2, "font_size": 100, "position_y": 990,
                "uppercase": true, "strip_punctuation": true, "max_chars": 12},
  "background": {"type": "video", "path": "broll.mp4", "darken": 0.35},   // default for all scenes
  "cartoon": {"set": {}, "buddy": {}, "camera": "zoom-in", "zoom": 1.05}, // defaults for cartoon scenes
  "visual_style": "3d-cartoon", "image_provider": "openai", "characters": {"luna": "…"},
  "music": {"path": "music.mp3", "volume": 0.15},
  "sfx": true,
  "progress_bar": true,
  "sticker_size": 300, "sticker_y": 640,
  "scenes": [
    {
      "role": "hook",                     // hook | body | proof | twist | payoff | cta | loop
      "text": "¿Sabes por qué llueve?",   // subtitles + voice
      "say": "¿Sabes por qué llueve?",    // optional: what the TTS reads instead of text
      "title": "¿Por qué llueve?",        // optional on-screen headline (≤ 32 chars)
      "sticker": "🌧️",                    // optional emoji or PNG
      "background": {"type": "cartoon", "actors": []}
    }
  ],
  "caption": "Proposed description…",
  "hashtags": ["#ciencia", "#cicloDelAgua", "#lluvia"],  // 3-5
  "youtube_title": "¿Por qué llueve? En 30 segundos",
  "notes": "Transcreation notes"
}
```

Keys such as `upload`, `publish`, `post`, `schedule`, `access_token` are rejected on purpose.

## CLI

| Command | Purpose |
|---|---|
| `check_env.py` | Dependencies, fonts, engines, API keys present |
| `validate_script.py video.json [--json]` | Hook, pacing, sentence length, platform limits, caption, hashtags |
| `make_video.py video.json [more.json…] --out out [--preview] [--dry-run] [--engine espeak] [--debug-safezones] [--keep-work] [--force]` | Render |
| `qa_check.py out/x/x.mp4 --platform tiktok` | Re-check a rendered file |
| `tts.py --engine edge --voice es-ES-AlvaroNeural --text "Hola"` | Try a voice |
| `cartoon.py scene.json --frame 1.0 --out frame` | Preview a cartoon scene |
| `ai_visuals.py video.json [--print-prompts]` | Pre-generate AI images |
