#!/usr/bin/env python3
"""Numbered, timecoded contact sheet with the safe zone drawn, plus a 'cuts' sheet with the frame
before and after every hard cut.

Usage: sheet.py final.mp4 plan.json style.json sheet.png cuts.png [--every 4]
"""
import sys, json, subprocess, os, tempfile
from PIL import Image, ImageDraw, ImageFont

def frame(video, t, path, w=360):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", f"scale={w}:-1", path], check=True)
    return Image.open(path).convert("RGB")

def label(im, text, font, color=(255, 255, 0)):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 10 + 7 * len(text), 22], fill=(0, 0, 0))
    d.text((4, 3), text, fill=color, font=font)
    return im

def main():
    video, plan_p, style_p, out_sheet, out_cuts = sys.argv[1:6]
    every = float(sys.argv[sys.argv.index("--every") + 1]) if "--every" in sys.argv else 4.0
    plan = json.load(open(plan_p)); st = json.load(open(style_p)); sz = st["safe_zone"]
    tmp = tempfile.mkdtemp(); font = ImageFont.load_default()
    dur = plan["duration"]; W = 360; H = 640; cols = 5
    times = [i * every for i in range(int(dur // every) + 1)]
    rows = (len(times) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * W, rows * H), (20, 20, 20))
    for n, t in enumerate(times):
        im = frame(video, min(t, dur - 0.05), os.path.join(tmp, f"f{n}.png"), W).resize((W, H))
        d = ImageDraw.Draw(im)
        s = W / 1080
        d.rectangle([sz["x_min"] * s, sz["y_min"] * s, sz["x_max"] * s, sz["y_max_organic"] * s], outline=(255, 0, 0), width=1)
        d.line([0, sz["y_max_ads"] * s, W, sz["y_max_ads"] * s], fill=(255, 120, 0), width=1)
        label(im, f"#{n} {t:6.1f}s", font)
        sheet.paste(im, ((n % cols) * W, (n // cols) * H))
    sheet.save(out_sheet)
    # cuts sheet: last frame before / first frame after each hard cut (and big pause trims)
    cuts = [s for s in plan["segments"] if s["cut_type"] == "hard"]
    if cuts:
        cs = Image.new("RGB", (2 * W * min(len(cuts), 4), H * ((len(cuts) + 3) // 4)), (20, 20, 20))
        for n, s in enumerate(cuts):
            a = frame(video, max(0, s["out_in"] - 1 / 30), os.path.join(tmp, f"ca{n}.png"), W).resize((W, H))
            b = frame(video, s["out_in"] + 1 / 30, os.path.join(tmp, f"cb{n}.png"), W).resize((W, H))
            label(a, f"cut {n} before {s['out_in']:.2f}s", font); label(b, f"after  punch {s['punch']}", font)
            x = (n % 4) * 2 * W; y = (n // 4) * H
            cs.paste(a, (x, y)); cs.paste(b, (x + W, y))
        cs.save(out_cuts)
    print(f"sheet: {len(times)} frames -> {out_sheet}; cuts: {len(cuts)} -> {out_cuts}")

if __name__ == "__main__":
    main()
