#!/usr/bin/env python3
"""Evidence gathering for cut quality.
Usage: diagnose.py plan.json words.json energy.json final.mp4
 A) voiced regions in the SOURCE that no aligned word covers (candidate 'ah/mm', breaths, missed words),
    restricted to the kept segments, reported in source and output time
 B) frame difference and audio level change at every cut boundary of the render (ranked)
"""
import sys, json, subprocess, os, tempfile
import numpy as np
from PIL import Image

plan_p, words_p, energy_p, video = sys.argv[1:5]
plan = json.load(open(plan_p)); words = json.load(open(words_p))["words"]; e = json.load(open(energy_p))
db = np.array(e["rms_db"]); hop = e["hop"]; thresh = e["thresh_db"]
voiced = db > (e["floor_db"] + 16)   # clearly above the recording floor (a soft "uh" sits around floor + 18)
covered = np.zeros_like(voiced)
for w in words:
    a, b = int((w["start"] - 0.04) / hop), int((w["end"] + 0.04) / hop) + 1
    covered[max(0, a):b] = True
cand = voiced & ~covered
print("A) voiced-but-unaligned regions inside kept segments (≥ 120 ms):")
i = 0; found = []
while i < len(cand):
    if cand[i]:
        j = i
        while j < len(cand) and cand[j]:
            j += 1
        s, t = i * hop, j * hop
        if t - s >= 0.12:
            for seg in plan["segments"]:
                if seg["src_in"] <= s <= seg["src_out"]:
                    out_t = seg["out_in"] + (s - seg["src_in"])
                    peak = float(db[i:j].max())
                    found.append((s, t, out_t, peak, seg["k"]))
                    print(f"   src {s:7.2f}-{t:7.2f} ({t-s:.2f}s, peak {peak:.0f} dB) -> out {out_t:7.2f}  seg {seg['k']}")
        i = j
    else:
        i += 1
# classify each region ≥ 0.2 s: is it a filler ("uh", "um") or part of a word? Whisper on the region with
# the neighbouring words as context, disfluency prompt; a filler token in the output means filler.
import re as _re
FILLER = {"uh", "um", "umm", "erm", "hmm", "mm", "ah", "eh", "hm", "uhm", "mhm"}
model = os.environ.get("WHISPER_MODEL", os.path.expanduser("~/.cache/reels-editor/models/ggml-large-v3-turbo-q5_0.bin"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lang
LANG = lang.resolve(); PROMPT = lang.whisper_prompt(LANG)
src_wav = os.environ.get("SRC_WAV", "audio16.wav")
labelled = []
def whisper_tokens(w0, w1):
    tmpw = os.path.join(tempfile.mkdtemp(), "r.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, w0):.3f}", "-to", f"{w1:.3f}", "-i", src_wav, tmpw], check=True)
    r = subprocess.run(["whisper-cli", "-m", model, "-f", tmpw, "-l", LANG, "-np", "-nt", "--prompt", PROMPT], capture_output=True, text=True)
    return [_re.sub(r"[\W\d_]+", "", x.lower()) for x in r.stdout.split()], r.stdout.strip()
for s, t, o, p, k in found:
    label = "short"
    if t - s >= 0.12 and os.path.exists(src_wav):
        prev = [w for w in words if w["end"] <= s + 0.02]; nxt = [w for w in words if w["start"] >= t - 0.02]
        # two-sided test: the filler must sit at the END of a window that starts at the previous word, or at
        # the START of a window that ends with the next word (a filler elsewhere in the context does not count)
        ta, outa = whisper_tokens(prev[-1]["start"] if prev else s - 0.5, t + 0.05)
        tb, outb = whisper_tokens(s - 0.05, nxt[0]["end"] if nxt else t + 0.5)
        is_filler = (bool(ta) and ta[-1] in FILLER) or (bool(tb) and tb[0] in FILLER)
        label = "filler" if is_filler else "speech"
        print(f"   region {s:7.2f}-{t:7.2f}: A={outa!r} B={outb!r} -> {label}")
    labelled.append({"src_start": s, "src_end": t, "out": o, "peak_db": p, "seg": k, "label": label})
json.dump(labelled, open("unaligned.json", "w"), indent=1)

if video == "none":
    raise SystemExit(0)
print("\nB) cut boundaries of the render, ranked by visual jump (mean abs pixel diff, 0-255):")
tmp = tempfile.mkdtemp()
wav = os.path.join(tmp, "a.wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-ac", "1", "-ar", "16000", wav], check=True)
import wave
with wave.open(wav) as wv:
    sr = wv.getframerate(); a = np.frombuffer(wv.readframes(wv.getnframes()), dtype=np.int16).astype(np.float32) / 32768
def rms(t0, t1):
    seg = a[max(0, int(t0 * sr)):int(t1 * sr)]
    return 20 * np.log10(np.sqrt(np.mean(seg ** 2) + 1e-12))
rows = []
for seg in plan["segments"][1:]:
    t = seg["out_in"]
    fa, fb = os.path.join(tmp, "fa.png"), os.path.join(tmp, "fb.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t - 1/30:.3f}", "-i", video, "-frames:v", "1", "-vf", "scale=108:192", fa], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t + 1/30:.3f}", "-i", video, "-frames:v", "1", "-vf", "scale=108:192", fb], check=True)
    A = np.asarray(Image.open(fa).convert("L"), dtype=np.float32); B = np.asarray(Image.open(fb).convert("L"), dtype=np.float32)
    diff = float(np.abs(A - B).mean())
    rows.append((diff, t, seg["cut_type"], seg["punch"], rms(t - 0.06, t), rms(t, t + 0.06), seg["text"][:40]))
rows.sort(reverse=True)
for d, t, ct, p, r0, r1, txt in rows:
    print(f"   jump {d:5.1f}  at {t:7.2f}s  {ct:10s} punch {p:<4}  audio {r0:6.1f}->{r1:6.1f} dB  | {txt}")
json.dump([{"jump": float(d), "t": float(t), "type": ct, "punch": p, "rms_before": float(r0), "rms_after": float(r1)} for d, t, ct, p, r0, r1, _ in rows], open("cut_scores.json", "w"), indent=1)
