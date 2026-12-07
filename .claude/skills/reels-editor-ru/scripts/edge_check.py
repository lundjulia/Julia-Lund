#!/usr/bin/env python3
"""Prove every B-roll window of a render switches exactly on its frame (the one-frame flash / one-frame-late bugs).

Usage: edge_check.py final_raw.mp4 plan.json broll.json [--strip out.png]
For each window start and end: decode 3 frames either side, compute the mean frame-to-frame difference, and require that
the only large change (≥ 50 % of the largest in the 6-frame window, hard cuts of the plan excluded) sits on the edge
frame. --strip writes the frames as a labelled contact strip for a human look. Exit 1 on any failure.
"""
import sys, json, subprocess, tempfile, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def main():
    video, plan_p, broll_p = sys.argv[1:4]
    args = sys.argv[4:]
    strip = args[args.index("--strip") + 1] if "--strip" in args else None
    plan = json.load(open(plan_p)); b = json.load(open(broll_p)); fps = plan.get("fps", 30)
    hard = {round(s["out_in"] * fps) for s in plan["segments"] if s["cut_type"] == "hard"}
    tmp = tempfile.mkdtemp(); rows = []; bad = []
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 16)
    except Exception:
        font = ImageFont.load_default()
    for k, w in enumerate(b):
        for edge in ("start", "end"):
            fr = round(w[edge] * fps); arrs = {}; ims = {}
            for n in range(fr - 3, fr + 3):
                out = os.path.join(tmp, f"{k}_{edge}_{n}.jpg")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"select='eq(n\\,{n})',scale=-2:240", "-frames:v", "1", "-vsync", "0", out])
                if not os.path.exists(out):
                    continue
                ims[n] = Image.open(out); arrs[n] = np.asarray(ims[n].convert("L")).astype(float)
            diffs = {n: np.abs(arrs[n] - arrs[n - 1]).mean() for n in range(fr - 2, fr + 3) if n in arrs and n - 1 in arrs}
            if not diffs:
                bad.append((k + 1, edge, fr, "no frames")); continue
            big = [n for n, v in diffs.items() if v >= 0.5 * max(diffs.values()) and (n == fr or n not in hard)]
            ok = big == [fr]
            if not ok:
                bad.append((k + 1, edge, fr, {n: round(v, 1) for n, v in diffs.items()}))
            if strip:
                row = Image.new("RGB", (6 * 150 + 200, 270), "black"); d = ImageDraw.Draw(row)
                d.text((4, 4), f"{k+1} {edge} {w[edge]:.3f}s frame {fr} {'OK' if ok else 'CHECK'}", fill="yellow" if ok else "red", font=font)
                for i, n in enumerate(range(fr - 3, fr + 3)):
                    if n in ims:
                        row.paste(ims[n], (200 + i * 150, 25)); d.text((200 + i * 150, 255), f"n={n}", fill="white", font=font)
                rows.append(row)
    if strip and rows:
        sheet = Image.new("RGB", (1100, len(rows) * 270), "black")
        for i, r in enumerate(rows):
            sheet.paste(r, (0, i * 270))
        sheet.save(strip)
    n = 2 * len(b)
    print(f"EDGE CHECK {'PASS' if not bad else 'FAIL'}: {n - len(bad)}/{n} B-roll edges switch exactly on their frame" + (f"; failures: {bad}" if bad else ""))
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
