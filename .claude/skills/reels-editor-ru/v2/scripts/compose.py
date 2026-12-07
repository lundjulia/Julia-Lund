#!/usr/bin/env python3
"""Compositor v2: one ffmpeg pass, every layer switched by OUTPUT FRAME NUMBER.

  [0:v] per-segment trim/crop/scale (plan.json) -> concat -> [fg]
  [fg] + layout windows (shots.json layouts or --broll in seconds: cutaway clips/stills)      -> [fg2]
  [fg2] overlay BEHIND events                                                                -> [bg]
  [bg]  overlay ([fg2] alphamerge [matte, same chain]) inside BEHIND windows (needs --matte)  -> [person]
  [person] overlay TOP then FRONT events -> subtitles (ASS) -> tpad / -t -> libx264 (or videotoolbox with --encoder vt)

Usage: compose.py plan.json events_manifest.json captions.ass mix.wav out.mp4 [--style style.json] [--fontsdir DIR]
       [--shots shots.json | --broll broll_render.json] [--matte matte_src.mkv] [--encoder x264|vt] [--draft]
Without --matte, BEHIND events are composited as TOP and listed as demoted (the report must show it).
"""
import sys, os, json, argparse, subprocess, tempfile

def _find(*rel):
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (os.path.join(here, "..", ".."), os.path.join(here, "..", "..", "skills", "reels-editor")):
        c = os.path.join(base, *rel)
        if os.path.exists(c): return os.path.abspath(c)
    return os.path.join(here, "..", "..", *rel)
CASCADE = _find("assets", "models", "haarcascade_frontalface_default.xml")

def plausible(boxes, w_min=250, w_max=620, y_max=1000):
    """Haar also fires on hands and rings: keep boxes of a talking-head size in the upper two thirds, horizontally inside the frame."""
    ok = [list(map(int, b)) for b in boxes if w_min <= b[2] <= w_max and b[1] < y_max and 200 <= b[0] + b[2] / 2 <= 880]
    return max(ok, key=lambda b: b[2] * b[3]) if ok else None

def face_box(video, t, cascade):
    """Plausible frontal face [x, y, w, h] in the frame at source time t (None if none)."""
    import cv2
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "f.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", f], check=True)
        g = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY)
    return plausible(cv2.CascadeClassifier(cascade).detectMultiScale(g, scaleFactor=1.1, minNeighbors=5, minSize=(120, 120)))

