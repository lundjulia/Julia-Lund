#!/usr/bin/env python3
"""Face-aware placement for title/steps cards: text must never sit on the face.

Usage: place_titles.py source_cfr.mp4 plan.json titles.json style.json cascade.xml
For every title window (output time) sample 5 frames of the SOURCE footage that is on screen then,
detect the face box, and pick the vertical slot (top band or lower band) that does not intersect the
face (with margin). Writes the chosen "y" back into titles.json and a face summary into faces.json.
Stills windows (broll) have no face: titles over stills keep their given y.
"""
import sys, json, subprocess, os, tempfile
import numpy as np, cv2

def out_to_src(plan, t):
    for s in plan["segments"]:
        if s["out_in"] <= t <= s["out_out"]:
            return s["src_in"] + (t - s["out_in"])
    return None

def main():
    video, plan_p, titles_p, style_p, cascade_p = sys.argv[1:6]
    plan = json.load(open(plan_p)); titles = json.load(open(titles_p)); st = json.load(open(style_p))
    broll_p = os.path.join(os.path.dirname(os.path.abspath(titles_p)), "broll.json")
    stills = json.load(open(broll_p)) if os.path.exists(broll_p) else []
    det = cv2.CascadeClassifier(cascade_p); tmp = tempfile.mkdtemp(); faces_out = []
    sz = st["safe_zone"]; cap_top = st["caption_center_y"] - int(st["font_size"] * 1.4)
    for t in titles:
        covered_by_still = any(b["start"] <= (t["start"] + t["end"]) / 2 <= b["end"] for b in stills)
        if covered_by_still:
            faces_out.append({"text": t["text"], "placement": "over still, kept y", "y": t.get("y")}); continue
        boxes = []
        for k in range(5):
            ot = t["start"] + (t["end"] - t["start"]) * (k + 0.5) / 5
            srt = out_to_src(plan, ot)
            if srt is None:
                continue
            fp = os.path.join(tmp, "f.png")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{srt:.3f}", "-i", video, "-frames:v", "1", "-vf", "scale=540:960", fp], check=True)
            g = cv2.cvtColor(cv2.imread(fp), cv2.COLOR_BGR2GRAY)
            f = det.detectMultiScale(g, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80))
            if len(f):
                x, y, w, h = max(f, key=lambda b: b[2] * b[3])
                boxes.append((y * 2, (y + h) * 2))   # back to 1080x1920 scale
        if not boxes:
            faces_out.append({"text": t["text"], "placement": "no face found, kept y", "y": t.get("y")}); continue
        face_top = min(b[0] for b in boxes) - 160; face_bot = max(b[1] for b in boxes) + 150   # margin: hair above, chin + neck below (the cascade box stops at the chin)
        n_lines = 1 + len(t.get("steps", [])) + (1 if t.get("sub") else 0)
        block_h = st["title_size"] * 0.9 + (n_lines - 1) * int(st["font_size"] * 1.25) + 20
        # candidate slots: top band under the safe-zone top, and the lower band above the captions
        top_y = sz["y_min"] + 40; lower_y = cap_top - block_h - 10
        def free(y0):
            return y0 + block_h < face_top or y0 > face_bot
        if free(top_y):
            y = top_y; where = "top"
        elif free(lower_y):
            y = lower_y; where = "lower"
        else:
            # neither band is free: take the lower band but start it right under the face margin, even if
            # it has to sit closer to the captions than usual
            y = max(face_bot, lower_y - 0); where = "lower, pushed under the face (tight to captions)"
        t["y"] = int(y)
        faces_out.append({"text": t["text"], "face_top": int(face_top + 140), "face_bot": int(face_bot - 60), "placement": where, "y": int(y)})
        print(f"{t['text']!r}: face y {int(face_top+140)}-{int(face_bot-60)} → {where} at y={int(y)}")
    json.dump(titles, open(titles_p, "w"), indent=1)
    json.dump(faces_out, open(os.path.join(os.path.dirname(os.path.abspath(titles_p)), "faces.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
