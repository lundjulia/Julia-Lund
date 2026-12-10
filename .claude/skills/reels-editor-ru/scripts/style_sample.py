#!/usr/bin/env python3
"""Render ONE sample frame of a style, so the owner sees a font / colour / position before it is locked in.

Usage:
  style_sample.py style.json out.png [--frame source.mp4 --t 3.0 | --image still.png | --demo]
                  [--caption "Две строки"] [--highlight 2] [--key "ГЛАВНОЕ СЛОВО"] [--behind] [--mask mask.png]
                  [--guides] [--fontsdir <skill>/assets/fonts]

--frame/--t   a frame of the owner's clip (preferred: the sample is on THEIR footage)
--image       any still; --demo draws a neutral backdrop and a head-and-shoulders silhouette (for style previews)
--caption     caption text (one card, the style's words per card); --highlight N = which word (1-based) gets the highlight
--key         a key card in the key-card font; with --behind it goes BEHIND the person: the person mask is pasted
              back over the letters. The mask comes from --mask, from --demo, or on macOS from Apple Vision
              (v2/scripts/matte.py vision_mask). Without a mask the key card is drawn in front and a warning is printed.
--guides      draws the safe zone and the caption band, for the owner to see the limits.
Look settings are read from style.json (caption_font, font_size, caption_center_y, highlight_color_ass or highlight_color_hex,
key_font, key_colors, behind_speaker.font_px). Unknown fields are ignored.
"""
import sys, os, json, argparse, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)

def font_file(name, fontsdir, explicit=None):
    cands = [explicit, name.replace(" ", "-"), name.replace(" ", "")] if name else [explicit]
    for c in cands:
        if not c: continue
        for ext in ("", ".ttf", ".otf"):
            p = os.path.join(fontsdir, c + ext)
            if os.path.isfile(p): return p
    raise SystemExit(f"font '{name}' not found in {fontsdir} — add it (assets/fonts/README.md) or fix the style")

def ass_to_rgb(bgr):  # ASS colours are BBGGRR
    bgr = bgr.strip("&H").zfill(6)[-6:]
    return (int(bgr[4:6], 16), int(bgr[2:4], 16), int(bgr[0:2], 16))

def hex_rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def cover(img):
    img = img.convert("RGB"); s = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - W) // 2, (img.height - H) // 2
    return img.crop((x, y, x + W, y + H))

def demo_backdrop():
    bg = Image.new("RGB", (W, H)); d = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / H; d.line([(0, y), (W, y)], fill=(int(70 + 40 * k), int(78 + 30 * k), int(92 + 20 * k)))
    d.rectangle([0, int(H * 0.62), W, H], fill=(58, 52, 50))          # a desk / floor
    d.rectangle([760, 300, 960, 900], fill=(96, 104, 118))             # a shelf, so the depth reads
    return bg

def demo_person():
    m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
    d.ellipse([370, 430, 710, 850], fill=255)                          # head
    d.rectangle([480, 800, 600, 960], fill=255)                        # neck
    d.rounded_rectangle([150, 920, 930, H + 200], radius=260, fill=255)  # shoulders and body
    return m.filter(ImageFilter.GaussianBlur(2))

def vision_person(img):
    sys.path.insert(0, os.path.join(SKILL, "v2", "scripts"))
    from matte import vision_mask   # macOS + PyObjC only
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "f.png"); img.save(p)
        return Image.fromarray(vision_mask(p, None)).resize((W, H)).convert("L")

def text_w(draw, s, f): return draw.textlength(s, font=f)

