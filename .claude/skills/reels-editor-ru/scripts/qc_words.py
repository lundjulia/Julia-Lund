#!/usr/bin/env python3
"""Clipped-word gate: at every segment boundary of the render, force-align the last word before the cut
and the first word after it on the RENDERED audio and compare their durations with the source.
A boundary word that comes out > 30% shorter than in the source (or fails to align) is flagged.

Usage: qc_words.py final.mp4 plan.json words.json [--model mlx-community/Qwen3-ForcedAligner-0.6B-8bit]
Prints one line per boundary and a PASS/FAIL summary; writes qc_words.json.
"""
import sys, json, subprocess, tempfile, os
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import lang
LANG_NAME = lang.aligner_name()           # from runs.json / --lang / preferences.json; refuses to guess
import numpy as np

def main():
    video, plan_p, words_p = sys.argv[1:4]
    model_id = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "mlx-community/Qwen3-ForcedAligner-0.6B-8bit"
    plan = json.load(open(plan_p)); words = {w["i"]: w for w in json.load(open(words_p))["words"]}
    tmp = tempfile.mkdtemp(); wav = os.path.join(tmp, "r.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-ac", "1", "-ar", "16000", wav], check=True)
    from mlx_audio.stt.utils import load_model, load_audio
    model = load_model(model_id); audio = np.array(load_audio(wav)); sr = 16000
    segs = plan["segments"]; rows = []; bad = 0
    for a, b in zip(segs, segs[1:]):
        wa, wb = words[a["last_word"]], words[b["first_word"]]
        # window: 0.25 s before the last word's start to 0.25 s after the first word's end (output time)
        oa = a["out_in"] + (wa["start"] - a["src_in"]); ob = b["out_in"] + (wb["end"] - b["src_in"])
        t0, t1 = max(0, oa - 0.25), min(plan["duration"], ob + 0.25)
        clip = audio[int(t0 * sr):int(t1 * sr)]
        text = f"{wa['text']} {wb['text']}"
        try:
            res = model.generate(clip, text, language=LANG_NAME)
            items = list(res.items)
        except Exception as e:
            items = []
        src_da, src_db = wa["end"] - wa["start"], wb["end"] - wb["start"]
        if len(items) >= 2:
            da = items[0].end_time - items[0].start_time; dbb = items[1].end_time - items[1].start_time
            ra, rb = (da / src_da if src_da > 0.05 else 1.0), (dbb / src_db if src_db > 0.05 else 1.0)
            ok = ra >= 0.7 and rb >= 0.7
            note = f"'{wa['text']}' {da:.2f}s vs src {src_da:.2f}s ({ra:.0%}) | '{wb['text']}' {dbb:.2f}s vs src {src_db:.2f}s ({rb:.0%})"
        else:
            ok = False; note = "alignment failed"
        bad += 0 if ok else 1
        rows.append({"t": b["out_in"], "type": b["cut_type"], "ok": ok, "note": note})
        print(f"{'ok  ' if ok else 'FLAG'} {b['out_in']:7.2f}s {b['cut_type']:10s} {note}")
    json.dump(rows, open("qc_words.json", "w"), indent=1)
    print(f"CLIPPED-WORD GATE {'PASS' if bad == 0 else 'FAIL'}: {bad} of {len(rows)} boundaries flagged")

if __name__ == "__main__":
    main()
