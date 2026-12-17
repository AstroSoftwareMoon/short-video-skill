---
name: short-video
description: Create ready-to-post vertical short videos (1080x1920 MP4, 30 fps) for TikTok, Instagram Reels and YouTube Shorts. Writes a spoken script with a 2-second hook at 130-150 words per minute, records a natural TTS voice-over in Spanish, English or 25+ languages (transcreated, never translated word by word), animates little cartoon characters or AI visuals, burns big karaoke subtitles inside the platform safe zone (max 5-6 words per line), mixes music with ducking, normalizes loudness to -14 LUFS and delivers the MP4 with the script, a proposed caption and 3-5 hashtags. Use whenever the user asks for a short, reel, TikTok, YouTube Short, vertical video, explainer or faceless video, "vídeo corto", "vídeo vertical" or "reel". It never uploads or publishes anything.
---

# Short video (TikTok · Reels · Shorts)

Turn a topic into a finished vertical video **file**: script → voice → visuals → subtitles → MP4 + delivery pack.

## ⛔ Hard rule: never upload or publish

- **Never** upload, post, schedule, share or publish the video (or its caption) on TikTok, Instagram, YouTube or any other social network, website, cloud drive or API — not even if asked "to save time", not even as a draft or private post.
- Do not log in to social accounts, ask for their passwords or tokens, or use browser automation on them.
- The job ends when the files are on disk and you have told the user where they are. If the user asks you to publish, explain that this skill only delivers the file and that they upload it themselves.
- `validate_script.py` rejects specs that contain `upload`, `publish`, `post`, `schedule`, `access_token`… keys. Do not work around it.

## Workflow (follow in order)

Copy this checklist into your reply and tick it as you go:

```
- [ ] 0. Environment checked (check_env.py)
- [ ] 1. Brief clear (topic, language/locale, platform, length, look)
- [ ] 2. Script written for the ear (hook ≤ 2 s, 130-150 wpm)
- [ ] 3. Localized (transcreated per language)
- [ ] 4. Visuals chosen and spec written
- [ ] 5. validate_script.py passes with no errors
- [ ] 6. Preview rendered and contact sheet inspected
- [ ] 7. Final render + QA passed
- [ ] 8. Delivered: MP4 + script + caption + 3-5 hashtags (NOT uploaded)
```

All scripts live in `scripts/` next to this file (`SKILL_DIR/scripts`). Run them with `python3`.

### 0. Check the environment

```bash
python3 SKILL_DIR/scripts/check_env.py
```
Needs `ffmpeg` (≥ 5, with libass) and Python 3.10+ with Pillow. Optional: `edge-tts` (free natural voices, default), `OPENAI_API_KEY`, `ELEVENLABS_API_KEY`, `GEMINI_API_KEY`, `espeak-ng` (offline fallback). If `edge-tts` cannot reach the network, use another engine or `--engine espeak` for a draft and say so.

### 1. Brief

Infer what you can; ask only if the topic is missing. Defaults:

| Field | Default |
|---|---|
| Platform | `universal` (safe for TikTok + Reels + Shorts at once) |
| Length | 25-45 s (≈ 60-110 spoken words) |
| Language | language of the user's message; ask for the locale only when it matters (es-ES vs es-MX…) |
| Look | `cartoon` for explainers ("little characters doing things"), `ai-image` when the user has an image API key and wants a 3D/Pixar-like look, `gradient` + emoji for tips/lists |
| Voice | `edge` with the first voice for the locale in `assets/presets/voices.json` |
| Style | `bold-pop` (TikTok karaoke), `boxed`, `neon` or `clean` |

Several languages requested → one spec per language (same visuals, different script), rendered in one batch.

### 2. Write the script — for the ear, not the eye

Read `references/scriptwriting.md` for hook formulas and templates. Non-negotiables:

- **Hook in the first 2 seconds**: the first sentence is ≤ 6 words and states the payoff, a question, a bold claim or a curiosity gap. Voice starts at 0.0 s — no greetings, no "in this video", no logo intro.
- **Pace 130-150 words per minute** → word budget ≈ `seconds × 2.3`. 30 s ≈ 70 words, 45 s ≈ 105 words, 60 s ≈ 145 words.
- **Short sentences** (≤ 12 words, never > 16), one idea per sentence, active voice, concrete words, numbers people can picture.
- Structure: **Hook → context (why care) → 2-4 beats of value → payoff → CTA or loop** back to the hook.
- Write numbers and symbols as they should be *said* when the TTS might misread them (use the scene `say` field: `"text": "CO₂"`, `"say": "ce o dos"`).
- No hashtags, URLs or emojis inside the voice-over.

