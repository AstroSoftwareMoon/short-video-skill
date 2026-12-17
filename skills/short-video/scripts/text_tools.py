"""Tokenizing, pacing and subtitle chunking (stdlib only, language aware)."""
from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Callable, Sequence

from common import lang_base

# Languages written without spaces between words: tokens are characters.
NO_SPACE_LANGS = {"zh", "ja", "th", "lo", "km", "my", "yue", "wuu"}
# Rough "characters per spoken word" to compare pacing with space languages.
CHARS_PER_WORD = {"zh": 1.8, "ja": 2.2, "yue": 1.8, "wuu": 1.8, "th": 3.0, "lo": 3.0, "km": 3.0, "my": 3.0}

TERMINAL = set(".!?…。！？")
CLAUSE = set(",;:，、；：")
OPENERS = set("¿¡\"'«“‘([")
_VOWELS = re.compile(r"[aeiouyæøœ]+")


def no_space(lang: str) -> bool:
    return lang_base(lang) in NO_SPACE_LANGS


def tokenize(text: str, lang: str) -> list[str]:
    """Split text into display tokens. Punctuation stays glued to its word."""
    text = " ".join(text.split())
    if not no_space(lang):
        return text.split(" ") if text else []
    tokens: list[str] = []
    buf = ""  # latin run inside CJK text (e.g. "iPhone15")
    for ch in text:
        cat = unicodedata.category(ch)
        if ch.isspace():
            if buf:
                tokens.append(buf); buf = ""
            continue
        if ch.isascii() and ch.isalnum():
            buf += ch
            continue
        if buf:
            tokens.append(buf); buf = ""
        if cat.startswith("P") and tokens and ch not in OPENERS:
            tokens[-1] += ch
        else:
            tokens.append(ch)
    if buf:
        tokens.append(buf)
    return tokens


def normalize(token: str) -> str:
    t = unicodedata.normalize("NFKD", token.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return "".join(c for c in t if c.isalnum())


def syllables(token: str) -> float:
    n = normalize(token)
    if not n:
        return 0.0
    if not n.isascii() and len(n) <= 2:  # CJK char / short non-latin token
        return 1.0
    digits = sum(c.isdigit() for c in n)
    letters = re.sub(r"\d", "", n)
    groups = len(_VOWELS.findall(letters)) if letters.isascii() else max(1, len(letters) // 2)
    return max(1.0, groups + digits * 1.3)


def pause_weight(token: str) -> float:
    end = token.rstrip("\"'»”’)]")[-1:] if token else ""
    if end in TERMINAL:
        return 1.8
    if end in CLAUSE:
        return 0.9
    return 0.0


def spoken_words(text: str, lang: str) -> float:
    """Word count comparable across languages (CJK chars are converted)."""
    tokens = tokenize(text, lang)
    if no_space(lang):
        chars = sum(len(normalize(t)) for t in tokens)
        return chars / CHARS_PER_WORD.get(lang_base(lang), 2.0)
    return float(sum(1 for t in tokens if normalize(t)))


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?…。！？])\s*", text.strip())
    return [p.strip() for p in parts if p.strip()]


def estimate_marks(tokens: Sequence[str], start: float, end: float) -> list[tuple[float, float]]:
    """Distribute tokens over [start, end] by syllable + pause weight."""
    if not tokens:
        return []
    speech = [syllables(t) for t in tokens]
    pauses = [pause_weight(t) for t in tokens]
    pauses[-1] = 0.0
    total = sum(speech) + sum(pauses) or 1.0
    unit = (end - start) / total
    marks, t = [], start
    for sp, pa in zip(speech, pauses):
        s, e = t, t + sp * unit
        marks.append((s, e))
        t = e + pa * unit
    return marks


