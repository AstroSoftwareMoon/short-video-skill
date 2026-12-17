# Visuals

Each scene has a `background`. If it has none, the spec-level `background` is used, else a gradient from the style palette.

| `type` | What it is | Needs |
|---|---|---|
| `cartoon` | Built-in 2D animation: little characters that **lip-sync to the voice**, sun, clouds, rain, sea, vapor, arrows, labels, emoji. Offline. | Pillow |
| `ai-image` | AI-generated still (3D-animated-movie look, claymation, anime…) with slow Ken Burns motion | `OPENAI_API_KEY` or `GEMINI_API_KEY` |
| `image` | Your photo/illustration with `motion`: zoom-in, zoom-out, pan-left, pan-right, pan-up, pan-down | file |
| `video` | B-roll clip (cropped to 9:16, looped, `start` offset). As a spec-level background it plays continuously across scenes | file |
| `gradient` | Animated gradient (`colors`, `speed`) | — |
| `color` | Solid colour | — |

Common keys: `darken` (0-1 overlay for readability), `blur` (sigma). Scene-level `sticker` puts a floating emoji or PNG at `sticker_y` (default 640).

## Cartoon engine (`type: "cartoon"`)

Coordinates are in canvas pixels (1080 × 1920). Actors are drawn in list order (later = in front). Put shared looks in the spec-level `cartoon` block; it is merged into every scene:

```json
"cartoon": {
  "set":   {"sky": ["#38BDF8", "#BAE6FD"], "light": [780, 560], "far_clouds": 3,
            "mountains": [{"x": 300, "y": 1460, "w": 660, "h": 460, "color": "#64748B"}]},
  "buddy": {"x": 270, "y": 1720, "scale": 0.95, "talk": true, "hair_style": "curly", "shirt": "#F97316"},
  "camera": "zoom-in", "zoom": 1.05
}
```

Scene:

```json
"background": {"type": "cartoon",
  "set": {"sky": ["#334155", "#94A3B8"], "haze": false},
  "actors": [
    {"kind": "sea", "y": 1540},
    {"kind": "hill", "x": 230, "y": 1830, "w": 780, "h": 420, "enter": "none"},
    {"kind": "cloud", "variant": "storm", "face": true, "x": 580, "y": 580, "bob": 8},
    {"kind": "rain", "area": [340, 880], "y0": 660, "y1": 1560, "start": 0.2},
    {"kind": "label", "text": "EVAPORACIÓN", "x": 610, "y": 830, "start": 1.1},
    {"kind": "buddy", "pose": "explain"}
  ]}
```

### Actors

| kind | Keys |
|---|---|
| `buddy` (little person) | `pose` idle/explain/point/wave/cheer · `talk` (lip-sync) · `facing` right/left · `skin` `hair` `hair_style` (short, long, bun, curly, none) `shirt` `pants` `shoes` |
| `drop` (water-drop character) | `color`, `talk`, `facing` |
| `cloud` | `variant` white/storm/dark · `face` · `talk` · `grow` [from, to] |
| `sun` | `r` radius · `face` · `spin` (deg/s) |
| `rain` | `area` [x0, x1] · `y0` `y1` · `count` · `speed` · `size` · `color` |
| `vapor` | `area` · `y0` (bottom) `y1` (top) · `count` · `speed` · `size` |
| `sea` | `y` · `color` `back` · `amp` `wavelength` `speed` |
| `hill` / `tree` | `w` `h` `color` / `scale` `color` |
| `arrow` | `from` [x, y] · `to` [x, y] · `bend` · `color` · `width` |
| `label` | `text` (≤ 14 chars) · `bg` · `fg` · `size` |
| `emoji` | `char` · `size` |

Every actor: `x`, `y`, `scale`, `start`, `end`, `enter` (pop, fade, slide-left, slide-right, slide-up, fall, none), `enter_time`, `bob` (px), `bob_period`, `path` `[[t, x, y], …]` for keyframed moves.

### Layout grid that works

- Hook title: top, y ≈ 310 (rendered by the subtitle layer).
- Action (sun, cloud, labels): y 450-900.
- Subtitles: `subtitles.position_y` ≈ 990 when a character stands at the bottom.
- Character: feet at y ≈ 1700-1750, x ≈ 250-300 (left side, away from the right action rail).
- Bottom 480 px may be covered by the caption: only ground/sea there.

Preview a single scene quickly: `python3 scripts/cartoon.py scene.json --frame 1.0 --out frame` (PNG) or `--duration 4 --out clip.mp4`.

## AI images (`type: "ai-image"`) — the "3D little characters" look

```json
"visual_style": "3d-cartoon",
"image_provider": "openai",
"characters": {"luna": "a 9-year-old girl with curly black hair, big brown eyes, yellow raincoat and red boots"},
"scenes": [{"text": "…", "background": {"type": "ai-image", "prompt": "{luna} looks up at a dark storm cloud over the sea", "motion": "zoom-in"}}]
```

- `{name}` placeholders are replaced by the **character bible** so the character stays consistent.
- `visual_style`: `3d-cartoon`, `flat-illustration`, `claymation`, `anime`, `realistic`, `whiteboard`, or free text.
- Every prompt gets "vertical 9:16, empty lower third, no text/letters/watermark" so subtitles stay readable.
- Images are cached in `generated/` next to the spec (re-renders are free). Pre-generate and review with `python3 scripts/ai_visuals.py video.json` or print prompts with `--print-prompts`.
- Image-to-video clips from other tools (Veo, Kling, Runway, Sora…) can be dropped in as `{"type": "video", "path": "clip.mp4"}`.

## Music and sound

```json
"music": {"path": "music/lofi.mp3", "volume": 0.15},
"sfx": true
```
Music loops, fades and is **ducked under the voice** (sidechain compression). `sfx` adds a soft whoosh on every scene cut (generated, royalty-free). Use only music you have the rights to; the skill ships none.
