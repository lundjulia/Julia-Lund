#!/usr/bin/env python3
"""Render the edit in one ffmpeg video pass from the untouched CFR source.

Usage: render.py plan.json style.json captions.ass broll.json mix.wav out.mp4 [--fontsdir DIR] [--draft]
broll.json: [{"file": "stills/x.jpg", "start": out_s, "end": out_s, "zoom": 1.06}]  (full-screen cutaways)
Audio must already be mixed (audio.py) to mix.wav matching the plan timeline.
"""
import sys, json, subprocess, os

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


def esc(p):
    return p.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")

def main():
    plan_p, style_p, ass_p, broll_p, mix_p, out = sys.argv[1:7]
    args = sys.argv[7:]
    fontsdir = args[args.index("--fontsdir") + 1] if "--fontsdir" in args else "assets/fonts"
    draft = "--draft" in args
    if draft:   # a draft is a preview for the owner, never the delivered file: the name says so
        d, b = os.path.split(out)
        if not b.startswith("draft_"):
            out = os.path.join(d, "draft_" + b); print(f"--draft: writing {out}")
    else:
        require_approval(os.path.dirname(os.path.abspath(plan_p)))
    plan = json.load(open(plan_p)); st = json.load(open(style_p)); broll = json.load(open(broll_p))
    fps = plan["fps"]
    src = plan.get("source", "source_cfr.mp4")
    inputs = ["-i", src, "-i", mix_p]
    VIDEO_EXT = (".mov", ".mp4", ".m4v")
    for b in broll:
        b["start"] = round(round(b["start"] * fps) / fps, 4); b["end"] = round(round(b["end"] * fps) / fps, 4)
        if b["file"].lower().endswith(VIDEO_EXT):
            # video B-roll from the archive: decode only the window (+0.2 s overrun), rotation metadata applied by ffmpeg
            inputs += ["-ss", str(b.get("in", 0.0)), "-t", str(b["end"] - b["start"] + 0.3), "-i", b["file"]]
        else:
            inputs += ["-loop", "1", "-framerate", str(fps), "-i", b["file"]]
    fc = []
    # video segments with punch-in crops (face kept high: top share of spare height)
    names = []
    for s in plan["segments"]:
        p = s["punch"]
        w, h = int(round(1080 / p / 2) * 2), int(round(1920 / p / 2) * 2)
        x = (1080 - w) // 2; y = int((1920 - h) * st["punch_top_share"])
        crop = f",crop={w}:{h}:{x}:{y},scale=1080:1920:flags=lanczos" if p != 1.0 else ""
        fc.append(f"[0:v]trim=start={s['src_in']}:end={s['src_out']},setpts=PTS-STARTPTS{crop}[v{s['k']}]")
        names.append(f"[v{s['k']}]")
    # tpad: the concatenated video ends on the last whole source frame, up to 2 frames before the audio does (the plan
    # duration is not a multiple of 1/fps); cloning the last frame for 0.5 s lets -t cut both streams at the same place
    fc.append("".join(names) + f"concat=n={len(names)}:v=1:a=0,fps={fps},setsar=1,tpad=stop_mode=clone:stop_duration=0.5[vcat]")
    cur = "[vcat]"
    for j, b in enumerate(broll):
        # windows are switched by FRAME NUMBER (a window end such as 20.466667 s rounded to 4 decimals became 20.4667 and
        # the lt(t,end) test kept the B-roll one frame too long in v4); the B-roll frames run 0.2 s past the end: a still whose
        # last frame lands before the next frame tick leaves one frame of footage showing (seen in v7)
        dur = b["end"] - b["start"] + 0.2
        if b["file"].lower().endswith(VIDEO_EXT):
            if b.get("fit", "full") == "full":
                # portrait clip: fill the frame (hard cut, no slide, 1-3 s cutaways)
                fc.append(f"[{2+j}:v]fps={fps},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,trim=duration={dur},setpts=PTS+{round(b['start']*fps)}/{fps}/TB[b{j}]")
            else:
                # landscape clip: its own proportion over a blurred, darkened copy of itself (same treatment as a still)
                fc.append(f"[{2+j}:v]fps={fps},setsar=1,split[bg{j}][fg{j}]")
                fc.append(f"[bg{j}]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4,eq=brightness=-0.12:saturation=0.9,trim=duration={dur},setpts=PTS-STARTPTS[bgx{j}]")
                fc.append(f"[fg{j}]scale=1080:-2,trim=duration={dur},setpts=PTS-STARTPTS[fgx{j}]")
                fc.append(f"[bgx{j}][fgx{j}]overlay=x=(W-w)/2:y=(H-h)/2:eof_action=pass,setpts=PTS+{round(b['start']*fps)}/{fps}/TB[b{j}]")
            fc.append(f"{cur}[b{j}]overlay=eof_action=pass:enable='gte(n,{round(b['start']*fps)})*lt(n,{round(b['end']*fps)})'[o{j}]")
            cur = f"[o{j}]"
            continue
        fgw = b.get("width", 960)
        # photo at its own aspect ratio over a blurred, darkened copy of itself; slides in from the
        # right (even) or left (odd) over `slide` seconds with ease-out, then holds
        slide = b.get("slide", 0.4); margin = (1080 - fgw) // 2
        ease = f"(1-pow(1-t/{slide},3))"
        # after the slide the still HOLDS: a slow drift steps one pixel every few frames and reads as
        # a glitch (overlay has no sub-pixel positioning)
        if j % 2 == 0:
            x = f"if(lt(t,{slide}),1080-(1080-{margin})*{ease},{margin})"
        else:
            x = f"if(lt(t,{slide}),-{fgw}+({fgw}+{margin})*{ease},{margin})"
        fc.append(f"[{2+j}:v]split[bg{j}][fg{j}]")
        fc.append(f"[bg{j}]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4,eq=brightness=-0.12:saturation=0.9,trim=duration={dur},setpts=PTS-STARTPTS[bgx{j}]")
        fc.append(f"[fg{j}]scale={fgw}:-2,trim=duration={dur},setpts=PTS-STARTPTS[fgx{j}]")
        yexpr = f"{b['y']}-h/2" if "y" in b else "(H-h)/2"   # optional vertical centre of the still
        fc.append(f"[bgx{j}][fgx{j}]overlay=x='{x}':y='{yexpr}':eof_action=pass,setpts=PTS+{round(b['start']*fps)}/{fps}/TB[b{j}]")
        fc.append(f"{cur}[b{j}]overlay=eof_action=pass:enable='gte(n,{round(b['start']*fps)})*lt(n,{round(b['end']*fps)})'[o{j}]")
        cur = f"[o{j}]"
    fc.append(f"{cur}format=yuv444p,subtitles=filename='{esc(ass_p)}':fontsdir='{esc(fontsdir)}':original_size=1080x1920,format=yuv420p[vout]")
    graph = ";\n".join(fc)
    open("filtergraph.txt", "w").write(graph)
    venc = ["-c:v", "h264_videotoolbox", "-b:v", "4M" if draft else "10M", "-maxrate", "6M" if draft else "14M", "-bufsize", "20M",
            "-profile:v", "high", "-level", "4.2", "-coder", "cabac", "-bf", "2", "-g", str(fps // 2), "-allow_sw", "1", "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    cmd = ["ffmpeg", "-v", "warning", "-y", *inputs, "-filter_complex_script", "filtergraph.txt", "-map", "[vout]", "-map", "1:a",
           *venc, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-t", str(plan["duration"]), out]
    print(" ".join(cmd)[:400], "...")
    r = subprocess.run(cmd, capture_output=True, text=True)
    # videotoolbox + B-frames makes ffmpeg print one "Invalid DTS ... replacing by guess" per GOP; harmless (frame count
    # and timestamps are verified by qc.py G1 and edge_check.py), so keep them out of the log
    print("\n".join(l for l in r.stderr.splitlines() if "Invalid DTS" not in l)[-3000:])
    if r.returncode:
        raise SystemExit(f"ffmpeg failed ({r.returncode})")
    print("rendered", out)

if __name__ == "__main__":
    main()
