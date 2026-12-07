#!/usr/bin/env python3
"""v2 gates on a composed file. L1 frames = plan.duration*fps (±1 explained by the -t cut); E1 from events_manifest.json;
parity vs a reference render (--ref): same frame count and mean |diff| ≤ --tol on sampled frames outside event windows.

Usage: qc_v2.py out.mp4 plan.json [--manifest events_manifest.json] [--ref final90.mp4] [--tol 4] [--samples 8]
"""
import sys, os, json, argparse, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import numpy as np

def nframes(p):
    return int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip())

def grab(p, n, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p, "-vf", f"select='eq(n\\,{n})'", "-frames:v", "1", "-vsync", "0", out], check=True)
    return np.asarray(Image.open(out).convert("RGB")).astype(np.int16)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("plan"); ap.add_argument("--manifest"); ap.add_argument("--ref"); ap.add_argument("--tol", type=float, default=4.0); ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--shots"); ap.add_argument("--cascade", default=__import__("compose").CASCADE)
    ap.add_argument("--band-top", type=int, default=1270)
    a = ap.parse_args(); plan = json.load(open(a.plan)); fps = plan["fps"]; fails = []
    got = nframes(a.out); want = round(plan["duration"] * fps)
    print(f"L1 frames: got {got}, plan {want}" + ("" if abs(got - want) <= 1 else "  FAIL"))
    if abs(got - want) > 1: fails.append("L1")
    ev = json.load(open(a.manifest)) if a.manifest and os.path.exists(a.manifest) else []
    for e in ev:
        if not e.get("E1"): fails.append(f"E1 {e['id']}")
    print(f"E1 events: {len(ev)} built, {sum(1 for e in ev if e.get('E1'))} ok")
    if a.ref:
        rf = nframes(a.ref); print(f"parity frames: ref {rf}" + ("" if rf == got else "  FAIL")); 
        if rf != got: fails.append("parity-frames")
        busy = [(e["start_f"], e["end_f"]) for e in ev]
        cand = [int(x) for x in np.linspace(5, min(got, rf) - 5, a.samples * 3)]
        picks = [n for n in cand if not any(s - 2 <= n < t + 2 for s, t in busy)][: a.samples]
        with tempfile.TemporaryDirectory() as td:
            diffs = []
            for n in picks:
                x = grab(a.out, n, os.path.join(td, "a.png")); y = grab(a.ref, n, os.path.join(td, "b.png"))
                diffs.append((n, float(np.abs(x - y).mean())))
        worst = max(d for _, d in diffs)
        print("parity pixels (frame, mean|diff|):", [(n, round(d, 2)) for n, d in diffs], "worst", round(worst, 2), "tol", a.tol, "" if worst <= a.tol else "FAIL")
        if worst > a.tol: fails.append("parity-pixels")
    if a.shots:
        import cv2
        det = cv2.CascadeClassifier(a.cascade); worst = []
        for ly in json.load(open(a.shots)).get("layouts", []):
            if ly["type"] != "top-third": continue
            a0, a1 = ly["out_f"]
            for n in (a0 + 8, (a0 + a1) // 2, a1 - 8):
                with tempfile.TemporaryDirectory() as td:
                    f = os.path.join(td, "f.png"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.out, "-vf", f"select='eq(n\\,{n})'", "-frames:v", "1", "-vsync", "0", f], check=True)
                    g = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY)
                boxes = det.detectMultiScale(g, scaleFactor=1.1, minNeighbors=5, minSize=(120, 120))
                for (x, y, w, h) in boxes:
                    if not (250 <= w <= 620 and 200 <= x + w / 2 <= 880 and y < 1150): continue   # hands and rings are not faces
                    if y + h > a.band_top - 10: worst.append((ly["id"], n, int(y + h)))
        print(f"L2c face vs caption band in top-third windows: {'clear' if not worst else 'FAIL ' + str(worst)}")
        if worst: fails.append("L2c")
    print("QC v2:", "PASS" if not fails else "FAIL " + ", ".join(fails))
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
