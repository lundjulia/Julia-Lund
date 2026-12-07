#!/usr/bin/env python3
"""Compare our timeline with a reference cut of the same footage.

Usage: eval_events.py expected_events.json timeline.json plan.json words.json [--ref editors.mp4 --ref-words final_words.json
       --out out.mp4 --sheet sheet.png]
Match: same component class (card.screenshot ~ card.screenshot/card.highlight; key.card; stat.icons ~ counter) whose window
contains, or lies within ±1.5 s of, the output time of the expected event's anchor words in OUR cut. Prints recall/precision and,
with --ref, writes a sheet: for each expected event, the reference frame at its anchor words next to ours.
"""
import sys, os, json, argparse, re, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image

CLASS = {"card.screenshot": "card", "card.highlight": "card", "card.text": "card", "key.card": "key", "stat.icons": "stat", "counter": "stat", "chapter": "key", "name.card": "name"}
k = lambda s: re.sub(r"[\W_]+", "", s.lower())

def find_words(words, phrase, key="text"):
    """(start, end) of the first window of words whose joined key equals the phrase's key (phrase may start mid-list)."""
    want = k(phrase); toks = [k(w[key]) for w in words]
    for a in range(len(toks)):
        acc = ""
        for b in range(a, len(toks)):
            acc += toks[b]
            if acc == want: return words[a]["start"], words[b]["end"]
            if len(acc) >= len(want) or not want.startswith(acc): break
    return None

def out_time(plan, t):
    for s in plan["segments"]:
        if s["src_in"] <= t <= s["src_out"]: return s["out_in"] + (t - s["src_in"])
    return None

def grab(video, t, path):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", "scale=-2:720", path], check=True)
    return Image.open(path).convert("RGB")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("expected"); ap.add_argument("timeline"); ap.add_argument("plan"); ap.add_argument("words")
    ap.add_argument("--ref"); ap.add_argument("--ref-words"); ap.add_argument("--out"); ap.add_argument("--sheet"); ap.add_argument("--tol", type=float, default=1.5)
    a = ap.parse_args()
    exp = json.load(open(a.expected)); tl = json.load(open(a.timeline)); plan = json.load(open(a.plan)); fps = tl["fps"]
    words = json.load(open(a.words)); words = words["words"] if isinstance(words, dict) else words
    key = "text" if "text" in words[0] else "word"
    rows = []; used = set()
    for x in exp["events"]:
        src = find_words(words, x["anchor"], key)
        if not src: rows.append((x, None, None, "anchor words not in our transcript")); continue
        t_out = out_time(plan, (src[0] + src[1]) / 2)
        if t_out is None: rows.append((x, src, None, "anchor words cut from our edit")); continue
        cls = CLASS.get(x["component"]); best = None
        for e in tl["events"]:
            if CLASS.get(e["component"]) != cls or e["id"] in used: continue
            s, t = e["start_f"] / fps, e["end_f"] / fps
            d = 0 if s <= t_out <= t else min(abs(s - t_out), abs(t - t_out))
            if d <= a.tol and (best is None or d < best[1]): best = (e, d)
        if best: used.add(best[0]["id"]); rows.append((x, src, t_out, best))
        else: rows.append((x, src, t_out, None))
    hit = [r for r in rows if isinstance(r[3], tuple)]
    recall = len(hit) / len(exp["events"]); precision = len(hit) / max(1, len(tl["events"]))
    print(f"{'expected':6s} {'component':16s} {'ours':6s} {'at (ours)':>9s}  note")
    for x, src, t_out, m in rows:
        if isinstance(m, tuple): print(f"{x['id']:6s} {x['component']:16s} {m[0]['id']:6s} {t_out:9.2f}  match (offset {m[1]:.1f} s)")
        else: print(f"{x['id']:6s} {x['component']:16s} {'-':6s} {(t_out if t_out else 0):9.2f}  {m if isinstance(m, str) else 'MISSING'}")
    print(f"recall {len(hit)}/{len(exp['events'])} = {recall:.0%}   precision {len(hit)}/{len(tl['events'])} = {precision:.0%}   (gate: recall >= 70 %, precision >= 50 %)")
    if a.ref and a.ref_words and a.out and a.sheet:
        rw = json.load(open(a.ref_words)); rk = "word" if "word" in rw[0] else "text"
        tiles = []
        with tempfile.TemporaryDirectory() as td:
            for i, (x, src, t_out, m) in enumerate(rows):
                tr = find_words(rw, x["anchor"], rk); tref = (tr[0] + tr[1]) / 2 if tr else (x["t"][0] + x["t"][1]) / 2
                if x["id"] == "x01": tref = x["t"][0] + 1.0
                A = grab(a.ref, tref, os.path.join(td, f"a{i}.png"))
                B = grab(a.out, (t_out if t_out is not None else 0) if x["id"] != "x01" else 1.0, os.path.join(td, f"b{i}.png"))
                tiles.append((A, B))
        w = tiles[0][0].width + tiles[0][1].width + 24; h = 720
        sheet = Image.new("RGB", (w * len(tiles) // 2 + 12 * (len(tiles) // 2 + 1), 2 * h + 36), (20, 20, 20)) if False else Image.new("RGB", (len(tiles) * (w + 12), h + 24), (20, 20, 20))
        for i, (A, B) in enumerate(tiles):
            x0 = 12 + i * (w + 12); sheet.paste(A, (x0, 12)); sheet.paste(B, (x0 + A.width + 24, 12))
        sheet.save(a.sheet); print("sheet", a.sheet, "(reference frame | ours, per expected event)")
    sys.exit(0 if recall >= 0.7 and precision >= 0.5 else 1)

if __name__ == "__main__":
    main()
