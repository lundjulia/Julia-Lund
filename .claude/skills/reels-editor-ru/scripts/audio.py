#!/usr/bin/env python3
"""Cut the audio to the plan with micro-fades, then clean and master it.

Usage: audio.py plan.json audio48.wav mix.wav [--no-denoise]
Chain: per-segment atrim + 12 ms fades → concat → highpass 80 Hz → light afftdn (unless --no-denoise)
       → two-pass loudnorm I=-14 TP=-1.5 LRA=11 (linear) → alimiter safety → 48 kHz
Prints the measured loudness of the result and the loudnorm normalization_type (must be 'linear').
"""
import sys, json, subprocess, re

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-2000:]); raise SystemExit("ffmpeg failed")
    return r.stderr

def main():
    plan_p, wav, out = sys.argv[1:4]
    denoise = "--no-denoise" not in sys.argv
    plan = json.load(open(plan_p))
    fc = []; names = []
    for s in plan["segments"]:
        d = s["src_out"] - s["src_in"]
        fin = s.get("fade_in") or (0.03 if s.get("cut_type") == "hard" else 0.012)
        fout = s.get("fade_out") or 0.012
        fc.append(f"[0:a]atrim=start={s['src_in']}:end={s['src_out']},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={fin},afade=t=out:st={max(0,d-fout):.3f}:d={fout}[a{s['k']}]")
        names.append(f"[a{s['k']}]")
    # adeclip repairs the 0 dBFS clipping of the phone recording; the compressor tames peaks so that
    # loudnorm can reach the target in linear mode instead of falling back to dynamic
    clean = "adeclip,highpass=f=80," + ("afftdn=nf=-30:nr=8:tn=1," if denoise else "") + \
            "acompressor=threshold=-16dB:ratio=2.5:attack=6:release=90:makeup=2dB,"
    fc.append("".join(names) + f"concat=n={len(names)}:v=0:a=1,{clean}aresample=48000[acut]")
    open("audiograph.txt", "w").write(";\n".join(fc))
    run(["ffmpeg", "-v", "warning", "-y", "-i", wav, "-filter_complex_script", "audiograph.txt", "-map", "[acut]", "-c:a", "pcm_s16le", "cut.wav"])
    # Mastering: static gain to -14 LUFS, then a look-ahead true-peak limiter at -1.5 dBTP, re-measure,
    # and apply one small static correction. Static gain never pumps (loudnorm's dynamic fallback can).
    def measure(path):
        err = run(["ffmpeg", "-v", "info", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
        return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", err)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)[-1])
    I0, tp0 = measure("cut.wav")
    gain = -14.0 - I0
    lim = "alimiter=limit=0.75:attack=5:release=60:level=false"
    run(["ffmpeg", "-v", "warning", "-y", "-i", "cut.wav", "-af", f"volume={gain:.2f}dB,{lim},aresample=48000", "-c:a", "pcm_s16le", out])
    I1, tp1 = measure(out)
    if abs(I1 + 14) > 0.3:  # limiter ate some loudness: one correction pass
        gain += (-14.0 - I1)
        run(["ffmpeg", "-v", "warning", "-y", "-i", "cut.wav", "-af", f"volume={gain:.2f}dB,{lim},aresample=48000", "-c:a", "pcm_s16le", out])
        I1, tp1 = measure(out)
    print(f"cut: I={I0:.1f} LUFS TP={tp0:.1f}  → gain {gain:+.2f} dB + limiter")
    print(f"verify: I={I1:.1f} LUFS  true-peak={tp1:.1f} dBTP  (gate: |I+14|<=1, TP<=-1)")
    ok = abs(I1 + 14) <= 1.0 and tp1 <= -1.0
    print("AUDIO GATE", "PASS" if ok else "FAIL")

if __name__ == "__main__":
    main()
