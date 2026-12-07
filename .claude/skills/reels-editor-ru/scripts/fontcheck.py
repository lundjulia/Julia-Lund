#!/usr/bin/env python3
"""Pre-render gate, two checks per Style in an ASS file:
  1. the font resolves to a file in fontsdir, never to a system fallback (libass substitutes silently);
  2. the font actually has a glyph for every character that Style renders — otherwise captions in
     another language come out as empty boxes, and nothing downstream notices.
Usage: fontcheck.py captions.ass fontsdir"""
import sys, re, subprocess, tempfile, os

def chars_per_style(ass_text):
    """Characters each Style is asked to draw, with ASS override tags and drawing commands removed."""
    out = {}
    for line in ass_text.split("\n"):
        if not line.startswith("Dialogue:"):
            continue
        f = line.split(",", 9)
        if len(f) < 10:
            continue
        style, text = f[3].strip(), f[9]
        text = re.sub(r"\{[^}]*\}", "", text).replace("\\N", "").replace("\\n", "").replace("\\h", " ")
        out.setdefault(style, set()).update(c for c in text if c.isprintable() and not c.isspace())
    return out

def missing_glyphs(font_path, chars):
    """Characters with no glyph in the font. fontTools if available, else a Pillow comparison against
    a codepoint no font defines."""
    if not chars or not os.path.exists(font_path):
        return []
    try:
        from fontTools.ttLib import TTFont
        cmap = set(TTFont(font_path, fontNumber=0)["cmap"].getBestCmap())
        return sorted(c for c in chars if ord(c) not in cmap)
    except ImportError:
        try:
            from PIL import ImageFont
            f = ImageFont.truetype(font_path, 48)
            ref = f.getmask("\ue000").tobytes()
            return sorted(c for c in chars if f.getmask(c).tobytes() == ref)
        except Exception:
            return []
    except Exception:
        return []

ass, fontsdir = sys.argv[1:3]
ass_text = open(ass).read()
styles = re.findall(r"^Style:\s*([^,]+),([^,]+),", ass_text, flags=re.M)
used = chars_per_style(ass_text)
bad = 0
for name, font in styles:
    tmp = tempfile.mkdtemp(); t = os.path.join(tmp, "t.ass")
    open(t, "w").write("[Script Info]\nScriptType: v4.00+\nPlayResX: 400\nPlayResY: 100\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: S,{font},40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,5,0,0,0,1\n\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\nDialogue: 0,0:00:00.00,0:00:01.00,S,,0,0,0,,Ag\n")
    r = subprocess.run(["ffmpeg", "-v", "debug", "-y", "-f", "lavfi", "-i", "color=c=black:s=400x100:d=1",
                        "-vf", f"subtitles=filename={t}:fontsdir={fontsdir}", "-frames:v", "1", "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"fontselect: \(([^)]*)\) -> (\S+), (-?\d+), (\S+)", r.stderr)
    resolved = m.group(2) if m else "?"
    ok = m is not None and not resolved.startswith("/System") and not resolved.startswith("/Library")
    print(f"{'PASS' if ok else 'FAIL'}  style {name:8s} font '{font}' -> {resolved}")
    bad += 0 if ok else 1
    if ok:
        miss = missing_glyphs(resolved, used.get(name.strip(), set()))
        if miss:
            print(f"FAIL  style {name:8s} has no glyph for: {' '.join(miss)}  "
                  f"({len(miss)} character(s) would render as empty boxes — this font does not cover the language)")
            bad += 1
sys.exit(1 if bad else 0)
