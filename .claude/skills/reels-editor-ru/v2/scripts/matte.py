#!/usr/bin/env python3
"""Foreground matte for BEHIND events: Apple Vision person segmentation (macOS), computed only inside the BEHIND windows ± pad,
black elsewhere; written as matte_src.mkv (ffv1, gray, 1080x1920, EXACTLY the source frame count: gate M1) on the SOURCE timeline.
The compositor feeds it through the identical cut/crop chain and erodes/feathers it there.

Usage: matte.py source_cfr.mp4 plan.json timeline.json matte_src.mkv [--pad 0.5] [--windows-only]
Run with an interpreter that has PyObjC + numpy (macOS: /usr/bin/python3, or the venv if `import Vision` works).
"""
import sys, os, json, argparse, subprocess, tempfile, glob, time
import numpy as np

def vision_mask(path, req_cls):
    import Vision, Quartz
    from Foundation import NSURL
    src = Quartz.CIImage.imageWithContentsOfURL_(NSURL.fileURLWithPath_(path))
    req = Vision.VNGeneratePersonSegmentationRequest.alloc().initWithCompletionHandler_(None)
    req.setQualityLevel_(Vision.VNGeneratePersonSegmentationRequestQualityLevelAccurate)
    req.setOutputPixelFormat_(Quartz.kCVPixelFormatType_OneComponent8)
    h = Vision.VNImageRequestHandler.alloc().initWithCIImage_options_(src, {})
    ok, err = h.performRequests_error_([req], None)
    if not ok: raise SystemExit(f"Vision failed on {path}: {err}")
    pb = req.results()[0].pixelBuffer()
    Quartz.CVPixelBufferLockBaseAddress(pb, 1)
    w, hh = Quartz.CVPixelBufferGetWidth(pb), Quartz.CVPixelBufferGetHeight(pb); bpr = Quartz.CVPixelBufferGetBytesPerRow(pb)
    arr = np.frombuffer(Quartz.CVPixelBufferGetBaseAddress(pb).as_buffer(bpr * hh), dtype=np.uint8).reshape(hh, bpr)[:, :w].copy()
    Quartz.CVPixelBufferUnlockBaseAddress(pb, 1)
    return arr

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("source"); ap.add_argument("plan"); ap.add_argument("timeline"); ap.add_argument("out")
    ap.add_argument("--pad", type=float, default=0.5); ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args(); fps = a.fps
    plan = json.load(open(a.plan)); tl = json.load(open(a.timeline))
    nsrc = int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", a.source], capture_output=True, text=True).stdout.strip())
    # BEHIND windows: output frames -> source frames, ± pad, merged
    def src_t(t_out):
        for s in plan["segments"]:
            if s["out_in"] - 1e-6 <= t_out <= s["out_out"] + 1e-6: return s["src_in"] + (t_out - s["out_in"])
        return None
    wins = []
    for e in tl["events"]:
        if e["depth"] != "behind": continue
        f0, f1 = e["start_f"], e["end_f"]
        for seg in plan["segments"]:   # an event may span a cut: one window per overlapped segment
            o0, o1 = round(seg["out_in"] * fps), round(seg["out_out"] * fps)
            lo, hi = max(f0, o0), min(f1, o1)
            if lo < hi:
                s0 = src_t(lo / fps) - a.pad; s1 = src_t(hi / fps) + a.pad
                wins.append([max(0, int(s0 * fps)), min(nsrc, int(s1 * fps) + 1)])
    wins.sort(); merged = []
    for w in wins:
        if merged and w[0] <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], w[1])
        else: merged.append(w)
    total = sum(b - a_ for a_, b in merged)
    print(f"source {nsrc} frames; {len(merged)} window(s), {total} frames to segment:", merged)
    t0 = time.time(); masks = {}; size = None
    with tempfile.TemporaryDirectory() as td:
        for wi, (fa, fb) in enumerate(merged):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.source, "-vf", f"select='between(n,{fa},{fb - 1})'", "-vsync", "0", "-q:v", "2", os.path.join(td, f"w{wi}_%05d.jpg")], check=True)
            files = sorted(glob.glob(os.path.join(td, f"w{wi}_*.jpg")))
            if len(files) != fb - fa: raise SystemExit(f"window {wi}: extracted {len(files)} frames, expected {fb - fa}")
            for k, f in enumerate(files):
                m = vision_mask(f, None); size = m.shape; masks[fa + k] = m; os.remove(f)
            print(f"  window {wi}: frames {fa}-{fb} done ({time.time() - t0:.0f} s)")
    hh, w = size
    print(f"Vision mask size {w}x{hh}; {total} frames in {time.time() - t0:.0f} s = {(time.time() - t0) / max(1, total):.2f} s/frame")
    # stream every source frame (black outside the windows) -> ffv1 gray at 1080x1920
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{hh}", "-r", str(fps), "-i", "-",
           "-vf", "scale=1080:1920:flags=bilinear", "-c:v", "ffv1", "-pix_fmt", "gray", a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE); black = np.zeros((hh, w), np.uint8).tobytes()
    for n in range(nsrc):
        p.stdin.write(masks[n].tobytes() if n in masks else black)
    p.stdin.close(); p.wait()
    got = int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", a.out], capture_output=True, text=True).stdout.strip())
    print(f"M1 matte frames {got} / source {nsrc}:", "ok" if got == nsrc else "FAIL")
    json.dump({"windows_src_frames": merged, "frames": got, "mask_size": [w, hh]}, open(a.out + ".json", "w"), indent=1)
    sys.exit(0 if got == nsrc else 1)

if __name__ == "__main__":
    main()