def auto_src_y(src, plan, st, a0, a1, th, ch, fps, cascade, band_top=1270, margin=40):
    """Footage offset for a top-third window: the face (in the punched frame) must end above the caption band and, if it fits,
    the head must start under the top band. Samples 3 output frames in the window."""
    # band windows take the UN-punched footage (the editors show band shots at 1.0x, punch-ins only on plain shots)
    boxes = []
    for n in (a0 + 5, (a0 + a1) // 2, a1 - 5):
        t_out = n / fps
        seg = next((q for q in plan["segments"] if q["out_in"] <= t_out <= q["out_out"]), None)
        if not seg: continue
        b = face_box(src, seg["src_in"] + (t_out - seg["out_in"]), cascade)
        if b: boxes.append((b[1], b[1] + b[3]))
    if not boxes: return None, None
    boxes.sort(); top, bot = boxes[len(boxes) // 2]                 # median sample, so one bad detection cannot move the crop
    chin = bot + 20                                                 # the cascade box stops at the chin
    hair = top - 40                                                 # never cut above the hairline
    sy = max(chin + margin - (band_top - th), 0)                    # chin must land <= band_top - margin ...
    note = ""
    if sy > hair:                                                   # ... unless that cuts into the forehead: hairline wins, chin may touch the band
        sy = max(hair, 0); note = f"; chin lands at {th + chin - sy} (band top {band_top}): the head does not fit, hairline kept"
    return int(min(sy, 1920 - ch)), [int(top), int(bot), note]

def esc(p): return p.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
VIDEO_EXT = (".mov", ".mp4", ".m4v", ".mkv")

def seg_chain(label_in, segs, st, out_label):
    """Per-segment trim/crop/scale + concat for one input stream (used for footage and, identically, for the matte)."""
    fc, names = [], []
    for s in segs:
        p = s["punch"]
        w, h = int(round(1080 / p / 2) * 2), int(round(1920 / p / 2) * 2)
        x = (1080 - w) // 2; y = int((1920 - h) * st["punch_top_share"])
        crop = f",crop={w}:{h}:{x}:{y},scale=1080:1920:flags=lanczos" if p != 1.0 else ""
        nm = f"[{out_label}{s['k']}]"
        fc.append(f"{label_in}trim=start={s['src_in']}:end={s['src_out']},setpts=PTS-STARTPTS{crop}{nm}"); names.append(nm)
    fc.append("".join(names) + f"concat=n={len(names)}:v=1:a=0,fps=30,setsar=1,tpad=stop_mode=clone:stop_duration=0.5[{out_label}]")
    return fc

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan"); ap.add_argument("manifest"); ap.add_argument("ass"); ap.add_argument("mix"); ap.add_argument("out")
    ap.add_argument("--style", default="style.json"); ap.add_argument("--fontsdir", default="assets/fonts")
    ap.add_argument("--shots"); ap.add_argument("--broll"); ap.add_argument("--matte"); ap.add_argument("--encoder", default="x264"); ap.add_argument("--draft", action="store_true"); ap.add_argument("--cascade", default=CASCADE)
    a = ap.parse_args()
    plan = json.load(open(a.plan)); st = json.load(open(a.style)); fps = plan["fps"]
    events = json.load(open(a.manifest)) if os.path.exists(a.manifest) else []
    src = plan.get("source", "source_cfr.mp4")
    inputs = ["-i", src, "-i", a.mix]; idx = 2
    matte_idx = None
    if a.matte: inputs += ["-i", a.matte]; matte_idx = idx; idx += 1
    # layout windows, all in output frames
    layouts = []
    if a.shots: layouts = json.load(open(a.shots)).get("layouts", [])
    elif a.broll:
        for b in json.load(open(a.broll)):
            layouts.append({"id": f"br{len(layouts)}", "type": "cutaway", "out_f": [round(b["start"] * fps), round(b["end"] * fps)],
                            "window": {"file": b["file"], "in_s": b.get("in", 0.0), "fit": b.get("fit", "full"), "width": b.get("width", 960), "y": b.get("y"), "slide": b.get("slide", 0.4)}})
    for ly in layouts:
        if ly["type"] in ("top-third", "shift"): continue   # footage-only layouts: no extra input
        w = ly["window"]; a0, a1 = ly["out_f"]; dur = (a1 - a0) / fps + 0.3
        if w["file"].lower().endswith(VIDEO_EXT): inputs += ["-ss", str(w.get("in_s", w.get("in_f", 0) / fps)), "-t", str(dur), "-i", w["file"]]
        else: inputs += ["-loop", "1", "-framerate", str(fps), "-i", w["file"]]
        ly["_idx"] = idx; idx += 1
    for ev in events:
        if ev.get("native"):
            pr = ev["props"]; dur = (ev["end_f"] - ev["start_f"]) / fps + 0.3
            inputs += ["-ss", str(pr.get("in_s", 0.0)), "-t", str(dur), "-i", ev["file"]]
        else:
            inputs += ["-i", ev["file"]]
        ev["_idx"] = idx; idx += 1
    fc = seg_chain("[0:v]", plan["segments"], st, "v")
    bands = [ly for ly in layouts if ly["type"] == "top-third"]
    if bands:   # the same cut at punch 1.0, split once per band window
        fc += seg_chain("[0:v]", [dict(s_, punch=1.0) for s_ in plan["segments"]], st, "u")
        fc.append("[u]split=" + str(len(bands)) + "".join(f"[u{i}]" for i in range(len(bands))))
    cur = "[v]"
    # ---- layout windows (ported from render.py: hard cut cutaways; stills slide in and hold) ----
    for j, ly in enumerate(layouts):
        a0, a1 = ly["out_f"]
        if ly["type"] == "shift": continue
        if ly["type"] == "top-third":
            # footage pushed under a full-width top band: crop a (1080/p x (1920-top_h)/p) window from the punched frame, with its
            # top at src_y so the head sits right under the card (the band itself is drawn by the TOP event over it)
            th = ly.get("top_h", 770); p = 1.0; cw, ch = 1080, 1920 - th   # band shots at 1.0x of the source
            cx = 0; sy = ly.get("src_y", "auto")
            if sy == "auto":
                sy, fb = auto_src_y(src, plan, st, a0, a1, th, ch, fps, a.cascade)
                if sy is None: sy = 260; print(f"{ly['id']}: no face found, src_y 260")
                else: print(f"{ly['id']}: face box y {fb[0]}..{fb[1]} (un-punched) -> src_y {sy}, chin at {th + fb[1] + 20 - sy}{fb[2]}")
            ly["src_y_used"] = sy; cy = min(int(sy), 1920 - ch)
            # the band is filled with a blurred, darkened copy of the footage for the whole window, so a card fading in or
            # out never reveals the un-pushed face; the card (opaque) covers it when present
            ui = bands.index(ly)
            fc.append(f"{cur}split[la{j}][lc{j}]")
            fc.append(f"[lc{j}]crop=1080:{th}:0:0,boxblur=24:4,eq=brightness=-0.25:saturation=0.8[lband{j}]")
            fc.append(f"[u{ui}]crop={cw}:{ch}:{cx}:{cy},scale=1080:{1920 - th}:flags=lanczos[lf{j}]")
            fc.append(f"[la{j}][lband{j}]overlay=x=0:y=0:eof_action=pass:enable='gte(n,{a0})*lt(n,{a1})'[lba{j}]")
            fc.append(f"[lba{j}][lf{j}]overlay=x=0:y={th}:eof_action=pass:enable='gte(n,{a0})*lt(n,{a1})'[lo{j}]"); cur = f"[lo{j}]"
            continue
        w = ly["window"]; i = ly["_idx"]; dur = (a1 - a0) / fps + 0.2
        if w["file"].lower().endswith(VIDEO_EXT):
            if w.get("fit", "full") == "full":
                fc.append(f"[{i}:v]fps={fps},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,trim=duration={dur},setpts=PTS+{a0}/{fps}/TB[l{j}]")
            else:
                fc.append(f"[{i}:v]fps={fps},setsar=1,split[lbg{j}][lfg{j}]")
                fc.append(f"[lbg{j}]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4,eq=brightness=-0.12:saturation=0.9,trim=duration={dur},setpts=PTS-STARTPTS[lbgx{j}]")
                fc.append(f"[lfg{j}]scale=1080:-2,trim=duration={dur},setpts=PTS-STARTPTS[lfgx{j}]")
                fc.append(f"[lbgx{j}][lfgx{j}]overlay=x=(W-w)/2:y=(H-h)/2:eof_action=pass,setpts=PTS+{a0}/{fps}/TB[l{j}]")
        else:
            fgw = w.get("width", 960); slide = w.get("slide", 0.4); margin = (1080 - fgw) // 2; ease = f"(1-pow(1-t/{slide},3))"
            x = f"if(lt(t,{slide}),1080-(1080-{margin})*{ease},{margin})" if j % 2 == 0 else f"if(lt(t,{slide}),-{fgw}+({fgw}+{margin})*{ease},{margin})"
            fc.append(f"[{i}:v]split[lbg{j}][lfg{j}]")
            fc.append(f"[lbg{j}]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4,eq=brightness=-0.12:saturation=0.9,trim=duration={dur},setpts=PTS-STARTPTS[lbgx{j}]")
            fc.append(f"[lfg{j}]scale={fgw}:-2,trim=duration={dur},setpts=PTS-STARTPTS[lfgx{j}]")
            yexpr = f"{w['y']}-h/2" if w.get("y") is not None else "(H-h)/2"
            fc.append(f"[lbgx{j}][lfgx{j}]overlay=x='{x}':y='{yexpr}':eof_action=pass,setpts=PTS+{a0}/{fps}/TB[l{j}]")
        fc.append(f"{cur}[l{j}]overlay=eof_action=pass:enable='gte(n,{a0})*lt(n,{a1})'[lo{j}]"); cur = f"[lo{j}]"
    # footage shift for BEHIND windows (layout type "shift", dy > 0): the frame moves down by dy, the top dy rows are covered by the
    # card; the matte is shifted identically below, so the speaker's head overlaps the card's lower part
    shifts = [ly for ly in layouts if ly["type"] == "shift" and ly.get("dy", 0) > 0]
    def shifted(label_in, label_out, tag):
        c = label_in
        for j, ly in enumerate(shifts):
            dy = int(ly["dy"]); a0, a1 = ly["out_f"]
            fc.append(f"{c}split=3[{tag}a{j}][{tag}b{j}][{tag}c{j}]")
            if tag == "sf":   # footage: the rows uncovered by the shift show a blurred, darkened copy of the frame, never black
                fc.append(f"[{tag}c{j}]boxblur=30:3,eq=brightness=-0.15[{tag}bg{j}]")
                fc.append(f"[{tag}b{j}]crop=1080:{1920 - dy}:0:0[{tag}t{j}]")
                fc.append(f"[{tag}bg{j}][{tag}t{j}]overlay=x=0:y={dy}[{tag}s{j}]")
            else:             # matte: black above (nothing of the speaker is there)
                fc.append(f"[{tag}c{j}]nullsink")
                fc.append(f"[{tag}b{j}]pad=1080:{1920 + dy}:0:{dy}:black,crop=1080:1920:0:0[{tag}s{j}]")
            fc.append(f"[{tag}a{j}][{tag}s{j}]overlay=eof_action=pass:enable='gte(n,{a0})*lt(n,{a1})'[{tag}o{j}]"); c = f"[{tag}o{j}]"
        fc.append(f"{c}null{label_out}")
    shifted(cur, "[fgs]", "sf"); cur = "[fgs]"
    fc.append(f"{cur}split[fg2][fg2m]") if (a.matte and any(e["depth"] == "behind" for e in events)) else fc.append(f"{cur}null[fg2]")
    cur = "[fg2]"
    def overlay_events(cur, evs, tag):
        # shadow plates (alpha renders named <id>_shadow) go under their video card
        order = sorted(evs, key=lambda e: (e["start_f"], 0 if e["id"].endswith("_shadow") else 1))
        for j, ev in enumerate(order):
            if ev.get("native"):
                pr = ev["props"]; x, y, w, h = pr["box"]; crop = pr.get("crop"); z = pr.get("zoom", 1.0)
                chain = f"[{ev['_idx']}:v]fps={fps}" + (f",crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}" if crop else "")
                chain += f",scale={w}:{h}:force_original_aspect_ratio=increase" if pr.get("fit") == "cover" else f",scale={w}:{h}:force_original_aspect_ratio=decrease"
                chain += f",crop={w}:{h}" if pr.get("fit") == "cover" else f",pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color={pr.get('bg', 'white')}"
                chain += f",setsar=1,format=rgba,setpts=PTS+{ev['start_f']}/{fps}/TB[{tag}{j}]"
                fc.append(chain)
                fc.append(f"{cur}[{tag}{j}]overlay=x={x}:y={y}:eof_action=pass:enable='gte(n,{ev['start_f']})*lt(n,{ev['end_f']})'[{tag}o{j}]"); cur = f"[{tag}o{j}]"
                continue
            fc.append(f"[{ev['_idx']}:v]format=rgba,setpts=PTS+{ev['start_f']}/{fps}/TB[{tag}{j}]")
            fc.append(f"{cur}[{tag}{j}]overlay=eof_action=pass:enable='gte(n,{ev['start_f']})*lt(n,{ev['end_f']})'[{tag}o{j}]"); cur = f"[{tag}o{j}]"
        return cur
    behind = [e for e in events if e["depth"] == "behind"]; demoted = []
    if behind and a.matte:
        cur = overlay_events(cur, behind, "eb")                      # cards drawn on the footage
        fc += seg_chain(f"[{matte_idx}:v]", plan["segments"], st, "m")   # matte through the identical chain
        shifted("[m]", "[ms]", "sm")                                       # ... and the identical shift
        fc.append("[ms]format=gray,erosion,erosion,gblur=sigma=1.5[mf]")     # 2 px erode + ~3 px feather: hides the hair halo under the card
        fc.append("[fg2m][mf]alphamerge[pa]")                             # person + props cut out of the same footage
        win = "+".join(f"gte(n,{e['start_f']})*lt(n,{e['end_f']})" for e in behind)
        fc.append(f"{cur}[pa]overlay=eof_action=pass:enable='{win}'[person]"); cur = "[person]"
    elif behind:
        demoted = [e["id"] for e in behind]
        print("DEMOTED to top (no --matte):", ", ".join(demoted))
    top = [e for e in events if e["depth"] == "top"] + ([e for e in behind] if demoted else [])
    cur = overlay_events(cur, sorted(top, key=lambda e: e["start_f"]), "et")
    cur = overlay_events(cur, [e for e in events if e["depth"] == "front"], "ef")
    fc.append(f"{cur}format=yuv444p,subtitles=filename='{esc(a.ass)}':fontsdir='{esc(a.fontsdir)}':original_size=1080x1920,format=yuv420p[vout]")
    gpath = os.path.join(os.path.dirname(os.path.abspath(a.out)), "filtergraph_v2.txt"); open(gpath, "w").write(";\n".join(fc))
    color = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    if a.encoder == "vt":
        venc = ["-c:v", "h264_videotoolbox", "-b:v", "4M" if a.draft else "10M", "-maxrate", "6M" if a.draft else "14M", "-bufsize", "20M", "-profile:v", "high", "-level", "4.2",
                "-coder", "cabac", "-bf", "2", "-g", str(fps // 2), "-allow_sw", "1", "-pix_fmt", "yuv420p", *color]
    else:
        venc = ["-c:v", "libx264", "-preset", "veryfast" if a.draft else "medium", "-crf", "23" if a.draft else "18", "-g", str(fps // 2), "-bf", "2", "-pix_fmt", "yuv420p", "-threads", "8", *color]
    cmd = ["ffmpeg", "-v", "warning", "-y", *inputs, "-filter_complex_script", gpath, "-map", "[vout]", "-map", "1:a", *venc, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-movflags", "+faststart", "-t", str(plan["duration"]), a.out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print("\n".join(l for l in r.stderr.splitlines() if "Invalid DTS" not in l)[-3000:])
    if r.returncode: raise SystemExit(f"ffmpeg failed ({r.returncode})")
    json.dump({"out": a.out, "expected_frames": round(plan["duration"] * fps), "events": [e["id"] for e in events], "demoted": demoted, "layouts": [l["id"] for l in layouts],
               "matte": bool(a.matte), "encoder": a.encoder, "layouts_used": [{k: v for k, v in l.items() if k != "_idx"} for l in layouts]}, open(os.path.join(os.path.dirname(os.path.abspath(a.out)), "compose_report.json"), "w"), indent=1)
    print("rendered", a.out, "demoted:", demoted or "none")

if __name__ == "__main__":
    main()
