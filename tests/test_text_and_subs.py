"""Unit tests for pacing, chunking, alignment and validation (no ffmpeg needed)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "short-video" / "scripts"))

from common import ass_color, ts_ass, ts_srt  # noqa: E402
from text_tools import (align_to_script, build_chunks, estimate_marks, spoken_words,  # noqa: E402
                        tokenize)
from validate_script import validate  # noqa: E402


def test_tokenize_spaces_and_cjk():
    assert tokenize("¿Sabes por qué  llueve?", "es-ES") == ["¿Sabes", "por", "qué", "llueve?"]
    toks = tokenize("为什么会下雨？", "zh-CN")
    assert toks[-1].endswith("？") and len(toks) == 6


def test_spoken_words_cjk_is_comparable():
    assert spoken_words("Hola, ¿qué tal?", "es") == 3
    assert 2 < spoken_words("为什么会下雨", "zh") < 5


def test_chunks_respect_max_words_and_sentences():
    toks = tokenize("Esto es una frase bastante larga para probar. Corta.", "es")
    chunks = build_chunks(toks, max_units=4, fits=lambda idx: True)
    assert all(len(c) <= 4 for c in chunks)
    flat = [i for c in chunks for i in c]
    assert flat == list(range(len(toks)))
    # sentence boundary: "probar." ends a chunk
    end_idx = toks.index("probar.")
    assert any(c[-1] == end_idx for c in chunks)


def test_chunks_never_exceed_six_even_if_asked():
    toks = tokenize(" ".join(["palabra"] * 20) + ".", "es")
    chunks = build_chunks(toks, max_units=6, fits=lambda idx: True)
    assert max(len(c) for c in chunks) <= 6


def test_chunks_honour_pixel_fit():
    toks = tokenize("uno dos tres cuatro cinco seis", "es")
    chunks = build_chunks(toks, max_units=6, fits=lambda idx: len(idx) <= 2)
    assert all(len(c) <= 2 for c in chunks)


def test_estimate_marks_monotonic_and_bounded():
    toks = tokenize("Todo empieza con el sol. Calienta el agua.", "es")
    marks = estimate_marks(toks, 0.0, 3.0)
    assert marks[0][0] == 0.0 and abs(marks[-1][1] - 3.0) < 1e-6
    assert all(a[1] <= b[0] + 1e-9 for a, b in zip(marks, marks[1:]))


def test_align_to_script_uses_recognized_times():
    toks = ["Hello,", "world!", "It", "rains."]
    rec = [("hello", 0.0, 0.4), ("world", 0.5, 0.9), ("it", 1.2, 1.3), ("rains", 1.35, 1.8)]
    marks = align_to_script(toks, rec, 0.0, 2.0)
    assert marks[1] == (0.5, 0.9) and marks[3] == (1.35, 1.8)


def test_align_interpolates_missing_words():
    toks = ["In", "2024", "it", "rained"]
    rec = [("in", 0.0, 0.2), ("twenty", 0.25, 0.5), ("twenty-four", 0.5, 0.9), ("it", 1.0, 1.1), ("rained", 1.15, 1.6)]
    marks = align_to_script(toks, rec, 0.0, 2.0)
    assert 0.2 <= marks[1][0] <= marks[1][1] <= 1.0


def test_time_formats_and_colors():
    assert ts_srt(61.5) == "00:01:01,500"
    assert ts_ass(3.25) == "0:00:03.25"
    assert ass_color("#FFE14D") == "&H004DE1FF"


def _spec(**kw):
    base = json.loads((ROOT / "examples" / "es-por-que-llueve" / "video.json").read_text(encoding="utf-8"))
    base.update(kw)
    return base


def test_examples_validate():
    for spec in ROOT.glob("examples/*/video.json"):
        rep = validate(json.loads(spec.read_text(encoding="utf-8")))
        assert rep["ok"], (spec, rep["issues"])


def test_upload_keys_are_rejected():
    rep = validate(_spec(publish=True))
    assert not rep["ok"] and any(i["code"] == "no-upload" for i in rep["issues"])


def test_hashtag_count_enforced():
    rep = validate(_spec(hashtags=["#a1", "#b2"]))
    assert any(i["code"] == "hashtags" for i in rep["issues"])


def test_long_hook_flagged():
    s = _spec()
    s["scenes"][0]["text"] = ("Hoy vamos a hablar durante un buen rato sobre el fascinante y complejo "
                              "fenómeno meteorológico de la lluvia.")
    rep = validate(s)
    assert any(i["code"] in ("hook-length", "hook-greeting") for i in rep["issues"])


def test_voice_language_mismatch():
    rep = validate(_spec(voice={"engine": "edge", "voice": "en-US-AndrewNeural"}))
    assert any(i["code"] == "voice-language" for i in rep["issues"])