def align_to_script(script_tokens: Sequence[str], recognized: Sequence[tuple[str, float, float]],
                    start: float, end: float) -> list[tuple[float, float]]:
    """Map timed recognized words (TTS boundaries / ASR) onto the script tokens.

    Matched tokens take the recognized times; unmatched runs are interpolated
    between their timed neighbours by syllable weight.
    """
    n = len(script_tokens)
    if n == 0:
        return []
    if not recognized:
        return estimate_marks(script_tokens, start, end)
    a = [normalize(t) for t in script_tokens]
    b = [normalize(w) for w, _, _ in recognized]
    times: list[tuple[float, float] | None] = [None] * n
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            _, s, e = recognized[blk.b + k]
            times[blk.a + k] = (s, e)
    # Fuzzy pass: script token that concatenates several recognized words (e.g. numbers)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace" and j2 > j1 and i2 > i1:
            seg_s, seg_e = recognized[j1][1], recognized[j2 - 1][2]
            for idx, mk in zip(range(i1, i2), estimate_marks(script_tokens[i1:i2], seg_s, seg_e)):
                times[idx] = mk
    # Interpolate remaining gaps.
    i = 0
    while i < n:
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < n and times[j] is None:
            j += 1
        gap_s = times[i - 1][1] if i > 0 else start
        gap_e = times[j][0] if j < n else end
        if gap_e <= gap_s:
            gap_e = gap_s + 0.08 * (j - i)
        for idx, mk in zip(range(i, j), estimate_marks(script_tokens[i:j], gap_s, gap_e)):
            times[idx] = mk
        i = j
    # Enforce monotonic, non-overlapping times.
    out: list[tuple[float, float]] = []
    last = start
    for s, e in times:  # type: ignore[misc]
        s = max(s, last)
        e = max(e, s + 0.04)
        out.append((s, e))
        last = s
    return out


def best_partition(seq: list[int], max_n: int, fits: Callable[[list[int]], bool]) -> list[list[int]]:
    """Fewest lines that fit; ties broken by most even line lengths (DP, O(n^2))."""
    n = len(seq)
    INF = (10 ** 9, 0.0)
    best: list[tuple[int, float]] = [INF] * (n + 1)
    prev = [0] * (n + 1)
    best[0] = (0, 0.0)
    for j in range(1, n + 1):
        for i in range(max(0, j - max_n), j):
            if best[i] == INF:
                continue
            piece = seq[i:j]
            if len(piece) > 1 and not fits(piece):
                continue
            cand = (best[i][0] + 1, best[i][1] + (max_n - len(piece)) ** 2)
            if cand < best[j]:
                best[j], prev[j] = cand, i
    out, j = [], n
    while j > 0:
        out.append(seq[prev[j]:j]); j = prev[j]
    return out[::-1]


def build_chunks(tokens: Sequence[str], *, max_units: int, fits: Callable[[list[int]], bool]) -> list[list[int]]:
    """Group token indices into on-screen lines.

    Lines never cross sentence ends, prefer clause boundaries, hold at most
    `max_units` tokens, must satisfy `fits` (pixel width), are balanced and avoid
    orphan single words when possible.
    """
    # 1) sentences -> clauses (index lists)
    sents: list[list[list[int]]] = []
    cur_sent: list[list[int]] = []
    cur_clause: list[int] = []
    for i, tok in enumerate(tokens):
        cur_clause.append(i)
        end = tok.rstrip("\"'»”’)]")[-1:]
        if end in TERMINAL:
            cur_sent.append(cur_clause); sents.append(cur_sent)
            cur_sent, cur_clause = [], []
        elif end in CLAUSE:
            cur_sent.append(cur_clause); cur_clause = []
    if cur_clause:
        cur_sent.append(cur_clause)
    if cur_sent:
        sents.append(cur_sent)

    chunks: list[list[int]] = []
    for sent in sents:
        pieces: list[list[int]] = []
        for clause in sent:
            pieces.extend(best_partition(clause, max_units, fits))
        # 2) merge orphans / tiny clauses inside the sentence
        merged = True
        while merged and len(pieces) > 1:
            merged = False
            for k, p in enumerate(pieces):
                if len(p) > 2:
                    continue
                cands = []
                if k + 1 < len(pieces):
                    cands.append((k, k + 1))
                if k > 0:
                    cands.append((k - 1, k))
                for a_i, b_i in cands:
                    joined = pieces[a_i] + pieces[b_i]
                    limit = max_units if len(p) == 1 else max_units - 1
                    if len(joined) <= limit and fits(joined):
                        pieces[a_i:b_i + 1] = [joined]
                        merged = True
                        break
                if merged:
                    break
        chunks.extend(pieces)
    return chunks


def display_token(token: str, *, strip_punct: bool, uppercase: bool) -> str:
    t = token
    if strip_punct:
        t = re.sub(r"[.,;:。，、；：…]+$", "", t) or t
    return t.upper() if uppercase else t
