#!/usr/bin/env python3
"""Look before choosing: probe every downloaded B-roll candidate and tile 5 frames per clip into labelled sheets.
File names lie (a clip named "..._Kids_0094" held no kids at all). Also writes probe.tsv: name, duration, width, height, rotation,
and whether the clip is VERTICAL once rotation is applied (the vertical-only rule).

Usage: broll_strips.py broll_dir out_prefix      -> out_prefix_1.png, out_prefix_2.png ..., broll_dir/probe.tsv
       broll_strips.py --inpoints clip.mov out.png [--from S] [--fps 1]   -> one frame per second to pick an in-point
"""
import sys, os, glob, subprocess
from PIL import Image, ImageDraw, ImageFont

def probe(f):
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip() or 0)
    wh = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip().strip(",").split(",")
    rot = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream_side_data=rotation", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip().strip(",").split("\n")[0]
    w, h = int(wh[0]), int(wh[1]); r = int(float(rot)) if rot.strip("-").isdigit() else 0
    vertical = (h > w) != (abs(r) == 90)
    return d, w, h, r, vertical

def main():
    if sys.argv[1] == "--inpoints":
        clip, out = sys.argv[2], sys.argv[3]; args = sys.argv[4:]
        start = args[args.index("--from") + 1] if "--from" in args else "0"
        fps = args[args.index("--fps") + 1] if "--fps" in args else "1"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", start, "-i", clip, "-vf", f"fps={fps},scale=-2:300,drawtext=text='%{{pts\\:hms}}':x=4:y=4:fontsize=22:fontcolor=yellow:box=1:boxcolor=black@0.5,tile=14x1", "-frames:v", "1", out])
        print(out); return
    d, prefix = sys.argv[1], sys.argv[2]
    files = sorted(glob.glob(os.path.join(d, "*.mov")) + glob.glob(os.path.join(d, "*.MOV")) + glob.glob(os.path.join(d, "*.mp4")) + glob.glob(os.path.join(d, "*.MP4")))
    thumbs = os.path.join(d, "thumbs"); os.makedirs(thumbs, exist_ok=True)
    rows = []
    with open(os.path.join(d, "probe.tsv"), "w") as tsv:
        tsv.write("name\tduration_s\twidth\theight\trotation\tvertical\n")
        for f in files:
            n = os.path.splitext(os.path.basename(f))[0]
            dur, w, h, r, vert = probe(f)
            tsv.write(f"{n}\t{dur:.2f}\t{w}\t{h}\t{r}\t{'yes' if vert else 'NO'}\n")
            t = os.path.join(thumbs, n + ".jpg")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf", f"fps=1/{max(0.2, dur/5):.3f},scale=-2:220,tile=5x1", "-frames:v", "1", t])
            if os.path.exists(t):
                rows.append((f"{n}  {dur:.1f}s  {'vertical' if vert else 'HORIZONTAL'}", Image.open(t)))
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20)
    except Exception:
        font = ImageFont.load_default()
    W = max((im.width for _, im in rows), default=1000); H = 220; per = 16
    for s in range(0, len(rows), per):
        chunk = rows[s:s + per]
        sheet = Image.new("RGB", (W, len(chunk) * (H + 26)), "black"); dr = ImageDraw.Draw(sheet)
        for k, (label, im) in enumerate(chunk):
            y = k * (H + 26); dr.text((4, y + 2), label, fill="yellow", font=font); sheet.paste(im, (0, y + 26))
        sheet.save(f"{prefix}_{s // per + 1}.png")
    print(f"{len(rows)} clips -> {prefix}_*.png and {os.path.join(d, 'probe.tsv')}")

if __name__ == "__main__":
    main()
