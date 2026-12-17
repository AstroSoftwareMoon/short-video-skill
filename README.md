<div align="center">

<img src="docs/banner.png" alt="short-video — a Claude skill that turns a topic into a vertical video for TikTok, Reels and Shorts" width="100%">

# 🎬 short-video — AI short video generator skill for Claude

**Topic in → finished vertical video out.** TikTok · Instagram Reels · YouTube Shorts  
Hook-first script · natural voice-over in 25+ languages · animated characters · karaoke subtitles · MP4 + caption + hashtags

[![CI](https://github.com/AstroSoftwareMoon/short-video-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/AstroSoftwareMoon/short-video-skill/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Claude Skill](https://img.shields.io/badge/Claude-Agent%20Skill-D97757?logo=anthropic&logoColor=white)](skills/short-video/SKILL.md)
![1080x1920](https://img.shields.io/badge/output-1080×1920%20·%2030fps-blueviolet)
![Languages](https://img.shields.io/badge/languages-ES%20·%20EN%20·%2025%2B-orange)
![Never uploads](https://img.shields.io/badge/uploads-never-red)

**English** · [Español](README.es.md)

</div>

---

## ✨ What it does

Ask Claude *"make a TikTok explaining why it rains"* and you get a **ready-to-post MP4** plus everything you need to post it yourself:

<div align="center">
<table>
<tr>
<td align="center"><img src="docs/demo-es-por-que-llueve.gif" width="240" alt="Spanish explainer: why does it rain, animated cartoon character"><br><b>🇪🇸 ¿Por qué llueve?</b><br><sub>cartoon · bold-pop · es-ES</sub></td>
<td align="center"><img src="docs/demo-en-why-does-it-rain.gif" width="240" alt="English explainer: why does it rain, evaporation scene"><br><b>🇺🇸 Why does it rain?</b><br><sub>cartoon · boxed · en-US</sub></td>
<td align="center"><img src="docs/demo-es-mx-neon.gif" width="240" alt="Productivity tip video with neon karaoke subtitles"><br><b>🇲🇽 La regla de 2 minutos</b><br><sub>gradient + emoji · neon · es-MX</sub></td>
</tr>
</table>
<sub>GIF previews (no sound). Rendered fully offline with the robotic <code>espeak</code> draft voice; with the default <code>edge</code> engine or ElevenLabs/OpenAI the voice is natural.</sub>
</div>

| | Feature |
|---|---|
| 🪝 | **Hook in the first 2 seconds** — first sentence ≤ 6 words, voice on frame 1, on-screen title. Validated automatically. |
| 🗣️ | **Written for the ear** — 130-150 words per minute, short sentences, one idea per line. The renderer *measures* the real pace and corrects it. |
| 🌍 | **25+ languages, transcreated** — es-ES, es-MX, es-AR, en-US, en-GB, pt-BR, fr, de, it, ca, ja, zh, ko, ar, hi… Idioms and CTAs are rewritten natively, never translated word by word. |
| 🎙️ | **7 voice engines** — Edge neural voices (free), ElevenLabs, OpenAI (tone instructions), Piper (local), macOS `say`, espeak-ng (offline) or **your own recording**, auto-aligned. |
| 🧒 | **Animated explainer characters** — a built-in 2D engine: a little person who **lip-syncs to the voice**, points, waves and cheers, plus sun, clouds, rain, sea, vapor, arrows and labels. 100 % offline, no assets needed. |
| 🖼️ | **AI visuals** — `ai-image` scenes with a character bible for consistent 3D-animated-movie / claymation / anime looks (OpenAI or Gemini), plus photos and b-roll with Ken Burns motion. |
| 💬 | **Big karaoke subtitles** — active word highlighted in sync, **max 5-6 words per line** (hard cap), max 2 lines, pixel-measured line breaking, always inside the platform **safe zone**. 4 styles. |
| 🎚️ | **Broadcast-clean audio** — silence trimming, music ducking under the voice, royalty-free whooshes on cuts, two-pass loudness to **-14 LUFS**. |
| ✅ | **QA gate** — resolution, fps, codecs, loudness, hook timing, words per line, contact sheet for visual review. |
| 📦 | **Delivery pack** — MP4 + timed script + proposed caption + **3-5 hashtags** + SRT/VTT + cover. |
| ⛔ | **Never uploads or publishes.** It hands you the file. Period. |

## 🧭 How it works

```mermaid
flowchart LR
    A["💡 Topic<br/>+ language"] --> B["✍️ Script<br/>hook ≤ 2 s<br/>130-150 wpm"]
    B --> C["🌍 Transcreate<br/>per locale"]
    C --> D["🧾 video.json<br/>spec"]
    D --> E{"validate_script.py"}
    E -->|fix| B
    E -->|ok| F["🎙️ TTS per scene<br/>word timings"]
    F --> G["🧒 Visuals<br/>cartoon · AI · b-roll"]
    F --> H["💬 Karaoke subtitles<br/>safe zone"]
    G --> I["🎬 ffmpeg render<br/>1080×1920 · -14 LUFS"]
    H --> I
    I --> J["✅ QA + contact sheet"]
    J --> K["📦 MP4 + script +<br/>caption + hashtags"]
    K -.->|never| L["🚫 upload"]
```

<div align="center">
<img src="docs/storyboard-es.jpg" alt="Storyboard of the Spanish example: hook, sun, evaporation, cloud, rain" width="100%">
</div>

## 🚀 Install

### Option 1 — Claude Code plugin (recommended)

```text
/plugin marketplace add AstroSoftwareMoon/short-video-skill
/plugin install short-video@short-video-skill
```

### Option 2 — Copy the skill folder

```bash
git clone https://github.com/AstroSoftwareMoon/short-video-skill.git
# personal (all projects)
mkdir -p ~/.claude/skills && cp -r short-video-skill/skills/short-video ~/.claude/skills/
# or only for one project
mkdir -p .claude/skills && cp -r short-video-skill/skills/short-video .claude/skills/
```

### Option 3 — Claude.ai / Claude Desktop

Zip the `skills/short-video` folder and upload it in **Settings → Capabilities → Skills** (needs code execution; rendering needs `ffmpeg` in that environment — Claude Code on your machine is the smoothest option).

### Other agents

`SKILL.md` follows the open Agent Skills format (YAML front-matter + Markdown + scripts), so it also works with agents that load skills from a folder.

### Dependencies

```bash
# ffmpeg with libass (subtitles) and libx264
sudo apt install ffmpeg            # macOS: brew install ffmpeg · Windows: winget install ffmpeg
pip install pillow edge-tts        # edge-tts = free natural voices
# optional
pip install faster-whisper         # word-exact alignment for any voice
sudo apt install espeak-ng         # offline draft voice
export ELEVENLABS_API_KEY=...      # premium voices
export OPENAI_API_KEY=...          # OpenAI voices + AI images
export GEMINI_API_KEY=...          # Gemini AI images

python3 ~/.claude/skills/short-video/scripts/check_env.py
```

## 💬 Usage

Just ask Claude. The skill triggers on *short, reel, TikTok, YouTube Short, vertical video, explainer, vídeo corto…*

### 🇪🇸 En español

> Hazme un vídeo corto para TikTok explicando por qué llueve, con un personajito animado, unos 35 segundos, voz de España.

> Crea un reel de 30 segundos con 3 trucos para dormir mejor, estilo neón, voz mexicana, y dame también la versión en inglés.

> Usa mi grabación `voz.m4a` y hazme un Short con subtítulos grandes y música de fondo `musica.mp3`.

### 🇺🇸 In English

> Make a 40-second YouTube Short explaining how vaccines train your immune system, with a cute animated character. Also give me a Brazilian Portuguese version.

> Turn this blog post into three TikToks of ~30 s each, boxed subtitle style, US male voice.

> Create a Reel about the birthday paradox in a 3D animated style using my OpenAI key for the images.

### What Claude delivers

```text
✅ Video ready: out/por-que-llueve/por-que-llueve.mp4  (1080x1920 · 40 s · es-ES)

📝 Script
¿Sabes por qué llueve? Te lo explico en 30 segundos.
Todo empieza con el sol. Calienta el agua del mar, de los ríos y hasta de los charcos.
…

📣 Proposed description
¿Sabías que la lluvia de hoy pudo ser un charco hace una semana? 🌧️ Así funciona el ciclo
del agua en 30 segundos. ¿Qué otro fenómeno quieres que explique?

#️⃣ Hashtags
#ciencia #cicloDelAgua #lluvia #aprendeConTikTok

📁 Also in the folder: script.md, caption.txt, subtitles.srt/.vtt, cover.jpg
⚠️ Not uploaded anywhere — upload it yourself when you are happy with it.
```

```
out/por-que-llueve/
├── por-que-llueve.mp4     ← 1080×1920, 30 fps, H.264 + AAC, -14 LUFS
├── script.md              ← timed script, caption, hashtags, QA results
├── caption.txt            ← description + hashtags, ready to paste
├── subtitles.srt / .vtt   ← for platform captions or accessibility
├── subtitles.ass          ← the burned-in karaoke track
├── cover.jpg              ← thumbnail from the hook
├── contact_sheet.jpg      ← 8-frame overview for review
└── report.json            ← pace, timings, QA ("uploaded": false)
```

See real outputs in [`examples/`](examples/): [script.md](examples/es-por-que-llueve/output/script.md) · [caption.txt](examples/es-por-que-llueve/output/caption.txt) · [subtitles.srt](examples/es-por-que-llueve/output/subtitles.srt) · [report.json](examples/es-por-que-llueve/output/report.json).

## 🌍 Transcreation, not translation

<div align="center">
<img src="docs/es-vs-en.jpg" alt="Spanish and English versions of the same video side by side" width="620">
</div>

| | 🇪🇸 es-ES | 🇺🇸 en-US |
|---|---|---|
| Hook | ¿Sabes por qué llueve? Te lo explico en 30 segundos. | Ever wondered why it rains? Here's the 30-second version. |
| Image | …y hasta de los charcos. | …even puddles. |
| CTA | Sígueme para más ciencia en 30 segundos. | Follow for more science in 30 seconds. |
| Labels | CALOR · EVAPORACIÓN · CONDENSACIÓN | HEAT · EVAPORATION · CONDENSATION |
| Voice | es-ES-AlvaroNeural | en-US-AndrewNeural |

## 💬 Subtitles & safe zones

<div align="center">
<img src="docs/styles.jpg" alt="Four subtitle styles: bold-pop, boxed, neon, clean" width="100%">
<br><br>
<img src="docs/safe-zones.jpg" alt="Universal safe zone for TikTok, Reels and Shorts on a 1080x1920 canvas" width="560">
</div>

The `universal` platform preset keeps text clear of the UI of **all three** apps at once (top 220 px, bottom 480 px, right 160 px). Per-platform presets: `tiktok`, `reels`, `shorts`. Details in [subtitles-and-safe-zones.md](skills/short-video/references/subtitles-and-safe-zones.md).

## 🧒 Animated characters (built-in, offline)

Scenes are described in JSON; the little character **talks exactly when the voice speaks**:

```json
"background": {"type": "cartoon", "actors": [
  {"kind": "sea", "y": 1540},
  {"kind": "sun", "x": 760, "y": 560, "r": 110},
  {"kind": "vapor", "area": [560, 960], "y0": 1590, "y1": 680},
  {"kind": "arrow", "from": [990, 1470], "to": [930, 760]},
  {"kind": "label", "text": "EVAPORACIÓN", "x": 610, "y": 760},
  {"kind": "buddy", "pose": "explain", "talk": true, "hair_style": "curly", "shirt": "#F97316"}
]}
```

Actors: `buddy` (poses idle/explain/point/wave/cheer, 5 hair styles, any colours), `drop` character, `sun`, `cloud`, `rain`, `vapor`, `sea`, `hill`, `tree`, `arrow`, `label`, `emoji` — with pop/fade/slide/fall entrances, bobbing, keyframed paths and a slow camera push-in. Want a 3D-animated-movie look instead? Use `ai-image` scenes with a character bible. → [visuals.md](skills/short-video/references/visuals.md)

## 🧾 The spec

```json
{
  "title": "¿Por qué llueve?",
  "language": "es-ES",
  "platform": "universal",
  "style": "bold-pop",
  "voice": {"engine": "edge", "voice": "es-ES-AlvaroNeural"},
  "scenes": [
    {"role": "hook", "text": "¿Sabes por qué llueve? Te lo explico en 30 segundos.", "title": "¿Por qué llueve?",
     "background": {"type": "cartoon", "actors": [{"kind": "cloud", "variant": "storm", "face": true}, {"kind": "buddy"}]}},
    {"role": "body", "text": "Todo empieza con el sol…"}
  ],
  "caption": "¿Sabías que la lluvia de hoy pudo ser un charco hace una semana? 🌧️",
  "hashtags": ["#ciencia", "#cicloDelAgua", "#lluvia", "#aprendeConTikTok"]
}
```

Full reference: [spec-reference.md](skills/short-video/references/spec-reference.md).

### Command line (what Claude runs for you)

```bash
S=skills/short-video/scripts
python3 $S/validate_script.py examples/es-por-que-llueve/video.json        # lint hook, pace, hashtags…
python3 $S/make_video.py examples/es-por-que-llueve/video.json --preview    # fast 540×960 draft
python3 $S/make_video.py examples/*/video.json --out out                   # batch, final quality
python3 $S/make_video.py video.json --engine espeak                        # 100 % offline draft
python3 $S/make_video.py video.json --debug-safezones --preview            # paint UI zones
python3 $S/qa_check.py out/por-que-llueve/por-que-llueve.mp4 --platform tiktok
```

## 📁 Repository layout

```
skills/short-video/
├── SKILL.md                 ← the skill (workflow + hard rules)
├── references/              ← scriptwriting, localization, subtitles, voices, visuals, platforms, spec
├── scripts/                 ← make_video, validate_script, tts, subtitles, cartoon, ai_visuals, qa_check, check_env
└── assets/                  ← presets (styles, platforms, voices), OFL fonts, template spec
examples/                    ← specs + real outputs (es-ES, en-US, es-MX)
tests/                       ← pytest suite (chunking, alignment, validation)
.claude-plugin/              ← one-command install for Claude Code
```

## ⛔ The no-upload rule

This skill **never** uploads, posts, schedules or publishes anything to TikTok, Instagram, YouTube or any other service, never asks for social-media credentials and never automates a browser on them. It stops at the file on your disk. Specs containing keys like `upload`, `publish` or `access_token` are rejected by the validator.

## ❓ FAQ

**Is it free?** Yes (MIT). With `edge-tts` and the cartoon engine you can make videos at zero cost. Premium voices/images use your own API keys.  
**Does it need a GPU?** No. Everything is ffmpeg + Pillow on the CPU (~4 min for a 40 s animated video on 4 cores; gradient/image videos render much faster).  
**Can I use my own voice?** Yes: `"voice": {"engine": "file", "path": "voice.m4a"}` — the script is aligned to your recording.  
**Music?** Bring your own licensed track: `"music": {"path": "song.mp3", "volume": 0.15}` — it is ducked under the voice automatically.  
**Other aspect ratios?** The skill is built for 9:16 vertical video on purpose.

## 🤝 Contributing

Issues and PRs welcome: new cartoon actors, styles, voices, languages, platform presets. Run `python3 -m pytest -q tests` before opening a PR.

## 📄 License

[MIT](LICENSE). Bundled fonts (Poppins, Anton) are under the [SIL Open Font License](skills/short-video/assets/fonts/).

<sub>Keywords: TikTok video generator · Instagram Reels maker · YouTube Shorts automation · faceless video · AI video generator · text to video · text to speech · karaoke captions · burned-in subtitles · explainer video · animated characters · Claude Code skill · Claude skills · agent skills · ffmpeg · Python</sub>
