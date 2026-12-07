#!/usr/bin/env python3
"""Edge gate: speech energy in the SOURCE just outside every cut point means the cut landed inside a word.
Usage: qc_edges.py plan.json energy.json   (energy.json = 20 ms RMS of the source audio)
For each segment: in-edge = max RMS in the 60 ms BEFORE src_in; out-edge = max RMS in the 60 ms AFTER src_out.
Flag when that energy is within 12 dB of the loudest 100 ms inside the segment edge (i.e. speech, not room tone)."""
import sys, json
import numpy as np
plan = json.load(open(sys.argv[1])); e = json.load(open(sys.argv[2])); db = np.array(e["rms_db"]); hop = e["hop"]
def mx(t0, t1):
    a, b = max(0, int(t0 / hop)), min(len(db), int(t1 / hop) + 1)
    return float(db[a:b].max()) if b > a else -99.0
bad = 0; rows = []
for s in plan["segments"]:
    out_in, out_out = s["out_in"], s["out_out"]
    # a cut is "inside continuous voice" when both sides of the cut point are voiced
    quiet = e["floor_db"] + 12
    pre = mx(s["src_in"] - 0.06, s["src_in"]); at_in = mx(s["src_in"], s["src_in"] + 0.04)
    post = mx(s["src_out"], s["src_out"] + 0.06); at_out = mx(s["src_out"] - 0.04, s["src_out"])
    first = mx(s["src_in"], s["src_in"] + 0.30); last = mx(s["src_out"] - 0.30, s["src_out"])   # adjacent word peaks
    in_clip = s["cut_type"] != "start" and pre > quiet and at_in > quiet and pre > first - 12
    out_clip = post > quiet and at_out > quiet and post > last - 12
    flag = in_clip or out_clip; bad += flag
    rows.append({"k": s["k"], "out_in": out_in, "in_clip": bool(in_clip), "out_clip": bool(out_clip), "pre_db": round(pre, 1), "post_db": round(post, 1)})
    if flag:
        print(f"FLAG seg {s['k']:2d} @ {out_in:7.2f}s {s['cut_type']:10s} {'IN: speech %.0f dB right before cut-in' % pre if in_clip else ''} {'OUT: speech %.0f dB right after cut-out' % post if out_clip else ''} | {s['text'][:40]}")
json.dump(rows, open("qc_edges.json", "w"), indent=1)
print(f"EDGE GATE {'PASS' if bad == 0 else 'FAIL'}: {bad} of {len(plan['segments'])} segments have speech energy outside the cut")
