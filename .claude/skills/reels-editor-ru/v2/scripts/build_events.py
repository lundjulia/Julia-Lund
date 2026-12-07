#!/usr/bin/env python3
"""Generator: timeline.json -> one HTML page per event -> RGBA frames (frame_stepper) -> ev_<id>.mov (qtrle, lossless alpha).

Usage: build_events.py timeline.json out_dir [--fonts DIR] [--only ev03,ev04] [--keep-png]
Writes out_dir/ev_<id>.html, out_dir/ev_<id>.mov and out_dir/events_manifest.json. Gate E1 per event: frame count exact,
something visible within the first 3 frames. Components live in v2/components/<component>.html with {{EV_JSON}}, {{FONTS_DIR}},
{{RUNTIME}} placeholders; a component without a template is reported, never silently skipped.
"""
import sys, os, json, argparse, subprocess, shutil, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_stepper import render_many
from PIL import Image
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); V2 = os.path.dirname(HERE)
COMP_DIR = os.path.join(V2, "components")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("timeline"); ap.add_argument("out")
    ap.add_argument("--fonts", default=next((d for d in (os.path.join(os.path.dirname(V2), "assets", "fonts"), os.path.join(os.path.dirname(V2), "skills", "reels-editor", "assets", "fonts")) if os.path.isdir(d)), "fonts")); ap.add_argument("--only", default="")
    ap.add_argument("--keep-png", action="store_true")
    a = ap.parse_args()
    tl = json.load(open(a.timeline)); fps = tl["fps"]; os.makedirs(a.out, exist_ok=True)
    only = set(x for x in a.only.split(",") if x)
    fonts = "file://" + os.path.abspath(a.fonts); runtime = "file://" + os.path.join(COMP_DIR, "_runtime.js")
    jobs, meta, missing = [], [], []
    natives = []
    for ev in tl["events"]:
        if only and ev["id"] not in only: continue
        if ev["component"] == "video.card":          # composited by compose.py straight from the file; optional shadow plate
            natives.append(ev)
            if ev["props"].get("shadow"):
                n = ev["end_f"] - ev["start_f"]
                page = {"id": ev["id"] + "_shadow", "component": "shadow.plate", "fps": fps, "frames": n, "reveal_ms": ev.get("reveal_ms", 220), "props": {"box": ev["props"]["box"], "radius": ev["props"].get("radius", 0), "exit_ms": ev["props"].get("exit_ms", 0)}}
                html = open(os.path.join(COMP_DIR, "shadow.plate.html")).read().replace("{{EV_JSON}}", json.dumps(page)).replace("{{RUNTIME}}", runtime)
                hp = os.path.join(a.out, f"ev_{ev['id']}_shadow.html"); open(hp, "w").write(html)
                png = os.path.join(a.out, f"ev_{ev['id']}_shadow_png"); shutil.rmtree(png, ignore_errors=True)
                jobs.append((hp, png, n)); meta.append((dict(ev, id=ev["id"] + "_shadow", component="shadow.plate"), hp, png, n))
            continue
        tpl = os.path.join(COMP_DIR, ev["component"] + ".html")
        if not os.path.exists(tpl): missing.append(f"{ev['id']}: no template for {ev['component']} ({tpl})"); continue
        n = ev["end_f"] - ev["start_f"]
        if ev["component"] == "card.screenshot":
            f = ev["props"]["file"]; ev["props"]["image_size"] = list(Image.open(f).size); ev["props"]["file"] = "file://" + os.path.abspath(f)
        page = {"id": ev["id"], "component": ev["component"], "fps": fps, "frames": n, "reveal_ms": ev.get("reveal_ms", 300), "props": ev["props"]}
        html = open(tpl).read().replace("{{EV_JSON}}", json.dumps(page)).replace("{{FONTS_DIR}}", fonts).replace("{{RUNTIME}}", runtime)
        hp = os.path.join(a.out, f"ev_{ev['id']}.html"); open(hp, "w").write(html)
        png = os.path.join(a.out, f"ev_{ev['id']}_png"); shutil.rmtree(png, ignore_errors=True)
        jobs.append((hp, png, n)); meta.append((ev, hp, png, n))
    if missing:
        print("\n".join("MISSING " + m for m in missing))
    manifest = []; bad = []
    for ev in natives:
        manifest.append({"id": ev["id"], "component": "video.card", "depth": ev["depth"], "start_f": ev["start_f"], "end_f": ev["end_f"], "frames": ev["end_f"] - ev["start_f"],
                         "file": ev["props"]["file"], "native": True, "props": ev["props"], "E1": True})
        print(f"{ev['id']} video.card       {ev['depth']:6s} {ev['end_f'] - ev['start_f']:4d} frames  (native, composited from the file)")
    if not jobs:
        if natives: json.dump(manifest, open(os.path.join(a.out, "events_manifest.json"), "w"), indent=1); return
        raise SystemExit("nothing to build" if missing else "no events")
    times = render_many(jobs)
    for (ev, hp, png, n), dt in zip(meta, times):
        mov = os.path.join(a.out, f"ev_{ev['id']}.mov")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", os.path.join(png, "%04d.png"), "-c:v", "qtrle", "-pix_fmt", "argb", mov], capture_output=True, text=True)
        if r.returncode: raise SystemExit(f"{ev['id']}: ffmpeg qtrle failed: {r.stderr[-800:]}")
        got = int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", mov], capture_output=True, text=True).stdout.strip() or 0)
        vis = max(int(np.asarray(Image.open(os.path.join(png, f"{k:04d}.png")).convert("RGBA"))[..., 3].max()) for k in range(min(3, n)))
        e1 = (got == n) and vis > 0
        if not e1: bad.append(f"{ev['id']}: frames {got}/{n}, max alpha in first 3 frames {vis}")
        if not a.keep_png: shutil.rmtree(png, ignore_errors=True)
        manifest.append({"id": ev["id"], "component": ev["component"], "depth": ev["depth"], "start_f": ev["start_f"], "end_f": ev["end_f"],
                         "frames": got, "file": mov, "render_s": round(dt, 2), "s_per_frame": round(dt / n, 3), "E1": e1})
        print(f"{ev['id']} {ev['component']:16s} {ev['depth']:6s} {n:4d} frames  {dt:5.1f} s  ({dt / n:.3f} s/frame)  E1 {'ok' if e1 else 'FAIL'}")
    json.dump(manifest, open(os.path.join(a.out, "events_manifest.json"), "w"), indent=1)
    if bad: raise SystemExit("E1 failed:\n" + "\n".join(bad))

if __name__ == "__main__":
    main()
