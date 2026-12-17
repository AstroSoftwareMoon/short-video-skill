"""Build burned-in karaoke subtitles (ASS) + SRT/VTT exports from a word timeline."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from common import W, H, ass_color, ass_inline_color, ts_ass, ts_srt
from text_tools import build_chunks, display_token, no_space

HARD_MAX_WORDS = 6  # requirement: never more than 6 words on a line


def line_height_ratio(font_path: Path | None) -> float:
    """libass sizes fonts by ascent+descent (VSFilter rule), not by em.
    Returns (ascent+descent)/em so presets can be written in visual em pixels."""
    try:
        from PIL import ImageFont  # type: ignore
        if font_path and font_path.exists():
            asc, desc = ImageFont.truetype(str(font_path), 1000).getmetrics()
            return max(0.8, min(2.0, (asc + desc) / 1000))
    except Exception:
        pass
    return 1.2


_RATIO_CACHE: dict[str, float] = {}


def calibrate_ratio(font_name: str, font_path: Path | None, fontsdir: Path, work: Path) -> float:
    """Measure how libass maps ASS Fontsize to glyph size for this font.

    Renders 'H' with libass at size 200 and compares its cap height with the
    cap height Pillow reports at 100 px/em. Falls back to font metrics."""
    key = f"{font_name}|{font_path}"
    if key in _RATIO_CACHE:
        return _RATIO_CACHE[key]
    ratio = line_height_ratio(font_path)
    try:
        import subprocess
        from PIL import Image, ImageFont  # type: ignore
        ass = work / "calib.ass"
        png = work / "calib.png"
        ass.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: 600
PlayResY: 600

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: C,{font_name},200,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:01.00,C,,0,0,0,,{{\\pos(300,300)}}H
""", encoding="utf-8")
        fd = str(fontsdir).replace("\\", "/").replace(":", "\\:")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=600x600:d=1", "-vf",
                        f"ass={ass}:fontsdir='{fd}'", "-frames:v", "1", str(png)], check=True, capture_output=True)
        box = Image.open(png).convert("L").point(lambda v: 255 if v > 128 else 0).getbbox()
        if box and font_path and font_path.exists():
            pil = ImageFont.truetype(str(font_path), 100).getbbox("H")
            cap_libass, cap_pil = box[3] - box[1], pil[3] - pil[1]
            if cap_libass > 0 and cap_pil > 0:
                ratio = 200 / (cap_libass / cap_pil * 100)
    except Exception:
        pass
    _RATIO_CACHE[key] = ratio
    return ratio


def make_measurer(font_path: Path | None, em: int) -> Callable[[str], float]:
    """Width in pixels of a string rendered at `em` pixels per em."""
    try:
        from PIL import ImageFont  # type: ignore
        if font_path and font_path.exists():
            font = ImageFont.truetype(str(font_path), em)
            return lambda s: float(font.getlength(s))
    except Exception:  # Pillow missing or font unreadable
        pass
    return lambda s: len(s) * em * 0.62


def esc(text: str) -> str:
    return text.replace("\\", "\u29f5").replace("{", "(").replace("}", ")").replace("\n", " ")


