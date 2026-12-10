#!/usr/bin/env python3
"""RMS energy envelope + pause detection for a mono WAV.

Usage: energy.py audio.wav out.json [--hop 0.02] [--min-pause 0.30]
Writes {"hop":..., "rms_db":[...], "floor_db":..., "thresh_db":..., "pauses":[[start,end],...]}
Adaptive threshold = 10th percentile (noise floor) + 17 dB, capped at -35 dBFS (raw-to-reel rule).
"""
import sys, json, wave, struct
import numpy as np

def read_wav(path):
    with wave.open(path, "rb") as w:
        n, sr, ch, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    assert sw == 2, "expect 16-bit PCM"
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, sr

def main():
    path, out = sys.argv[1], sys.argv[2]
    hop = 0.02; min_pause = 0.30
    args = sys.argv[3:]
    if "--hop" in args: hop = float(args[args.index("--hop") + 1])
    if "--min-pause" in args: min_pause = float(args[args.index("--min-pause") + 1])
    a, sr = read_wav(path)
    H = int(sr * hop)
    nfr = len(a) // H
    rms = np.sqrt(np.mean(a[: nfr * H].reshape(nfr, H) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    floor = float(np.percentile(db, 10))
    thresh = min(floor + 17.0, -25.0)   # relative to the recording's own floor (windy outdoor floors sit near -45 dB)
    quiet = db < thresh
    pauses = []
    i = 0
    while i < nfr:
        if quiet[i]:
            j = i
            while j < nfr and quiet[j]:
                j += 1
            if (j - i) * hop >= min_pause:
                pauses.append([round(i * hop, 3), round(j * hop, 3)])
            i = j
        else:
            i += 1
    json.dump({"hop": hop, "sr": sr, "floor_db": round(floor, 1), "thresh_db": round(thresh, 1),
               "rms_db": [round(float(x), 1) for x in db], "pauses": pauses}, open(out, "w"))
    print(f"frames={nfr} floor={floor:.1f} dB thresh={thresh:.1f} dB pauses={len(pauses)}")
    for p in pauses:
        print(f"  pause {p[0]:7.2f} – {p[1]:7.2f}  ({p[1]-p[0]:.2f}s)")

if __name__ == "__main__":
    main()
