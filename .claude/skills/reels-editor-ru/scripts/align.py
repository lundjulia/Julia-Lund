#!/usr/bin/env python3
"""Forced-align a verbatim transcript to audio with Qwen3-ForcedAligner (mlx-audio), then snap
each word boundary to the local RMS energy envelope.

Usage: align.py audio16.wav runs.json energy.json words.json [--model mlx-community/Qwen3-ForcedAligner-0.6B-8bit]
Output words.json: {"words":[{"i":n,"text":"...","start":s,"end":e,"run":r}]}
"""
import sys, json, re
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import lang
LANG_NAME = lang.aligner_name()           # from runs.json / --lang / preferences.json; refuses to guess
import numpy as np

def snap(t, db, hop, win=0.08, floor_margin=6.0, direction=0):
    """Move boundary t to the quietest frame within the window (only if quieter by floor_margin dB).
    direction -1: only earlier (word starts), +1: only later (word ends). A snap may never move a
    boundary INTO the word: that clips onsets and tails."""
    i = min(len(db) - 1, int(round(t / hop))); w = int(round(win / hop))
    lo = max(0, i - w) if direction <= 0 else i
    hi = min(len(db) - 1, i + w) if direction >= 0 else i
    if hi <= lo:
        return t
    seg = db[lo:hi + 1]
    j = int(np.argmin(seg)) + lo
    if db[i] - db[j] >= floor_margin:
        return round(j * hop, 3)
    return t

def main():
    wav, runs_p, energy_p, out = sys.argv[1:5]
    args = sys.argv[5:]
    model_id = args[args.index("--model") + 1] if "--model" in args else "mlx-community/Qwen3-ForcedAligner-0.6B-8bit"
    runs = json.load(open(runs_p))["runs"]
    e = json.load(open(energy_p)); db = np.array(e["rms_db"]); hop = e["hop"]
    from mlx_audio.stt.utils import load_model
    model = load_model(model_id)
    words = []
    # align run by run: audio slice + its own text (keeps the 5-min limit far away and avoids drift)
    from mlx_audio.stt.utils import load_audio
    audio = np.array(load_audio(wav))
    sr = 16000
    for r in runs:
        text = r["text"].strip()
        if not text:
            continue
        a = audio[int(r["start"] * sr): int(r["end"] * sr)]
        res = model.generate(a, text, language=LANG_NAME)
        for it in res.items:
            s = r["start"] + float(it.start_time); t = r["start"] + float(it.end_time)
            words.append({"i": len(words), "text": it.text, "start": round(s, 3), "end": round(t, 3), "run": r["i"]})
    # snap boundaries to energy minima (only start of first / end of last word of a phrase move much,
    # but a mild snap on every boundary removes the systematic early/late bias)
    for w in words:
        w["start_raw"], w["end_raw"] = w["start"], w["end"]
        w["start"] = snap(w["start"], db, hop, win=0.06, direction=-1)
        w["end"] = snap(w["end"], db, hop, win=0.06, direction=+1)
        if w["end"] <= w["start"]:
            w["end"] = w["end_raw"]
    json.dump({"words": words}, open(out, "w"), indent=0)
    print(f"{len(words)} words aligned")
    for w in words[:15]:
        print(f"  {w['start']:7.2f}-{w['end']:7.2f} {w['text']}")

if __name__ == "__main__":
    main()
