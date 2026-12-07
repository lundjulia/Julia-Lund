#!/usr/bin/env python3
"""Carry B-roll windows and title cards from one plan to another (e.g. the 105 s plan -> the 90 s plan).
Output times are mapped to source time with the OLD plan and back to output time with the NEW plan; a window edge that
falls inside a region the new plan cut is clamped to the nearest kept point and reported.

Usage: remap_windows.py old_plan.json new_plan.json file.json [file2.json ...]   (files are rewritten in place)
"""
import sys, json

def out2src(p, t):
    for s in p["segments"]:
        if s["out_in"] - 1e-6 <= t <= s["out_out"] + 1e-6:
            return s["src_in"] + (t - s["out_in"])
    raise SystemExit(f"out time {t} is not in the old plan")

def src2out(p, t):
    best = None
    for s in p["segments"]:
        if s["src_in"] - 1e-6 <= t <= s["src_out"] + 1e-6:
            return s["out_in"] + (t - s["src_in"]), True
        for es, eo in ((s["src_in"], s["out_in"]), (s["src_out"], s["out_out"])):
            if best is None or abs(es - t) < best[0]:
                best = (abs(es - t), eo)
    return best[1], False

def main():
    old = json.load(open(sys.argv[1])); new = json.load(open(sys.argv[2]))
    for f in sys.argv[3:]:
        items = json.load(open(f))
        for it in items:
            (ns, oks), (ne, oke) = src2out(new, out2src(old, it["start"])), src2out(new, out2src(old, it["end"]))
            if not (oks and oke):
                print(f"  clamped (touched a cut): {it.get('text') or it.get('file')} {it['start']:.2f}-{it['end']:.2f} -> {ns:.2f}-{ne:.2f}")
            it["start"], it["end"] = round(ns, 3), round(ne, 3)
        items = [it for it in items if it["end"] - it["start"] >= 0.5]   # a window squeezed below 0.5 s is dropped
        json.dump(items, open(f, "w"), indent=1)
        print(f"{f}: {len(items)} items remapped (new duration {new['duration']} s)")

if __name__ == "__main__":
    main()
