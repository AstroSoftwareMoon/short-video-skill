# Subtitles and safe zones

Canvas: **1080 × 1920**. Platform UI covers parts of the frame; keep text and faces out of it.

```
 ┌──────────────────────────────┐ 0
 │ ▓▓▓▓▓ top bar / tabs ▓▓▓▓▓▓▓ │ ~160-220 px
 │                         ▓▓▓▓ │
 │   hook title (y≈310)    ▓▓▓▓ │ right action rail
 │                         ▓▓▓▓ │ (likes, comments, share)
 │      ACTION / VISUALS   ▓▓▓▓ │ ~150-160 px
 │                         ▓▓▓▓ │
 │   SUBTITLES (y≈1180)    ▓▓▓▓ │
 │                              │
 │ ▓▓▓ caption, music, @user ▓▓ │ ~420-480 px
 └──────────────────────────────┘ 1920
```

| Platform | top | bottom | left | right |
|---|---|---|---|---|
| universal (default) | 220 | 480 | 60 | 160 |
| tiktok | 160 | 480 | 60 | 160 |
| reels | 220 | 440 | 60 | 150 |
| shorts | 160 | 420 | 60 | 160 |

Render with `--debug-safezones` to paint them red/orange on a preview.

## Line building

1. Each scene is split into sentences, then clauses (`, ; :`).
2. Clauses are partitioned with dynamic programming: **fewest lines that fit**, at most `max_words` (style default 4, hard cap **6**) per subtitle block, at most 2 rows, measured in real pixels with the actual font.
3. One-word orphans are merged with a neighbour when it still fits.
4. Each line stays on screen until the next one starts (no flicker); the active word changes colour/size exactly when it is spoken (TTS word boundaries, or syllable-weighted estimates, or Whisper alignment).

## Styles (`assets/presets/styles.json`)

| Style | Look | Highlight |
|---|---|---|
| `bold-pop` | Poppins ExtraBold, uppercase, thick black outline | yellow + 12 % scale pop |
| `boxed` | Poppins Black, uppercase | green box behind the active word |
| `neon` | Anton condensed, uppercase | cyan glow |
| `clean` | Poppins, sentence case, soft shadow | sky blue |

Override per video:

```json
"subtitles": {"max_words": 5, "font_size": 90, "position_y": 1000, "uppercase": false, "strip_punctuation": true},
"style_overrides": {"highlight": "#FF4D8D", "progress_bar": false}
```

`font_size` is in visual pixels per em; the renderer calibrates libass sizing for each font automatically.
