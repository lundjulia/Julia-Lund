#!/usr/bin/env python3
"""Split audio into speech runs between detected pauses and transcribe EACH run separately
with whisper.cpp, so that re-takes of the same sentence cannot be merged into one clean line.

Usage: runs_transcribe.py audio16.wav energy.json runs.json --model PATH [--min-pause 0.40]
Output: {"runs":[{"i":0,"start":s,"end":e,"text":"..."}...]}
"""
import sys, json, subprocess, os, tempfile
import os as _os, re, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import lang
LANG = lang.resolve(runs_json=False)      # --lang, REELS_LANG, preferences.json, else auto-detect
PROMPT = lang.whisper_prompt(LANG)        # that language's fillers, so they are not tidied away
detected = ""

def main():
    wav, energy, out = sys.argv[1], sys.argv[2], sys.argv[3]
    args = sys.argv[4:]
    model = args[args.index("--model") + 1]
    min_pause = float(args[args.index("--min-pause") + 1]) if "--min-pause" in args else 0.40
    e = json.load(open(energy))
    total = len(e["rms_db"]) * e["hop"]
    pauses = [p for p in e["pauses"] if p[1] - p[0] >= min_pause]
    # runs = gaps between pauses; split point = middle of each pause
    cuts = [0.0] + [round((p[0] + p[1]) / 2, 3) for p in pauses] + [total]
    runs = []
    tmp = tempfile.mkdtemp()
    db = e["rms_db"]; floor = e["floor_db"]
    for i in range(len(cuts) - 1):
        s, t = cuts[i], cuts[i + 1]
        if t - s < 0.25:
            continue
        peak = max(db[int(s / e["hop"]):max(int(s / e["hop"]) + 1, int(t / e["hop"]))])
        if peak < floor + 18:   # breath / noise piece: Whisper would invent words here ("Okay.", "Thank you.")
            print(f"     skip {s:7.2f}-{t:7.2f}: peak {peak:.0f} dB is not speech")
            continue
        seg = os.path.join(tmp, f"run{i:03d}.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-ss", f"{s:.3f}", "-to", f"{t:.3f}", "-c", "copy", seg], check=True)
        base = os.path.join(tmp, f"run{i:03d}")
        r = subprocess.run(["whisper-cli", "-m", model, "-f", seg, "-l", LANG, "-np", "-nt", "-otxt", "-of", base,
                            "--prompt", PROMPT], check=True, capture_output=True, text=True)
        if LANG == "auto" and not detected:
            m = re.search(r"auto-detected language:\s*([a-z]{2})", (r.stdout or "") + (r.stderr or ""))
            if m: detected = m.group(1); print(f"     detected language: {detected}")
        text = open(base + ".txt").read().strip().replace("\n", " ")
        runs.append({"i": len(runs), "start": s, "end": t, "text": text})
        print(f"[{len(runs)-1:02d}] {s:7.2f}-{t:7.2f}  {text}")
    json.dump({"language": (detected or LANG), "runs": runs}, open(out, "w"), indent=1)
    print(f"language: {detected or LANG}")

if __name__ == "__main__":
    main()
