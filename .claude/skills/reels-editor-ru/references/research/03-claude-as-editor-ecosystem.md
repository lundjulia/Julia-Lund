# Research 03 — Claude Code as a talking-head Reels editor: ecosystem (2026-11-20)

Source: research subagent (~25 extended searches, ~35 page/repo reads). Reddit/X search backends unavailable; failure reports come mostly from practitioner blogs and READMEs.

## Most-cited write-ups
- Prajwal Tomar (X, 26 Oct 2026): Claude Code + HyperFrames + Node/FFmpeg/Whisper. One folder (raw clips, 2 reference reels, CLAUDE.md, exports). Claude writes STYLE.md from references; stops at preview; after render appends 5 lessons to STYLE.md. Broke: 21/172 caption words timed inside pauses; VO 5 dB off; misread URL in screen rec. Self-rated ~80% of human editor.
- Igor Kosolapov (26 Sep 2026): style as NUMBERS (cut count, pace, pauses, face share, graphics share, caption length, fonts, colours, loudness) saved as per-creator skill; editor skill generic. Contact sheet of every shot before render; post-render compare to style. 10–20 min per edit cycle; render 2–4 min per minute of reel.
- Nanna Munkholm (17 Oct 2026): FFmpeg + whisper + HyperFrames + Epidemic Sound MCP. Review loop: watch on phone, spoken notes, each note becomes a rule; contradicting note REPLACES old rule. Pre-publish: watch once muted, once at phone size. Failures: music pumping, whooshes on every cut, one reel took 8 versions. "Faster yes, better too early to say."
- Vladilen Minin (RU, 13 Oct 2026): 22 skills + custom /reel orchestrator; Remotion excluded ("don't run two engines"). Gaps > 0.55 s → 0.12–0.24 s breath; captions ≤ 22 chars, ≤ 2 lines, ≥ 0.5 s; Reels safe zone 360–1420 px vertical. Cut table shown, nothing changes until approved. Failures: retake detector Latin-only (ignored Cyrillic); captions covered face; cached font Latin-only → silent glyph substitution → pre-render font-coverage check. "Claude cannot hear" — every report must state what was not verified.
- YouTube: Christian Peverelli (978k views): Claude Code + Parakeet ASR + HyperFrames + Epidemic Sound + FFmpeg; 1,400-line skill Claude wrote itself; ~$24 tokens/video; feedback = timestamped notes then "add it to the skill". Stockton Walbeck (10-year editor): "storyboard is 80% of the edit"; 10-step line with QC between steps; "one-shot editing is almost certainly not true"; simple edit ~30 min.
- XDA: Whisper collapsed rapid repeats into one timestamp so retakes survived every pass; brand names misheard. clixie: 37-s clip = 4 renders ≈ 10% of a Max 5-h window; word edges ~120 ms off; logo in draft missing in final; don't render in parallel.

