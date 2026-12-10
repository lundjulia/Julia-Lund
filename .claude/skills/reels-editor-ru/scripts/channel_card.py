#!/usr/bin/env python3
"""Compose a YouTube-channel card (960x1280 PNG) from downloaded channel assets.
Usage: channel_card.py assets_dir out.png --name "Channel Name" --handle "@channelhandle" --subs "120K subscribers" --font FONT.ttf [--titles t1.json]
assets_dir must contain banner.png, avatar.png, thumb_*.jpg
"""
import sys, os, glob, json
from PIL import Image, ImageDraw, ImageFont, ImageOps

def arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default

def main():
    d, out = sys.argv[1:3]
    name, handle, subs = arg("--name", ""), arg("--handle", ""), arg("--subs", "")
    font_p = arg("--font"); titles = json.load(open(arg("--titles"))) if arg("--titles") else {}
    W, H = 960, 1000
    card = Image.new("RGB", (W, H), (15, 15, 15))
    banner = Image.open(os.path.join(d, "banner.png")).convert("RGB")
    banner = ImageOps.fit(banner, (W, 300), centering=(0.5, 0.5))
    card.paste(banner, (0, 0))
    av = Image.open(os.path.join(d, "avatar.png")).convert("RGB").resize((200, 200))
    mask = Image.new("L", (200, 200), 0); ImageDraw.Draw(mask).ellipse([0, 0, 199, 199], fill=255)
    ring = Image.new("RGB", (212, 212), (15, 15, 15)); ringmask = Image.new("L", (212, 212), 0); ImageDraw.Draw(ringmask).ellipse([0, 0, 211, 211], fill=255)
    card.paste(ring, (40, 220), ringmask); card.paste(av, (46, 226), mask)
    dr = ImageDraw.Draw(card)
    f1 = ImageFont.truetype(font_p, 52); f2 = ImageFont.truetype(font_p, 30); f3 = ImageFont.truetype(font_p, 28)
    dr.text((270, 330), name, font=f1, fill=(255, 255, 255))
    dr.text((270, 395), f"{handle}  ·  {subs}", font=f2, fill=(170, 170, 170))
    # subscribe pill
    dr.rounded_rectangle([270, 445, 470, 495], radius=25, fill=(255, 255, 255)); dr.text((300, 456), "Subscribe", font=f3, fill=(0, 0, 0))
    y = 540
    for t in sorted(glob.glob(os.path.join(d, "thumb_*.jpg")))[:2]:
        th = ImageOps.fit(Image.open(t).convert("RGB"), (420, 236)); th = ImageOps.expand(th, border=0)
        m = Image.new("L", th.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, th.size[0] - 1, th.size[1] - 1], radius=18, fill=255)
        card.paste(th, (40, y), m)
        vid = os.path.basename(t)[6:-4]; title = titles.get(vid, "")
        # wrap title to ~3 lines
        words = title.split(); lines = []; cur = ""
        for w in words:
            if dr.textlength(cur + " " + w, font=f3) > 450: lines.append(cur.strip()); cur = w
            else: cur += " " + w
        if cur: lines.append(cur.strip())
        for k, l in enumerate(lines[:3]):
            dr.text((485, y + 10 + k * 36), l, font=f3, fill=(235, 235, 235))
        y += 236 + 26
    card.save(out); print("card ->", out)

if __name__ == "__main__":
    main()