def layout(timeline: list[dict], *, lang: str, style: dict, sub_cfg: dict, safe: dict, font_path: Path | None) -> list[dict]:
    """Return on-screen lines: [{start, end, words:[{text,start,end}], scale}]."""
    size = int(sub_cfg.get("font_size", style["font_size"]))
    upper = bool(sub_cfg.get("uppercase", style["uppercase"]))
    strip = bool(sub_cfg.get("strip_punctuation", True))
    cjk = no_space(lang)
    max_lines = int(sub_cfg.get("max_lines", style.get("max_lines", 2)))
    max_units = int(sub_cfg.get("max_words", style.get("max_words", 5)))
    max_units = max(1, min(HARD_MAX_WORDS, max_units)) if not cjk else int(sub_cfg.get("max_chars", 12))
    joiner = "" if cjk else " "
    measure = make_measurer(font_path, size)
    side = max(safe["left"], safe["right"])
    max_w = W - 2 * side - 2 * style.get("outline", 4) - 20
    growth = style.get("highlight_scale", 100) / 100.0

    lines: list[dict] = []
    for scene in timeline:
        words = scene["words"]
        toks = [display_token(w["text"], strip_punct=strip, uppercase=upper) for w in words]

        def width(idx: list[int]) -> float:
            return measure(joiner.join(toks[i] for i in idx)) * (1 + (growth - 1) / max(1, len(idx)))

        def arrange(idx: list[int]):
            """None = one row; int k = break before idx[k]; False = does not fit."""
            if width(idx) <= max_w:
                return None
            if max_lines < 2 or len(idx) < 2:
                return False
            k = min(range(1, len(idx)), key=lambda k: max(width(idx[:k]), width(idx[k:])))
            return k if max(width(idx[:k]), width(idx[k:])) <= max_w else False

        for chunk in build_chunks([w["text"] for w in words], max_units=max_units,
                                  fits=lambda idx: arrange(idx) is not False):
            ws = [{"text": toks[i], "start": words[i]["start"], "end": words[i]["end"]} for i in chunk]
            brk = arrange(chunk)
            scale = 100
            if brk is False:  # a single very long word: shrink to fit
                brk = None
                scale = max(40, int(100 * max_w / width(chunk)))
            lines.append({"start": ws[0]["start"], "end": ws[-1]["end"], "words": ws, "scale": scale,
                          "joiner": joiner, "break": brk, "scene_end": scene["end"]})
    # Extend each line until the next one starts (no flicker), within its scene, max +0.6 s hold.
    for i, ln in enumerate(lines):
        nxt = lines[i + 1]["start"] if i + 1 < len(lines) else ln["end"] + 0.6
        hold = min(ln["end"] + 0.6, ln["scene_end"] + 0.05) if nxt - ln["end"] > 0.6 else nxt
        ln["end"] = max(ln["end"], min(nxt, hold))
    return lines


