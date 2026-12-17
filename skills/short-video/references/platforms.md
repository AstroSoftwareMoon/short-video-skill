# Platforms (as of 2025 — re-check if a platform changes)

| | TikTok | Instagram Reels | YouTube Shorts |
|---|---|---|---|
| Canvas | 1080×1920, 9:16 | 1080×1920, 9:16 | 1080×1920, 9:16 |
| Max length (in-app / upload) | 10 min | 3 min | 3 min |
| Sweet spot | 15-45 s | 15-45 s | 20-50 s |
| Caption limit | 4,000 chars | 2,200 chars | title 100 + description 5,000 |
| Hashtags | 3-5 relevant | 3-5 relevant | 3-5 (first 3 can show above the title) |
| Loudness | ≈ -14 LUFS | ≈ -14 LUFS | ≈ -14 LUFS |

Render output: H.264 High, yuv420p, 30 fps, CRF 20, AAC 192 kbps 48 kHz, `+faststart` — accepted natively by all three.

## Caption (description) recipe

1. First line = second hook (it shows before "more"): a fact, a question or the promise.
2. One line of value or context.
3. Engagement question or CTA ("¿Qué explico mañana?", "Save this for later").
4. 3-5 hashtags: 1-2 broad (#ciencia / #science), 2-3 specific (#cicloDelAgua / #watercycle). No banned or unrelated trending tags.

Hashtags go in `hashtags`, never inside the voice-over. Add `youtube_title` (≤ 100 chars) when the video is for Shorts.

## Reminder

This skill **never** uploads or publishes. It produces the file and the texts so the user can post manually.
