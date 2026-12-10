#!/usr/bin/env python3
"""Gentle overall speed-up to land under a length target (pitch preserved).
Usage: speed.py in.mp4 out.mp4 FACTOR   (FACTOR 1.00–1.08; above that speech sounds rushed)"""
import sys, subprocess
src, out, f = sys.argv[1], sys.argv[2], float(sys.argv[3])
assert 1.0 <= f <= 1.08, "keep the speed-up at or below 8%"
cmd = ["ffmpeg", "-v", "warning", "-y", "-i", src, "-filter_complex", f"[0:v]setpts=PTS/{f}[v];[0:a]atempo={f}[a]", "-map", "[v]", "-map", "[a]",
       "-c:v", "h264_videotoolbox", "-b:v", "10M", "-maxrate", "14M", "-bufsize", "20M", "-profile:v", "high", "-level", "4.2", "-coder", "cabac", "-bf", "2", "-g", "15",
       "-allow_sw", "1", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-r", "30",
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out]
subprocess.run(cmd, check=True)
d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
print(f"speed x{f}: {out} = {float(d):.1f} s")