## Engines
- HyperFrames (heygen-com/hyperframes): Apache-2.0, ~85k stars, v0.9.55 (15 Nov 2026), very active. HTML+CSS+GSAP → headless Chrome frame-seek → FFmpeg; deterministic. 9 skills, ~450 catalog blocks (captions, transitions). Limits: render ~35–50 s per 10 s of 1080p on M2 Pro (30 s ≈ 3 min); HEVC sources need auto-proxy; talking-head audio drift bug fixed (PR #4511); Chromium 147+ needs ≥ 0.4.2. Fit: caption/graphics/compositing layer on top of an ffmpeg cut, not the cutter.
- Remotion skills: 7.6k stars; React + bundler; company licence ≥ 4 people. Fine if React already present.

## ffmpeg-first cutters
- kajisho5/ffmpeg-skill (MIT, ~8.5k): 42 stdlib tools with contract --json, doctor, MCP; silence (margin, filler removal only with measured word timings, time-map re-times subtitles), caption (SRT/ASS, safe-area wrap, karaoke), fit (9:16), look (contact sheet), check (platform spec grader), verify; every tool returns an `unverified` list. No face tracking; stream-copy cuts snap to keyframes.
- MakeMyClip/editor (MIT, active): whisper.cpp local; silence --dry-run, remove-retakes, cut-words, check --sheet (flags cuts that may clip a word), undoable steps, NLE export.
- social-media-skills/video-editing-skill (MIT, 7 stars, rules are gold): edit.json cut list with reasons; edit-plan.md approval before render; thresholds: tight preset gap > 0.30 s, beat 0.22 s, skip removals < 0.25 s; out-points snap to noise floor (+250/−200 ms) because ASR ends 50–150 ms early; ≤ 60 pieces per filter graph, edges rounded to frame grid (anti-drift); punch-in 1.1× (cap 1.2×, eye line 38%) at cuts ≥ 1 s or after 4 s; warnings > 190 wpm or > 45% removed; cuts.jpg of biggest cuts; A/V duration diff > 1 frame = warning.
- louisedesadeleer/cut-video (~120): Montreal Forced Aligner boundaries (10–20 ms) instead of Whisper; amplitude check so laughs aren't cut.
- browser-use/video-use (~31k): "LLM reads the video, never watches it"; ElevenLabs Scribe hard dep; edl.json → ffmpeg; self-check ±1.5 s around every cut, ≤ 3 re-renders; 30 ms audio fades.
- KyaniteLabs/kinocut (272): 206 MCP tools, pre-flight validation, black-frame/silence/loudness gates, "Video Receipt" log.

## HyperFrames talking-head kits
- kurbaitaev/ghost-editor (MIT, 651): 19 style recipes, marks bad "tries", review page with a frame at every cut, self-check (pauses, levels, caption size, b-roll budget, nothing on face), tested EN + RU; 15–25 min machine time per 60-s reel on M3 Air.
- artemnovitckii/claude-editing-skills (MIT, 89): transcript-driven workflows incl. split-screen; JSON spec anchoring every visual to a spoken word; RobustVideoMatting cutout; contact sheet with IG safe zones drawn in red.
- nateherkai/herk-edit-kit (3.0k): 15 skills, validators for caption timing; retake detector Latin-only.
- tenfoldmarc/video-edit-skill (161): best-take-per-line, named looks per section, every cut frame checked.
- krusemediallc/video-editor-agent (183): reel-style-clone → STYLE-GUIDE.md; video-qa; video-review-canvas (hosted review page, frame-accurate scrubber, timeline comments).
- Anthropic's own skills repo has NO video skill.

## Best practices that recur
- Pipeline: probe → transcribe (word timings cached by file hash) → plan (cut JSON with reason per cut) → human approval → ONE ffmpeg pass from untouched source → captions retimed from the same transcript (never re-transcribe the cut) → QC → optional post with separate yes.
- Phone approval: transcript-first cut table; storyboard/beat sheet before graphics; contact sheets with safe zones; 10 s → 15 s → full preview escalation; draft quality first; timeline-comment review page; "watch once muted, once at phone size"; timestamped notes then "add the lesson to the skill".
- Style: STYLE.md from reference reels, numeric where possible, replace-not-append; reload every session.
- Self-verification: A/V duration diff ≤ 1 frame; frames either side of every cut; re-transcribe final and diff; loudness/pace/removal-% warnings; font glyph coverage pre-check; cut-may-clip-word detector; explicit `unverified` list; "Claude cannot hear" disclaimer.

## Failure modes and fixes
- Word-timing drift/clipped words → forced aligner or noise-floor snapping, 0.15–0.25 s handles, frame-grid rounding, single filter graph.
- Retakes survive → Whisper collapses repeats; list "possible retakes" for a human rather than auto-cut silently.
- Nervous pacing → don't cut pauses < ~0.4 s; alternate 1.0×/1.1×; keep 0.15–0.2 s breath.
- Captions → face zone + safe area; no burned + SRT double; font glyph check; Pillow PNG captions if no drawtext.
- Audio → Claude can't hear: rules (-14 LUFS, bed −16 dB under voice, 30 ms fades), human listens at every cut.
- Wrong B-roll/taste → real assets only, 2 transitions max, explicit face zone, reference edit supplied.
- Math/length → scripts compute durations, never the model.
- Render loops/cost → storyboard gate, draft quality, 10-s preview, sequential renders, clear sessions at ~200k tokens.

## Top 5 reusable ideas
1. Transcript-first approval with cut table; cuts as JSON in source seconds; one ffmpeg pass from original.
2. Measure word edges (aligner / noise floor), A/V duration ≤ 1 frame.
3. Notes-become-rules STYLE.md, numeric, replace-not-append.
4. Contact-sheet QC with safe zones + frames around every cut + re-transcribe-and-diff; list what was NOT verified.
5. Storyboard gate before graphics; draft render before final; phone review page with timestamps.

## Read in full before building
1. social-media-skills/video-editing-skill (rules + edit_video.py). 2. kajisho5/ffmpeg-skill (tool contract, verify pattern). 3. kurbaitaev/ghost-editor + krusemediallc video-qa / video-review-canvas.
