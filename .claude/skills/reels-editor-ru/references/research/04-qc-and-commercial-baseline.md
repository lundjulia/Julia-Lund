# Research 04 — Commercial baseline + local QC / audio finishing (2026-11-20)

Source: research subagent, web search. Key points kept; full links in session transcript.

## Commercial baseline (what we must beat)
- Descript (Underlord): remove retakes / fillers / word gaps, Studio Sound, eye contact. Complaints: retake removal too aggressive, Studio Sound at 100% sounds robotic and clips word ends (use 70–85%), filler removal leaves abrupt jump cuts. API in open beta (REST + MCP), credits-based. $16–24/mo.
- Opus Clip: clipping, word-level captions, AI b-roll, active-speaker reframe. Complaints: credit opacity, caption desync after edits. API yes (no captions-only endpoint). $29/mo.
- Captions / Mirage: AI edit (zooms, captions, SFX, b-roll), eye contact. API: Add Captions $0.15/min. Complaints: desync after edits, credits burn.
- Submagic: word captions, Magic Zooms (speech-emphasis punch-ins), Magic B-rolls, silence cuts. API on Business ($69/mo). Complaints: b-roll relevance weak.
- VEED: Subtitle API via fal.ai from $0.10/min (accepts SRT). Gling/Timebolt/Wisecut: rough-cut only, no API.
- 2026 entrants: AutoCut (recommends 100 ms cut padding; <50 ms is abrupt), 1of10 AutoCut (A-roll incl. retakes), StoryCut, AutoEdit (Claude-powered Premiere plugin), ReelsCut, ChatCut.
- Three features users rate as the biggest visible difference: (1) clean consistent audio, (2) tight but non-choppy cuts (padding, energy-minimum cut points), (3) word-level burned-in captions (Meta: +12% view time). Runner-up: punch-in zooms 15–20% at sentence breaks to hide jump cuts.

## Audio cleanup (outdoor phone)
- Benchmark (PESQ): afftdn 2.09, arnndn 2.15, RNNoise 2.46, DeepFilterNet3 3.05; MossFormer2_SE_48K 3.15 (self-reported); resemble-enhance 2.84.
- DeepFilterNet3 MLX / Core ML runs at RTF ~0.03 on M-series. Caveat: transcribe from RAW audio (DFN output degrades Whisper WER ~20%), denoise afterwards, moderate strength, one model only.
- Apple AUSoundIsolation ('vois') is a public Audio Unit usable offline from a small Swift CLI.
- Ranked: highpass 80–100 Hz → DeepFilterNet3 (default) → MossFormer2 (hard cases) → AUSoundIsolation (A/B) → resemble-enhance denoise only → afftdn fallback.

## Loudness
- Instagram normalizes to ~-14 LUFS; YouTube Shorts and TikTok keep uploaded level. Target: -14 LUFS integrated, TP -1.5 dBTP, LRA ≤ 11.
- ffmpeg two-pass loudnorm with linear=true; read `normalization_type` in pass-2 JSON (silent fallback to dynamic); `-ar 48000` after. Gate the render: |I+14| ≤ 1 LU, TP ≤ -1 dBTP.

## Self-verification
- Re-transcribe render → normalize → jiwer WER vs intended captions; separate exact check for proper nouns/numbers. Forced alignment (WhisperX / CrisperWhisper) for timing, not raw Whisper timestamps.
- Clipped onsets: cut at energy minima, 100–200 ms margins, 5–10 ms acrossfade; verify RMS ±50 ms around each cut and forced-align first/last word of each kept segment.
- blackdetect / freezedetect / silencedetect; rendercheck, rendiff-probe.
- Safe zones (no official pixel spec): keep text clear of bottom ~300–320 px, right ~100–120 px, top ~210 px on 1080x1920. Assert caption bounding boxes render-side; OCR cross-check (PaddleOCR) on sampled frames.
- A/V sync: force CFR + aresample=async=1 before cutting; ffprobe start_time/duration check; SyncNet only on flagged files.

## Vision-model review
- No benchmark for VLM caption-typo catching from contact sheets; small fonts degrade OCR. Two-tier: typos via OCR + string diff (VLM adjudicates mismatches) on native-res caption bands; crops/cuts via numbered, timecoded 3x4–4x4 contact sheets ≤2576 px long edge, strict JSON keyed by tile.

## Cover frame
- MediaPipe Face Landmarker blendshapes (eyeBlink, mouthSmile, jawOpen) → hard-reject blink/off-axis/mid-consonant → Laplacian sharpness on face crop → weighted score → top 3 to Claude. Sample on vowels/pauses using word timestamps. InsightFace is non-commercial; MediaPipe Apache-2.0.

## Top pitfalls
1. Choppy word-clipping cuts. 2. Over-processed robotic audio. 3. Wrong/desynced captions under platform UI; loudnorm silent dynamic fallback.