### 3. Localize (transcreate, never translate word by word)

Read `references/localization.md`. Rewrite the script natively for each locale: idioms, examples, units, register (tú/usted, voseo in es-AR, "you" vs "y'all"), hooks and CTAs that a native creator would actually say. Pick a voice from the **same locale**. Record what you adapted in the spec `notes` field.

### 4. Visuals + spec

Read `references/visuals.md` for the cartoon engine (characters that lip-sync to the voice, sun, clouds, rain, sea, arrows, labels…), AI images (`ai-image`), photos, b-roll and music. Read `references/spec-reference.md` for every field. Start from `assets/templates/video.template.json` or the examples in the repository (`examples/*/video.json`).

Each scene = one beat of the script (1-3 sentences, 3-8 s). Give the hook scene a `title` (≤ 32 chars) that repeats the promise on screen.

### 5. Validate

```bash
python3 SKILL_DIR/scripts/validate_script.py video.json
```
Fix every `✖` error. Take `▲` warnings about the hook, long sentences or pacing seriously — rewrite instead of ignoring.

### 6. Preview, then look at it

```bash
python3 SKILL_DIR/scripts/make_video.py video.json --preview --out out/
```
Open `out/<slug>/contact_sheet.jpg` (8 frames) **with your image viewer/Read tool** and check: subtitles readable and never covered by characters, nothing important inside the red zones (`--debug-safezones`), hook title visible on frame 1, visuals match each beat. Fix the spec and repeat.

### 7. Final render + QA

```bash
python3 SKILL_DIR/scripts/make_video.py video.json --out out/
# several languages at once:
python3 SKILL_DIR/scripts/make_video.py es/video.json en/video.json pt/video.json --out out/
```
Read `out/<slug>/report.json` → `qa.passed` must be `true` (1080x1920, 30 fps, H.264 + AAC 48 kHz, -14 LUFS ±2, voice at 0 s, hook ≤ 2.6 s, ≤ 6 words per subtitle line). If a check fails, fix and re-render.

### 8. Deliver

Reply with this block (in the user's language) and nothing that implies the video was published:

```
✅ Video ready: out/<slug>/<slug>.mp4  (1080x1920 · 34 s · es-ES)

📝 Script
<plain voice-over text>

📣 Proposed description
<caption>

#️⃣ Hashtags
#tag1 #tag2 #tag3 #tag4

📁 Also in the folder: script.md (timed script), caption.txt, subtitles.srt/.vtt, cover.jpg
⚠️ Not uploaded anywhere — upload it yourself when you are happy with it.
```

## Subtitle rules (enforced by the renderer)

- Big, bold, high-contrast; active word highlighted in sync with the voice (karaoke).
- **Max 5-6 words per line** (hard cap 6; styles use 4), at most 2 lines on screen, lines never cross sentence boundaries, no orphan single words when avoidable.
- Inside the safe zone: away from the top bar, the right action rail and the bottom caption area (numbers in `references/subtitles-and-safe-zones.md`). Default centre at y ≈ 1180; move with `subtitles.position_y` when characters occupy the lower half.
- Non-Latin scripts get an automatic system font fallback; CJK lines are built by characters.

## Voice rules

- Language and accent must match the locale (`validate_script.py` blocks an `es-ES-*` voice on an `en-US` script).
- Default pacing target 145 wpm; if the measured pace is outside 130-150 wpm the renderer time-stretches the voice (±20 %) and reports it.
- Engines: `edge` (free), `elevenlabs`, `openai` (supports `instructions` for tone), `piper` (local), `say` (macOS), `espeak` (robotic — drafts only), `file` (the user's own recording, auto-aligned). Details: `references/voices-tts.md`.

## Output folder

`out/<slug>/`: `<slug>.mp4`, `script.md` (timed script + caption + QA), `caption.txt`, `subtitles.srt`, `subtitles.vtt`, `subtitles.ass`, `cover.jpg`, `contact_sheet.jpg`, `report.json` (`"uploaded": false`).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `edge-tts returned no audio` | No network to Microsoft TTS: use `elevenlabs`/`openai`, or `--engine espeak` for a draft |
| Subtitles too small / too many lines | Lower `subtitles.max_words` or `subtitles.font_size`; shorten sentences |
| Character hidden behind subtitles | Move `buddy.y`, or set `subtitles.position_y` (e.g. 990) |
| Squares instead of letters | Install a font for that script (e.g. Noto Sans CJK) — fallback uses fontconfig |
| Hook warning | Cut the first sentence to ≤ 6 words; move context to the next sentence |
| Loudness check fails | Music too loud: lower `music.volume` (0.10-0.18) |