def draw_outlined(d, xy, s, f, fill, edge=3):
    d.text(xy, s, font=f, fill=fill, stroke_width=edge, stroke_fill=(0, 0, 0))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("style"); ap.add_argument("out")
    ap.add_argument("--frame"); ap.add_argument("--t", type=float, default=2.0); ap.add_argument("--image"); ap.add_argument("--demo", action="store_true")
    ap.add_argument("--caption", default="Это пример"); ap.add_argument("--highlight", type=int, default=2)
    ap.add_argument("--key"); ap.add_argument("--behind", action="store_true"); ap.add_argument("--mask")
    ap.add_argument("--guides", action="store_true"); ap.add_argument("--fontsdir", default=os.path.join(SKILL, "assets", "fonts"))
    a = ap.parse_args(); st = json.load(open(a.style))

    person = None
    if a.frame:
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "f.png")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.t), "-i", a.frame, "-frames:v", "1", p], check=True)
            img = cover(Image.open(p))
    elif a.image: img = cover(Image.open(a.image))
    else: img = demo_backdrop(); person = demo_person() if a.demo else None
    if a.demo and person is not None:   # paint the silhouette so the preview shows a "speaker"
        img.paste(Image.new("RGB", (W, H), (34, 30, 32)), (0, 0), person)
    if a.mask: person = Image.open(a.mask).convert("L").resize((W, H))
    base = img.copy(); d = ImageDraw.Draw(img)

    # key card (behind or in front of the person)
    if a.key:
        bs = st.get("behind_speaker", {}) if isinstance(st.get("behind_speaker"), dict) else {}
        kf = ImageFont.truetype(font_file(st.get("key_font", "Montserrat Bold Italic"), a.fontsdir, st.get("key_font_file")), int(bs.get("font_px", 300)))
        cols = [hex_rgb(c) for c in st.get("key_colors", ["#ffffff"])]
        words = a.key.split(); y = int(bs.get("box_top_px", 120))
        for i, w in enumerate(words):
            size = kf.size
            while text_w(d, w, kf) > W - 80 and size > 120:
                size -= 10; kf = ImageFont.truetype(kf.path, size)
            d.text(((W - text_w(d, w, kf)) / 2, y), w, font=kf, fill=cols[i % len(cols)])
            y += int(size * 0.95)
        if a.behind:
            if person is None and not a.demo:
                try: person = vision_person(base)
                except Exception as e: print(f"WARNING: no person mask ({e}); the key card is drawn IN FRONT. Use --mask or run on macOS.")
            if person is not None:
                img.paste(base, (0, 0), person)   # the person goes back over the letters
        d = ImageDraw.Draw(img)

    # caption card
    cf = ImageFont.truetype(font_file(st.get("caption_font", "Montserrat Medium"), a.fontsdir, st.get("caption_font_file")), int(st.get("font_size", 104)))
    hl = hex_rgb(st["highlight_color_hex"]) if "highlight_color_hex" in st else ass_to_rgb(st.get("highlight_color_ass", "00FFFF"))
    words = a.caption.split(); parts = []
    for i, w in enumerate(words):
        is_hl = (i + 1) == a.highlight
        parts.append((w.upper() if is_hl and st.get("highlight_caps", True) else w, hl if is_hl else (255, 255, 255)))
    space = text_w(d, " ", cf); total = sum(text_w(d, w, cf) for w, _ in parts) + space * (len(parts) - 1)
    x = (W - total) / 2; cy = int(st.get("caption_center_y", 1344)); y = cy - cf.size * 0.6
    for w, c in parts:
        draw_outlined(d, (x, y), w, cf, c, edge=max(2, round(cf.size / 40))); x += text_w(d, w, cf) + space
    if total > 680: print(f"WARNING: caption is {total:.0f} px wide, over the 680 px safe width — fewer words per card or a smaller size")

    if a.guides:
        sz = st.get("safe_zone", {"x_min": 120, "x_max": 888, "y_min": 288, "y_max_organic": 1420})
        d.rectangle([sz["x_min"], sz["y_min"], sz["x_max"], sz.get("y_max_organic", 1420)], outline=(255, 80, 80), width=3)
    img.save(a.out); print(a.out)

if __name__ == "__main__":
    main()