def build_ass(lines: list[dict], timeline: list[dict], *, style: dict, sub_cfg: dict, safe: dict,
              font_name: str, title_font_name: str, bold_flag: int, size_ratio: float = 1.0,
              title_ratio: float = 1.0) -> str:
    em = int(sub_cfg.get("font_size", style["font_size"]))
    size = int(round(em * size_ratio))
    title_size = int(round(style["title_size"] * title_ratio))
    y = int(sub_cfg.get("position_y", H - safe["bottom"] - 260))
    cx = W // 2
    title_y = int(sub_cfg.get("title_y", safe["top"] + 90))
    mode = style.get("highlight_mode", "color")
    hl = ass_inline_color(style["highlight"])
    prim = ass_inline_color(style["primary"])
    hl_text = ass_inline_color(style.get("highlight_text", style["primary"]))
    hs = style.get("highlight_scale", 100)
    outline = style.get("outline", 4)

    head = f"""[Script Info]
; Generated by short-video skill
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{font_name},{size},{ass_color(style['primary'])},{ass_color(style['primary'])},{ass_color(style['outline_color'])},{ass_color(style['shadow_color'])},{bold_flag},0,0,0,100,100,1,0,1,{outline},{style['shadow']},5,0,0,0,1
Style: Glow,{font_name},{size},&HFF000000,&HFF000000,{ass_color(style['highlight'])},&HFF000000,{bold_flag},0,0,0,100,100,1,0,1,{outline + 10},0,5,0,0,0,1
Style: Title,{title_font_name},{title_size},{ass_color(style['title_color'])},{ass_color(style['title_color'])},{ass_color(style['title_box'])},&H00000000,{bold_flag},0,0,0,100,100,2,0,3,18,0,8,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev: list[str] = []

    def dlg(layer: int, s: float, e: float, st: str, text: str) -> None:
        if e - s >= 0.01:
            ev.append(f"Dialogue: {layer},{ts_ass(s)},{ts_ass(e)},{st},,0,0,0,,{text}")

    for ln in lines:
        ws, j, sc = ln["words"], ln["joiner"], ln["scale"]
        base = f"\\fscx{sc}\\fscy{sc}" if sc != 100 else ""
        for k, w in enumerate(ws):
            s = ln["start"] if k == 0 else w["start"]
            e = ws[k + 1]["start"] if k + 1 < len(ws) else ln["end"]
            pos = f"\\move({cx},{y + 18},{cx},{y},0,90)" if k == 0 else f"\\pos({cx},{y})"
            fade = "\\fad(60,0)" if k == 0 else ""
            parts = []
            for m, ww in enumerate(ws):
                t = esc(ww["text"])
                if m == k and mode == "color":
                    big = int(hs * sc / 100)
                    parts.append(f"{{\\c{hl}\\fscx{big}\\fscy{big}}}{t}{{\\c{prim}\\fscx{sc}\\fscy{sc}}}")
                elif m == k and mode == "box":
                    parts.append(f"{{\\c{hl_text}\\3c{hl}\\bord{outline + 12}\\blur0.6}}{t}{{\\c{prim}\\3c{ass_inline_color(style['outline_color'])}\\bord{outline}\\blur0}}")
                elif m == k and mode == "glow":
                    big = int(hs * sc / 100)
                    parts.append(f"{{\\c{hl}\\fscx{big}\\fscy{big}}}{t}{{\\c{prim}\\fscx{sc}\\fscy{sc}}}")
                else:
                    parts.append(t)
            dlg(2, s, e, "Sub", f"{{\\an5{pos}{fade}{base}}}" + join_rows(parts, j, ln["break"]))
            if mode == "glow":  # blurred halo behind the active word only
                halo = []
                for m, ww in enumerate(ws):
                    t = esc(ww["text"])
                    big = int(hs * sc / 100)
                    halo.append(f"{{\\3a&H30&\\fscx{big}\\fscy{big}}}{t}{{\\3a&HFF&\\fscx{sc}\\fscy{sc}}}" if m == k else t)
                dlg(1, s, e, "Glow", f"{{\\an5{pos}{fade}{base}\\blur9\\3a&HFF&}}" + join_rows(halo, j, ln["break"]))

    for scene in timeline:
        title = (scene.get("title") or "").strip()
        if not title:
            continue
        t = esc(title.upper() if style.get("uppercase") else title)
        dlg(3, scene["start"], scene["end"], "Title",
            f"{{\\an8\\pos({cx},{title_y})\\fad(80,120)\\fscx70\\fscy70\\t(0,140,\\fscx104\\fscy104)\\t(140,220,\\fscx100\\fscy100)}}{t}")
    return head + "\n".join(ev) + "\n"


def join_rows(parts: list[str], joiner: str, brk, newline: str = "\\N") -> str:
    if not brk:
        return joiner.join(parts)
    return joiner.join(parts[:brk]) + newline + joiner.join(parts[brk:])


def build_srt(lines: list[dict]) -> str:
    out = []
    for i, ln in enumerate(lines, 1):
        text = join_rows([w["text"] for w in ln["words"]], ln["joiner"], ln["break"], "\n")
        out.append(f"{i}\n{ts_srt(ln['start'])} --> {ts_srt(ln['end'])}\n{text}\n")
    return "\n".join(out)


def build_vtt(lines: list[dict]) -> str:
    body = build_srt(lines)
    cues = [c.split("\n", 1)[1] for c in body.split("\n\n") if c.strip()]
    return "WEBVTT\n\n" + "\n\n".join(c.replace(",", ".", 2) if "-->" in c.split("\n")[0] else c for c in cues) + "\n"
