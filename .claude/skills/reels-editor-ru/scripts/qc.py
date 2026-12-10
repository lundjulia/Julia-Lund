#!/usr/bin/env python3
"""QC gates computed by scripts, not by the model.

Usage: qc.py final.mp4 plan.json captions_cards.json style.json energy_out.json report.md --model WHISPER_GGML --fontsdir DIR
Gates:
  G1 duration: container duration vs plan ±0.1 s; audio vs video stream duration ≤ 1 frame
  G2 captions: re-transcribe the render, WER vs intended caption text (normalised) ≤ 0.08; exact check on
     proper nouns / numbers list
  G3 caption geometry: every card's text block (measured with the real font via Pillow) inside the safe zone
  G4 cut boundaries: RMS in the 50 ms after each hard cut vs the 50 ms before (no click / no clipped onset: both
     below -20 dBFS or within 12 dB of each other)
  G5 black / frozen frames: ffmpeg blackdetect, freezedetect
  G6 loudness: -14 ±1 LUFS, true peak ≤ -1 dBTP
Everything not covered is listed under 'Not verified'.
"""
import sys, json, subprocess, re, os, tempfile
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import ui

def require_approval(where="."):
    """The storyboard gate. Nothing that can be delivered is produced before the owner has approved
    a storyboard: scripts/approve.py writes approved.json, and this refuses to run without it."""
    import hashlib
    p = os.path.join(where, "approved.json")
    if not os.path.exists(p):
        raise SystemExit(
            "REFUSED: no approved.json in this folder.\n"
            "The owner has not approved a storyboard yet. Build it (storyboard.py), send storyboard.png,\n"
            "storyboard.md and cut_table.md, WAIT for their answer, then record it:\n"
            '  python approve.py storyboard.md "<what they said>"\n'
            "For a preview that will not be delivered, add --draft.")
    rec = json.load(open(p)); sb = os.path.join(where, rec.get("storyboard", "storyboard.md"))
    if not os.path.exists(sb):
        raise SystemExit(f"REFUSED: approved.json points at {sb}, which is not here.")
    if hashlib.sha256(open(sb, "rb").read()).hexdigest() != rec.get("sha256"):
        raise SystemExit(f"REFUSED: {sb} changed after it was approved. Send the new storyboard and ask again.")
    print(f"approval ok: {rec.get('storyboard')} approved {rec.get('approved_at')} — {rec.get('owner_said', '')[:90]}")
    return rec

import numpy as np
from PIL import ImageFont

def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

def norm(s):
    s = s.lower().replace("’", "'")
    s = re.sub(r"[^\w' ]+", " ", s)
    return " ".join(s.split())

