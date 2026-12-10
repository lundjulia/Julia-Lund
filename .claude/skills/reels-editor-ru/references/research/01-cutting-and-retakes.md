# Research 01 — One-take selfie clip → clean cut (Mac, ffmpeg + Whisper), 2026-11-20

Source: research subagent, web search + GitHub API (2026-11-20).

## Word-level timestamps (FA-Bench, human-labeled; word MAE ms on TIMIT clean)
| System | MAE ms | Notes |
|---|---|---|
| MFA (forced aligner) | 21.8 | gold standard, heavy setup |
| Qwen3-ForcedAligner-0.6B | 32.2 | runs on Metal via mlx-audio; commercially clean; 5-min audio limit |
| CrisperWhisper 2.0 | ~30–34 | verbatim fillers [UM]/[UH]; NON-COMMERCIAL license |
| WhisperX (wav2vec2 CTC) | 37.2 | boundaries systematically late; CPU-only on Mac (no Metal in CTranslate2) |
| stable-ts | 97 | Whisper-class |
| Whisper large-v3 / mlx-whisper / whisper.cpp DTW | 120–150 | systematically ~150 ms EARLY at start and end |

- mlx-whisper word_timestamps = port of openai-whisper DTW → Whisper-class error. Fastest text path on M-series.
- whisper.cpp: `-ml 1` is NOT alignment; real token timing is `--dtw <preset>` AND you must pass `-nfa` (flash attention silently disables DTW).
- Verdict: ASR for text → forced aligner (Qwen3-ForcedAligner via mlx-audio; fallback WhisperX CPU) → snap every boundary to 20 ms RMS energy envelope.

## Pauses and fillers
- auto-editor (6k stars, active): threshold 0.04, margin 0.2 s (asymmetric allowed), smooth min-cut/min-clip, exports EDL/NLE.
- whisper.cpp ships Silero VAD (`--vad -vt 0.5 -vsd 100 -vp 30`) — also a hallucination guard.
- Field-tested numbers: pause threshold ~0.45 s; pad-in 0.12 s / pad-out 0.18 s; min-clip 0.1 s; mid-sentence pauses cut only if ≥ 1 s; keep 0.25–0.35 s breathing pauses at sentence boundaries; 10–20 ms afade at every join; edge-check moves a cut into quiet if a word is still audible.
- Fillers: Whisper normalises um/uh away. initial_prompt with fillers raises recall 0.025→0.41 but adds hallucinations. Pragmatic: cut only isolated um/uh between pauses; let pause removal take the rest; accept misses. CrisperWhisper only if licensed.

## Retake / paraphrase detection
- Descript "Remove Retakes" keeps last, over-cuts deliberate repetition. Gling greys repeats.
- Key insight (cutbot-oss): transcribing the whole clip MERGES two attempts into one clean sentence. Split on pauses (silencedetect -30 dB, 0.18 s) and transcribe each run separately.
- cutbot retakes.py: abandoned take when following speech opens with ~same words (SequenceMatcher ≥ 0.6 on opening window; halved if first 2–3 words differ → protects "number one / number two"); max span 45 words / 25 s; ≤ 4-word aside allowed; chains collapse so last wins.
- Retake (AhmedHeshamEG): MiniLM cosine ≥ 0.82 AND rapidfuzz token_set ≥ 75; false-start rule; retake-brain SKILL.md rules: last COMPLETE attempt wins (~85%), completeness beats recency, fluency can override, correctness beats delivery, flag half-sentence splices, never cut rhetorical repetition.
- State of the art for "same idea restated → keep last": pause-split runs → lexical opening match → embedding similarity in ~25 s window → LLM arbiter for ambiguous → hard "never splice mid-breath-group" audio check.

## Hiding jump cuts
- Punch-in is the convention; alternate and keep subtle. direksethi reel.py cycles crop 1.12 / 1.0 / 1.16 / 1.0 / 1.08 / 1.0, 18% spare height above crop so face stays high. Hard-cut zoom, no easing.
- Face-based: detect face once per kept segment (MediaPipe BlazeFace), centre punch-in on it; no per-frame tracking needed for locked-off selfie.
- Morph cuts: only 2–4 frames, static background, small head displacement; no open-source talking-head morph; FILM is the primitive; ffmpeg minterpolate skips scene changes. Ranking: motion/B-roll > punch-in > 2–4 frame morph > dissolve (dissolve reads as error).
- Audio: 10–20 ms afade/acrossfade at every join; loudnorm -14 LUFS after.

## End-to-end open-source editors (all 0–8 stars, single-author, weeks old — borrow architecture, take no dependencies)
- cutbot-oss: whisper.cpp + stdlib, per-run ASR trick, retake heuristic, edge check, macOS Vision face boxes for caption placement, single ffmpeg pass.
- Retake: embedding+fuzzy clustering, best editorial rulebook, MCP server.
- raw-to-reel: most careful silence math (adaptive floor = noise 10th pct + 17 dB capped -35 dB, hysteresis, 12 ms fades), word-by-word ASS captions remapped to cut timeline.
- talking-head-autocut: all-Metal, 20 ms RMS boundary refinement, keeps breathing pauses.
- tightcut: GOP-aware cut (stream-copy keyframe spans, re-encode sub-GOP heads). declip: mandatory browser review, dry-run default.
- Infrastructure to use as-is: auto-editor; kajisho5/ffmpeg-skill (8.5k stars, MIT, 42 agent-callable ffmpeg tools incl. speech-aware silence, karaoke caption.py, fit.py 9:16, join.py xfade, verify-after-render); direksethi/talking-head-video-tools (punch-in cycle + karaoke ASS).

## Ranked recommendations
1. Timestamps: mlx-whisper large-v3-turbo text → Qwen3-ForcedAligner (mlx-audio) → RMS snap. Never cut on raw Whisper times.
2. Pauses/fillers: energy-based, asymmetric padding 0.12/0.18, min-clip 0.1, mid-sentence ≥ 1 s only, 12–15 ms fades; isolated um/uh only.
3. Retakes: per-run ASR → opening match → embeddings → LLM arbiter; last complete take; flag mid-sentence splices.
4. Cuts: alternating punch-in 1.0/1.08–1.16 centred on face, hard cut, tiny audio crossfade; no morph in v1.
5. Architecture: cutbot pipeline shape + Retake rules + raw-to-reel silence math + tightcut GOP render + ffmpeg-skill verify habit.

## Pitfalls
1. Whisper is not an aligner (150 ms early, rewrites disfluencies, merges retakes). 2. Clipped onsets/clicks/drift: asymmetric padding + min-clip + fades + re-encode; iPhone footage is VFR → convert to CFR first. 3. Retake detectors over-cut (emphasis, lists, half-sentence splices); add completeness rule, breath-group check, reviewable cut list, VAD guard against hallucinated phantom takes.
