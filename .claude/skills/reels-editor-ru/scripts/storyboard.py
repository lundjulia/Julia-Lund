#!/usr/bin/env python3
"""Storyboard image for approval BEFORE any render: one row per beat with the source frame at that moment, the
B-roll frame at its in-point, the title(s) on screen and the caption cards.

Usage: storyboard.py plan.json captions_cards.json broll.json titles.json source_cfr.mp4 storyboard.png [--extra beats.json]
beats.json (optional): [{"t0": out_s, "t1": out_s, "label": "why this beat matters"}] for moments without B-roll
(the opening on the speaker, a key card, the ending) that the reviewer should see.
"""
import sys, json, subprocess, tempfile, os
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import ui
from PIL import Image, ImageDraw, ImageFont

def main():
    plan_p, cards_p, broll_p, titles_p, src, out = sys.argv[1:7]
    args = sys.argv[7:]
    extra = json.load(open(args[args.index("--extra") + 1])) if "--extra" in args else []
    plan = json.load(open(plan_p)); cards = json.load(open(cards_p)); broll = json.load(open(broll_p)); titles = json.load(open(titles_p))
    tmp = tempfile.mkdtemp()
    def src_t(t):
        for s in plan["segments"]:
            if s["out_in"] <= t < s["out_out"]:
                return s["src_in"] + (t - s["out_in"])
        return plan["segments"][-1]["src_out"] - 0.1
    def frame(path, t, h=480):
        o = os.path.join(tmp, f"f_{abs(hash((path, t)))}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", path, "-frames:v", "1", "-vf", f"scale=-2:{h}", o])
        return Image.open(o)
    def caps(a, b):
        return " | ".join(c["text"] for c in cards if c["start"] < b and c.get("end_shown", c["end"]) > a)
    beats = [dict(t0=0.0, t1=broll[0]["start"] if broll else 2.5, label=ui.t("opens_on_speaker"), broll=None)]
    for b in broll:
        beats.append(dict(t0=b["start"], t1=b["end"], label=(ui.t("optional") if b.get("optional") else "") + b.get("why", b["file"]) + (f"  [{b['source_url']}]" if b.get("source_url") else ""), broll=b))
    for e in extra:
        beats.append(dict(t0=e["t0"], t1=e["t1"], label=e["label"], broll=None))
    beats.sort(key=lambda x: x["t0"])
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 22); small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 18)
    except Exception:
        font = small = ImageFont.load_default()
    H = 480; rows = []
    for k, b in enumerate(beats):
        row = Image.new("RGB", (1500, H + 10), "black"); d = ImageDraw.Draw(row)
        sf = frame(src, src_t(b["t0"] + 0.05)); row.paste(sf, (0, 5)); x = sf.width + 10
        if b["broll"]:
            bf = frame(b["broll"]["file"], b["broll"].get("in", 0.0) + 0.05)
            if bf.width > 400:
                bf = bf.resize((400, int(bf.height * 400 / bf.width)))
            row.paste(bf, (x, 5)); x += bf.width + 10
        tt = [t for t in titles if t["start"] < b["t1"] and t["end"] > b["t0"]]
        lines = [f"{k+1:02d}  out {b['t0']:6.2f}–{b['t1']:6.2f} s  (source {src_t(b['t0']):.1f} s)", b["label"]]
        if tt:
            lines.append(ui.t("title") + " / ".join(t["text"] + (" — " + t["sub"] if t.get("sub") else "") + f" y={t.get('y')}" for t in tt))
        lines.append(ui.t("captions") + caps(b["t0"], b["t1"]))
        y = 8
        for i, l in enumerate(lines):
            cur = ""
            for w in l.split():
                if d.textlength(cur + " " + w, font=small) > 1500 - x - 10:
                    d.text((x, y), cur, fill="yellow" if i == 0 else "white", font=font if i == 0 else small); y += 26; cur = w
                else:
                    cur = (cur + " " + w).strip()
            d.text((x, y), cur, fill="yellow" if i == 0 else "white", font=font if i == 0 else small); y += 30
        rows.append(row)
    sheet = Image.new("RGB", (1500, sum(r.height for r in rows)), "black"); y = 0
    for r in rows:
        sheet.paste(r, (0, y)); y += r.height
    sheet.save(out); print(f"{out}: {len(beats)} beats")

if __name__ == "__main__":
    main()