def main():
    video, plan_p, cards_p, style_p, energy_p, report = sys.argv[1:7]
    args = sys.argv[7:]
    model = args[args.index("--model") + 1]; fontsdir = args[args.index("--fontsdir") + 1]
    plan = json.load(open(plan_p)); cards = json.load(open(cards_p)); st = json.load(open(style_p)); sz = st["safe_zone"]
    R = []; fails = 0
    # G1
    pr = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,duration", "-of", "json", video]).stdout)
    fd = float(pr["format"]["duration"]); sd = {s["codec_type"]: float(s.get("duration", fd)) for s in pr["streams"]}
    g1 = abs(fd - plan["duration"]) <= 0.1 and abs(sd.get("audio", fd) - sd.get("video", fd)) <= 1 / 30 + 0.001
    R.append(("G1 duration", g1, f"container {fd:.2f}s vs plan {plan['duration']:.2f}s; video {sd.get('video', 0):.3f}s audio {sd.get('audio', 0):.3f}s"))
    # G2 re-transcribe
    tmp = tempfile.mkdtemp(); wav = os.path.join(tmp, "r.wav"); wav48 = os.path.join(tmp, "r48.wav")
    sh(["ffmpeg", "-v", "error", "-y", "-i", video, "-ac", "1", "-ar", "16000", wav])
    sh(["ffmpeg", "-v", "error", "-y", "-i", video, "-ac", "1", "-ar", "48000", wav48])
    # whole-file Whisper skips words on tightly cut speech; transcribe per speech run instead
    here = os.path.dirname(os.path.abspath(__file__))
    sh([sys.executable, os.path.join(here, "energy.py"), wav48, os.path.join(tmp, "e.json")])
    sh([sys.executable, os.path.join(here, "runs_transcribe.py"), wav, os.path.join(tmp, "e.json"), os.path.join(tmp, "runs.json"), "--model", model, "--min-pause", "0.25"])
    hyp = norm(" ".join(r["text"] for r in json.load(open(os.path.join(tmp, "runs.json")))["runs"]))
    ref = norm(" ".join(c["text"] for c in cards))
    import jiwer
    wer = jiwer.wer(ref, hyp)
    g2 = wer <= 0.08
    R.append(("G2 captions vs re-transcription", g2, f"WER {wer:.3f} ({len(ref.split())} ref words)"))
    # proper nouns / numbers must appear verbatim in the captions
    must = st.get("must_names", [])   # proper nouns / numbers this video must caption verbatim (style.json)
    captxt = " ".join(c["text"] for c in cards)
    missing = [m for m in must if m not in captxt]
    R.append(("G2b names/numbers in captions", not missing, "missing: " + ", ".join(missing) if missing else "all present"))
    # G3 geometry (approximate: Pillow metrics with the real font; libass adds border/blur ~2 px)
    font = ImageFont.truetype(os.path.join(fontsdir, "Montserrat-Medium.ttf"), st["font_size"])
    worst = None; bad = 0
    keyfont = ImageFont.truetype(os.path.join(fontsdir, "Montserrat-BoldItalic.ttf"), int(st["font_size"] * st.get("key_scale", 1.45))) if os.path.exists(os.path.join(fontsdir, "Montserrat-BoldItalic.ttf")) else font
    for c in cards:
        lines = c.get("lines") or [c["text"]]
        txt = c["text"]
        base = int(st["font_size"] * st.get("key_scale", 1.45)) if c.get("key") else st["font_size"]
        fs = c.get("fs", base)   # captions.py may shrink a card whose widest line does not fit the zone
        fnt = (keyfont if c.get("key") else font) if fs == base else ImageFont.truetype(os.path.join(fontsdir, "Montserrat-BoldItalic.ttf" if c.get("key") else "Montserrat-Medium.ttf"), fs)
        w = max(fnt.getlength(re.sub(r"\{[^}]*\}", "", l)) for l in lines) * (1.5 if (not c.get("key") and any(re.sub(r"[^\w']", "", x).lower() in [w.lower() for w in st.get("cta_words", [])] for x in txt.split())) else 1.0)   # CTA words are set 1.5x
        h = len(lines) * fs * 1.2
        cyc = min(st["caption_center_y"], sz["y_max_organic"] - h / 2 - 8)   # key and multi-line cards are raised above the UI line
        x0, x1 = 540 - w / 2 - 4, 540 + w / 2 + 4; y0, y1 = cyc - h / 2 - 4, cyc + h / 2 + 4
        inside = x0 >= sz["x_min"] and x1 <= sz["x_max"] and y0 >= sz["y_min"] and y1 <= sz["y_max_organic"]
        if not inside:
            bad += 1; worst = (c["text"], round(x0), round(x1), round(y0), round(y1))
    R.append(("G3 caption blocks inside organic safe zone", bad == 0, f"{bad} cards outside; worst {worst}" if bad else f"all {len(cards)} inside x[{sz['x_min']},{sz['x_max']}] y[{sz['y_min']},{sz['y_max_organic']}]"))
    ads_ok = st["caption_center_y"] + st["font_size"] * 1.2 + 4 <= sz["y_max_ads"]
    R.append(("G3b ad-safe (bottom 35%)", ads_ok, "captions sit below the ad-safe line (OK for organic posts; move to ~60% height if boosted)" if not ads_ok else "inside ad-safe box"))
    # G4 cut boundaries on the rendered audio
    import wave
    with wave.open(wav, "rb") as wv:
        sr = wv.getframerate(); a = np.frombuffer(wv.readframes(wv.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    def rms_db(t0, t1):
        seg = a[int(t0 * sr):int(t1 * sr)]
        return 20 * np.log10(np.sqrt(np.mean(seg ** 2) + 1e-12)) if len(seg) else -99
    issues = []
    for s in plan["segments"]:
        if s["cut_type"] == "hard":
            t = s["out_in"]; before, after = rms_db(t - 0.05, t), rms_db(t, t + 0.05)
            if not (max(before, after) < -20 or abs(before - after) <= 12):
                issues.append((t, round(before, 1), round(after, 1)))
    R.append(("G4 hard-cut boundaries (no click / clipped onset)", not issues, f"{len(issues)} suspicious: {issues}" if issues else f"{sum(1 for s in plan['segments'] if s['cut_type']=='hard')} hard cuts checked"))
    # G5
    bd = sh(["ffmpeg", "-v", "info", "-i", video, "-vf", "blackdetect=d=0.2:pic_th=0.98,freezedetect=n=-60dB:d=1.0", "-an", "-f", "null", "-"]).stderr
    nblack = len(re.findall(r"black_start", bd))
    freezes = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", bd)]
    broll_p = os.path.join(os.path.dirname(os.path.abspath(plan_p)), "broll.json")
    windows = json.load(open(broll_p)) if os.path.exists(broll_p) else []
    freezes = [f for f in freezes if not any(w["start"] - 0.1 <= f <= w["end"] for w in windows)]  # stills may hold
    R.append(("G5 black / frozen frames (outside still windows)", nblack == 0 and not freezes, f"black={nblack} freeze={freezes}"))
    # G7 caption cards must not overlap in time (two cards at once collide on screen)
    cs = sorted(cards, key=lambda c: c["start"]); ov = [(a["text"], b["text"]) for a, b in zip(cs, cs[1:]) if a.get("end_shown", a["end"]) > b["start"] + 0.001]
    R.append(("G7 no overlapping caption cards", not ov, f"{len(ov)} overlaps, first {ov[0]}" if ov else f"{len(cs)} cards, none overlap"))
    # G8 caption text rules: a sentence end only as the last word of a card; regular cards on one line
    mid = [c["text"] for c in cards if any(w.rstrip()[-1:] in ".?!," for w in c["text"].split()[:-1])]   # punctuation only at a card's end
    multi = [c["text"] for c in cards if not c.get("key") and len(c.get("lines") or [1]) > 1]
    R.append(("G8 no sentence end mid-card / regular cards on one line", not mid and not multi, f"mid-card ends: {mid[:3]}; two-line cards: {multi[:3]}" if (mid or multi) else f"{len(cards)} cards checked"))
    # G6
    lb = sh(["ffmpeg", "-v", "info", "-i", video, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", lb)[-1]); tp = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", lb)[-1])
    R.append(("G6 loudness", abs(I + 14) <= 1 and tp <= -1, f"I={I:.1f} LUFS, TP={tp:.1f} dBTP"))
    # report
    appr = None
    try:
        appr = require_approval(os.path.dirname(os.path.abspath(plan_p)))
    except SystemExit as e:
        print(e)
    lines = [ui.t("qc_title"), "", ui.t("qc_video", f=os.path.basename(video), d=fd), ""]
    lines.append(ui.t("qc_approved", at=appr.get("approved_at"), said=appr.get("owner_said") or "—")
                 if appr else ui.t("qc_not_approved"))
    lines.append("")
    BLOCKING = ("G1", "G4", "G6")
    blocked = []
    for name, ok, info in R:
        mark = "PASS" if ok else (ui.t("qc_blocking") if name[:2] in BLOCKING else "FAIL")
        lines.append(f"- {mark} — {name}: {info}")
        fails += 0 if ok else 1
        if not ok and name[:2] in BLOCKING: blocked.append(name)
    lines += ["", "## Not verified (needs a human)", "",
              f"- Audio by ear: pacing of trims, naturalness of the {sum(1 for s in plan['segments'] if s['cut_type']=='hard')} hard cuts, denoise artifacts",
              "- Lines listed under 'Left as spoken, flagged' in cut_table.md",
              "- B-roll choice and the title cards (taste)",
              "- Caption English beyond the automatic checks (read every card on the contact sheet)",
              "", ui.t("qc_result", ok=len(R) - fails, n=len(R))]
    if blocked or not appr:
        why = ", ".join(blocked) if blocked else ui.t("qc_no_approval")
        lines += ["", ui.t("qc_no_deliver", why=why), ui.t("qc_no_deliver2")]
    open(report, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    if blocked or not appr:
        sys.exit(1)

if __name__ == "__main__":
    main()
