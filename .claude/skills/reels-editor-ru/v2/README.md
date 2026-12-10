# v2 — the graphics layer (events on the footage)

Cards, screenshots, screen recordings and counters placed on the speaker's words, composited in one ffmpeg pass.
Stack: ffmpeg + the Python venv (`~/.cache/reels-editor/venv`: Playwright + Chromium, Pillow, numpy). No Node.

## Layout
- `presets/layout.json` — safe zone, caption band [1270, 1420], first event ≥ frame 66, tone ceilings, licence enum, alpha budget.
- `scripts/components.py` — registry of the 7 components (props, optional, external asset prop).
- `scripts/validate_timeline.py` — every rejection with its fix (schema, frames, tone density, safe zone, caption band, faces when a
  detector file is given, counter digits in the anchor words, name in must_names/transcript, licences, alpha budget).
- `components/_runtime.js` — `window.__setFrame(k)`: pauses every CSS/WAAPI animation, seeks it to k/fps, calls `onFrame(k, t)`.
- `components/<component>.html` — one template per component (`{{EV_JSON}}`, `{{FONTS_DIR}}`, `{{RUNTIME}}`).
  Done (2026-11-21): `card.text`, `card.screenshot` (focus/zoom keyframes + annotations in image px: circle, dot, hline, vline,
  callout, highlight, counting badge), `key.card` (glitch / typewriter / letter-spacing per letter, per-word colours, sub line),
  `counter` (pill, count-up from the frame clock), `stat.icons` (n of m pictograms). To do: `card.highlight` (OCR-placed), `name.card`, `chapter`.
- `scripts/matte.py` — macOS: Apple Vision person segmentation per BEHIND window (± 0.5 s), full-length `matte_src.mkv` (ffv1 gray,
  exact source frame count, gate M1), ~0.1 s/frame. Run with the venv (PyObjC is installed there). macOS only — on
  anything else, BEHIND events are composited as TOP and listed as demoted.
- `scripts/plan_bands.py` — runs BEFORE build_events: measures the face per band window and writes `top_h` + `src_y` into shots.json
  and the card box into the timeline (hairline under the band, chin ≥ 40 px above the caption band; band thins to 600 px if needed).
- `notes.card`: Apple Notes look, types `text` from `type_from_ms` to `type_to_ms` (sync to the reading), yellow highlight with
  handles on `highlight` at `highlight_at_ms`; `replaces_captions: true` + `scripts/hide_captions.py` hide the captions in its window.
- `video.card` (native): a screen recording or clip as a card (`file`, `in_s`, `crop` in source px, `box`, `fit`, `shadow`) behind
  or over the speaker; composited by compose.py from the file at 30 fps, with a rendered shadow plate under it.
- `layouts.type = shift` (written by plan_bands for BEHIND cards with `shift_overlap`): footage and matte move down `dy` px inside
  the window so the head overlaps the card's lower part. `card.screenshot` props `shadow`, `radius`, `inset`, `focus` (clipped).
  `key.card` prop `font: display` (your own display font, whole-word reveal).
- `layouts.type = top-third` in shots.json: footage cropped and pushed under a full-width top band (`top_h`, `src_y`, `punch`);
  the band itself is a TOP event with `"layout": "top-third"` (validator exempts it from the safe-zone x/y_min rule).
- `scripts/frame_stepper.py` — Playwright: HTML → straight-alpha PNG frames, 0.05–0.07 s/frame (S1).
- `scripts/build_events.py` — timeline.json → ev_<id>.html → frames → `ev_<id>.mov` (qtrle argb) + `events_manifest.json`; gate E1.
- `scripts/compose.py` — one ffmpeg pass: segments (plan.json) → layout windows (shots.json or `--broll` seconds) → BEHIND events →
  person layer (`--matte`, same crop chain, alphamerge) → TOP → FRONT → ASS captions → libx264 (`--encoder vt` for speed on a Mac).
  Without `--matte`, BEHIND events are composited as TOP and listed as demoted in `compose_report.json`.
- `scripts/qc_v2.py` — L1 frame count, E1 from the manifest, parity vs a reference render (frames + sampled pixel diff).
- `sfx/` — a sound pack goes here if you use cues (one file per cue, mapped by name; nothing is bundled).
- `../references/examples/v2/timeline-example.json` — a worked timeline to copy the shape from.

## Run (from the clip's work folder, e.g. work/2026-11-20-video2/v90)
```
V2=../../../v2; source ~/.cache/reels-editor/venv/bin/activate
python $V2/scripts/validate_timeline.py timeline.json --words words.json
python $V2/scripts/plan_bands.py shots.json timeline.json plan.json source_cfr.mp4   # band geometry from the face
python $V2/scripts/matte.py source_cfr.mp4 plan.json timeline.json matte_src.mkv      # only if the timeline has BEHIND events
python $V2/scripts/build_events.py timeline.json events
python $V2/scripts/compose.py plan.json events/events_manifest.json captions.ass mix.wav out.mp4 --style style.json --fontsdir fonts --broll broll_render.json
python $V2/scripts/qc_v2.py out.mp4 plan.json --manifest events/events_manifest.json --shots shots.json   # + L2c face vs captions
```

## Speed, measured on an Apple Silicon Mac

| Step | Result |
|---|---|
| alpha frames (Playwright stepper) | 0.071 s/frame, 0.061 with blur |
| compose, 90 s, no events | libx264 medium crf 18: 106 s · videotoolbox: 28 s |
| full run, 7 events | events built in 98 s; compose 73 s; QC v1 + v2 about 2 min |
| first event on a test clip | card.text TOP, 75 frames in 3.9 s, gates E1 and L1 green, captions untouched |

Use `--encoder vt` (videotoolbox) for the check renders and libx264 for the file you publish.
