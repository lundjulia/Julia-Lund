#!/usr/bin/env python3
"""Render an HTML composition to straight-alpha RGBA PNG frames by stepping its clock (S1: 0.07 s/frame on an M5).

The page must include components/_runtime.js (window.__setFrame). One Chromium per call; use render_many() for several pages.
CLI: frame_stepper.py page.html out_dir --frames N [--fps 30] [--w 1080 --h 1920]
"""
import os, time, argparse
from playwright.sync_api import sync_playwright

def _render_page(page, html, out_dir, frames):
    os.makedirs(out_dir, exist_ok=True)
    page.goto("file://" + os.path.abspath(html))
    page.wait_for_function("document.fonts.status === 'loaded'")
    page.evaluate("() => { for (const an of document.getAnimations()) an.pause(); }")
    t0 = time.time()
    for k in range(frames):
        page.evaluate("(k) => window.__setFrame(k)", k)
        page.screenshot(path=os.path.join(out_dir, f"{k:04d}.png"), omit_background=True, type="png")
    return time.time() - t0

def render_many(jobs, w=1080, h=1920):
    """jobs: [(html, out_dir, frames)] -> [seconds]"""
    times = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-gpu-vsync", "--force-device-scale-factor=1"])
        page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        for html, out_dir, frames in jobs:
            times.append(_render_page(page, html, out_dir, frames))
        browser.close()
    return times

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("html"); ap.add_argument("out"); ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--fps", type=int, default=30); ap.add_argument("--w", type=int, default=1080); ap.add_argument("--h", type=int, default=1920)
    a = ap.parse_args()
    dt = render_many([(a.html, a.out, a.frames)], a.w, a.h)[0]
    print(f"{a.frames} frames in {dt:.1f} s = {dt / a.frames:.3f} s/frame")

if __name__ == "__main__":
    main()
