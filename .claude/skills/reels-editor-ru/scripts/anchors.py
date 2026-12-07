#!/usr/bin/env python3
"""Print output-timeline times for spoken anchors.  Usage: anchors.py plan.json words.json "text" ["text" ...]
Each text is matched (punctuation-insensitive) against the kept words; prints start/end in the EDIT timeline."""
import sys, json, re
plan = json.load(open(sys.argv[1])); words = json.load(open(sys.argv[2]))["words"]
W = {int(k): v for k, v in plan["word_out_times"].items()}
key = lambda s: re.sub(r"[\W_]+", "", s.lower())          # any script: \w is Unicode
kept = sorted(W)
for q in sys.argv[3:]:
    qt = [key(t) for t in q.split()]
    hit = None
    for a in range(len(kept)):
        if [key(W[i]["text"]) for i in kept[a:a + len(qt)]] == qt:
            hit = (W[kept[a]]["start"], W[kept[a + len(qt) - 1]]["end"]); break
    print(f"{q!r}: {hit}")
