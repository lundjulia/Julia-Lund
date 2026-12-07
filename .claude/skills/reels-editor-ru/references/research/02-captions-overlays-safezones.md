# Research 02 — Captions, overlays, safe zones for 1080x1920 (ffmpeg-first Mac), 2026-11-20

Source: measured locally with ffmpeg-full (libass + harfbuzz + fontconfig + videotoolbox) and the bundled Montserrat files.

## Caption engines
- libass/ASS (recommended): custom fonts via `subtitles=...:fontsdir=`; \pos \an \bord \shad \blur \1c/\3c/\4c \fad \t all render; HarfBuzz shaping (kerning OK for the the display font). Per-word yellow highlight: do NOT use \k (spoken words stay switched; and the word must also be uppercased) → generate one Dialogue event per word-state. Soft edge: `\bord2 \3c&H000000& \3a&H40& \blur1.2 \shad2 \4c&H000000& \4a&H80&`. Pitfalls: 10 ms granularity; chroma-subsampled stripe artifacts at glyph edges (ffmpeg #11140) → `format=yuv444p` → subtitles → `format=yuv420p`; silent font substitution (check `-loglevel verbose` "fontselect"); pass `original_size=1080x1920` and set `ScaledBorderAndShadow: yes`; ASS colours are &HBBGGRR& with inverted alpha; escape the folder path (spaces, colons).
- drawtext: fine kerning since 6.1 but one colour per instance, hard shadow only, no scale animation → timers/watermarks only.
- Remotion: best typographic ceiling; @remotion/captions TikTok-style pages; minutes per render; licence $25/seat/mo for companies > 3 people (likely applies to the owner's team).
- HyperFrames: Apache-2.0, HTML/CSS → Chrome → ffmpeg; ~30 fps for a simple comp, slower with video + captions; no licence cost; younger docs.
- Pillow PNG + single overlay: same FreeType ceiling; use for cover frame, circle stickers, pills, split-screen plates; keep `format=rgba` in chain.
- MoviePy 2.x: slowest; skip.

## Safe zones (1080x1920)
| Platform | Top | Bottom | Left | Right | Source |
|---|---|---|---|---|---|
| YouTube Shorts (ad safe) | 288 | 672 | 48 | 192 | Google Universal Video Ad Safe Zones PDF |
| Instagram Reels (ad safe) | 269 (14%) | 672 (35%) | 65 (6%) | 65 (6%) | Meta Reels ads guide |
| TikTok (measured) | 240 | 660 | 120 | 120 (+180 px button column lower-right) | ManyPixels |
- Ad-grade intersection: x 120–888, y 288–1248. Organic UI dead zone (third-party measurements): bottom ~290–340 px, right ~120 px, top ~210–250 px → organic-safe vertical band ≈ 360–1420 px.
- The references' two-line block centred at ~70% (y≈1344) ends ~1420: fine for organic posts, NOT ad-safe (bottom > 1248). If clips may be boosted, centre at ~58–62%.

## Style patterns 2025–26
- 2–4 words per card for fast talking heads, 1–2 lines; Submagic: max 15 chars/line; captions ≥ 0.5 s.
- Sentence case + one highlighted word = the "clean/premium" look most 2025–26 guides recommend for educational talking heads (ALL CAPS = Hormozi/hype). Montserrat most-cited clean font. One accent colour (yellow most common), 1–2 emphasised words per card max.
- Animation: one entrance only (pop 1.0→1.08→1.0 or none). Size: practitioner templates ~60–84 px Montserrat (6–8% of width). Evidence for any of it: vendor claims only; A/B on own retention.

## Overlays in ffmpeg
- Ken Burns: zoompan has integer-position jitter (#4298) → upscale still (scale=4000:-1) first, zoom ≤ 1.08 over the shot, fps=30, s=1080x1920.
- Split-screen: photo `scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960`; speaker `crop=1080:960:0:<face y>`; `vstack` (same width/pix_fmt, setsar=1).
- Circle sticker: pre-made RGBA PNG from Pillow is simplest; otherwise alphamerge + overlay.
- Encode: `h264_videotoolbox -profile:v high -level 4.2 -coder cabac -bf 2 -g 15 -b:v 10M -maxrate 14M -bufsize 20M -allow_sw 1 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart`; `-q:v` silently overrides `-b:v`. Filters run on CPU regardless (no GPU subtitles). H.264 for Instagram; YouTube accepts HEVC.
- Upload specs: YouTube H.264 High, 2 B-frames, closed GOP ½ fps, 8 Mbps @1080p30, AAC-LC 48 kHz 384 kbps, faststart. Instagram re-encodes to ~3.5–5 Mbps → upload 8–12 Mbps. Loudness -14 LUFS / -1 dBTP two-pass loudnorm before encode.

## Ranked
1. libass/ASS burned in by ffmpeg (per-word-state events, fontsdir with exact weight files, PlayRes 1080x1920, yuv444p sandwich, videotoolbox encode). 2. Pillow RGBA PNG + single overlay for non-text graphics. 3. Remotion/HyperFrames only if CSS-level design later outweighs 5–10x slower render (and licence for Remotion). 4. drawtext for timers only. MoviePy: skip.
