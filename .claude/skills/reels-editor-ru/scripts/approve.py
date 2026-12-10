#!/usr/bin/env python3
"""Record the owner's approval of a storyboard. Without it, render.py and qc.py refuse to run.

Usage: approve.py storyboard.md ["what the owner said"]

Run this ONLY after the owner has seen the storyboard and said yes in their own words. It writes
approved.json with the storyboard's checksum, so if the storyboard changes afterwards the approval
no longer matches and has to be asked for again.
"""
import sys, json, hashlib, time, os

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sb = sys.argv[1]
    said = sys.argv[2] if len(sys.argv) > 2 else ""
    if not os.path.exists(sb):
        raise SystemExit(f"no storyboard at {sb}: build and send the storyboard first")
    rec = {"storyboard": os.path.basename(sb), "sha256": sha(sb),
           "approved_at": time.strftime("%Y-%m-%d %H:%M:%S"), "owner_said": said,
           "also_shown": {f: sha(f) for f in ("storyboard.png", "cut_table.md") if os.path.exists(f)}}
    json.dump(rec, open("approved.json", "w"), indent=1)
    print("approved:", json.dumps(rec, indent=1))
    if not said:
        print("note: no quote recorded. Put the owner's own words in, so the report shows what was approved.")

if __name__ == "__main__":
    main()
