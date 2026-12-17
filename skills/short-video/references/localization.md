# Localization: transcreate, don't translate

The goal is the script a **native creator in that market** would have written. Keep the facts and the structure; rewrite the words.

## Process (per language)

1. Re-write the hook natively first — it decides the video. Hooks rarely survive literal translation.
2. Adapt idioms, jokes, examples, currencies, units, school references and pop culture.
3. Re-count words: languages differ in length (Spanish/French/Portuguese ≈ 15-25 % longer than English, German compounds are long, Japanese/Chinese count by characters). Cut, don't speed up.
4. Choose a voice from the **same locale** (`assets/presets/voices.json`).
5. Translate on-screen titles and cartoon `label`s too; check they still fit (≤ 32 chars titles, ≤ 14 chars labels).
6. Write caption and hashtags natively (hashtags people in that market actually search).
7. Record the main adaptations in the spec `notes`.

## Spanish variants

| | es-ES (España) | es-MX / es-US | es-AR / es-UY |
|---|---|---|---|
| You (plural) | vosotros | ustedes | ustedes |
| You (singular) | tú | tú | **vos** (voseo: *vos sabés, mirá*) |
| Phone | móvil | celular | celular |
| Computer | ordenador | computadora | computadora |
| Cool | guay, mola | padre, chido | copado, buenísimo |
| CTA "save it" | Guárdalo | Guárdalo | Guardalo |
| Voice | es-ES-AlvaroNeural | es-MX-JorgeNeural | es-AR-TomasNeural |

## Examples of transcreation

| Literal (bad) | Transcreated (good) |
|---|---|
| EN "Here's the 30-second version" → ES "Aquí está la versión de 30 segundos" | ES "Te lo explico en 30 segundos" |
| ES "Sígueme para más" → EN "Follow me for more" | EN "Follow for part 2" / "Follow for more science in 30 seconds" |
| EN "It's a no-brainer" → ES "Es un no-cerebro" | ES "Es de cajón" (ES) / "Es obvio" (neutral) |
| ES "Ponte las pilas" → EN "Put your batteries on" | EN "Get your act together" |
| EN "$5" → ES-ES "5 dólares" | ES-ES "unos 5 euros" (if the point is "cheap") |

## Pacing by language

The renderer measures words per minute after TTS. For **no-space languages** (zh, ja, th) words are estimated from characters (zh 1.8, ja 2.2, th 3 chars per word), so the 130-150 wpm target remains comparable. Typical comfortable speech: zh ≈ 250-280 chars/min, ja ≈ 300-350 chars/min.

## Scripts and fonts

- Latin, Latin-extended, Vietnamese: bundled Poppins/Anton.
- Cyrillic: Anton supports it; Poppins styles fall back to a system font automatically.
- Arabic/Hebrew (RTL), CJK, Thai, Devanagari, Greek…: automatic fallback through fontconfig (`fc-match :lang=xx`). Install `fonts-noto` / `fonts-noto-cjk` for best results. libass handles shaping and right-to-left with HarfBuzz + FriBidi.
- CJK subtitle lines are built by characters (`subtitles.max_chars`, default 12) instead of words.
