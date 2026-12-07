#!/usr/bin/env python3
"""Merge the per-piece transcripts (verbatim: fillers, restarts) with the whole-clip transcript (context:
correct words, casing, punctuation) into one text per run, ready for forced alignment.

Usage: merge_text.py runs.json full_transcript.txt runs_merged.json
Rules per difflib opcode on normalised tokens (a = whole clip, b = pieces):
  equal                     -> whole-clip token (casing/punctuation)
  replace, equal length     -> whole-clip token (a short piece misheard out of context: "now" -> "No.")
  replace, unequal length   -> piece tokens (what is audibly there)
  insert (piece only)       -> piece tokens (fillers, restarts the whole-clip pass dropped)
  delete (whole-clip only)  -> whole-clip tokens, ≤ 4 at a time, into the run of the next piece token
                               (words a short piece lost: "it is")
"""
import sys, json, re, difflib, os

key = lambda s: re.sub(r"[\W_]+", "", s.lower())           # any script: \w is Unicode
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lang
FILLERS = {key(f) for f in lang.fillers()}                  # the clip's language, see scripts/lang.py

def main():
    runs_p, full_p, out = sys.argv[1:4]
    runs = json.load(open(runs_p))["runs"]
    piece = []  # (token, run index)
    for r in runs:
        for t in r["text"].split():
            piece.append((t, r["i"]))
    full = open(full_p).read().split()
    a = [key(t) for t in full]; b = [key(t) for t, _ in piece]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    merged = {r["i"]: [] for r in runs}
    stats = {"equal": 0, "fixed": 0, "kept_piece": 0, "restored": 0}
    merge_with_prev = set(); equal_hits = {r["i"]: 0 for r in runs}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for i, j in zip(range(i1, i2), range(j1, j2)):
                merged[piece[j][1]].append(full[i]); stats["equal" if tag == "equal" else "fixed"] += 1
                if tag == "equal":
                    equal_hits[piece[j][1]] += 1
                if tag == "replace":
                    print(f"  fixed {piece[j][0]!r} -> {full[i]!r} (run {piece[j][1]})")
        elif (tag == "replace" and i2 - i1 <= 3 and j2 - j1 <= 3 and not any(key(piece[j][0]) in FILLERS for j in range(j1, j2))
              and (difflib.SequenceMatcher(a="".join(a[i1:i2]), b="".join(b[j1:j2])).ratio() >= 0.4
                   or (j2 - j1 == 1 and len(b[j1]) <= 4))):   # a lone short function word misheard ("And" for "into a")
            # a short mishearing out of context ("It's a topic." for "is to"): the whole clip had the context
            rid = piece[j1][1]
            merged[rid].extend(full[i1:i2]); stats["fixed"] += i2 - i1
            print(f"  fixed {' '.join(piece[j][0] for j in range(j1, j2))!r} -> {' '.join(full[i1:i2])!r} (run {rid})")
        elif tag in ("replace", "insert"):
            for j in range(j1, j2):
                merged[piece[j][1]].append(piece[j][0]); stats["kept_piece"] += 1
        elif tag == "delete":
            if j1 >= len(piece):
                print(f"  (ignored trailing whole-clip words after the last piece: {' '.join(full[i1:i2])!r})"); continue
            if i2 - i1 <= 4:
                rid = piece[j1][1] if j1 < len(piece) else piece[-1][1]
                merged[rid].extend(full[i1:i2]); stats["restored"] += i2 - i1
                merge_with_prev.add(rid)   # the lost words straddle the split: give the aligner both pieces
                print(f"  restored {' '.join(full[i1:i2])!r} into run {rid} (merged with the previous run)")
            else:
                print(f"  (left out {i2 - i1} whole-clip words with no audio piece: {' '.join(full[i1:i1+6])!r} …)")
    # the merged tokens of a run are appended in opcode order, which follows piece order; but restored
    # tokens were appended at the END of their run — re-order each run by the original piece order where
    # possible by rebuilding from a per-run sequence (restored tokens stay where they were appended)
    out_runs = []
    for r in runs:
        txt = " ".join(merged[r["i"]])
        full_keys = set(a)
        if r["end"] - r["start"] < 1.0 and equal_hits[r["i"]] == 0 and txt and not any(key(t) in full_keys for t in txt.split() if key(t)):
            print(f"  dropped short piece with no match in the whole-clip transcript (likely invented): {txt!r} at {r['start']:.2f}s")
            txt = ""
        if r["i"] in merge_with_prev and out_runs and out_runs[-1]["end"] >= r["start"] - 0.01:
            out_runs[-1]["end"] = r["end"]; out_runs[-1]["text"] = (out_runs[-1]["text"] + " " + txt).strip()
            continue
        out_runs.append({"i": len(out_runs), "start": r["start"], "end": r["end"], "text": txt})
    json.dump({"language": json.load(open(runs_p)).get("language", lang.resolve()), "runs": out_runs}, open(out, "w"), indent=1)
    print(stats)

if __name__ == "__main__":
    main()
