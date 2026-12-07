# Workflow — exact commands

All commands run inside the work folder with the venv active. `S` is the skill folder, `M` the Whisper model.

```bash
S=~/.claude/skills/reels-editor            # or wherever this skill lives
M=~/.cache/reels-editor/models/ggml-large-v3-turbo-q5_0.bin
source ~/.cache/reels-editor/venv/bin/activate
mkdir -p work/2026-11-20-slug && cd work/2026-11-20-slug && ln -sfn $S/assets/fonts fonts
cp "/path/to/IMG_1234.MOV" source.MOV
```

## 0. Preferences (first run in a project)

```bash
test -f preferences.json || cp $S/references/preferences.example.json preferences.json   # then fill it in WITH the owner
```
No `preferences.json` means the style has never been agreed: ask the questions in SKILL.md ("First run"), write the
file, and only then ingest. `style.json` for the work folder is built from it.

## 1. Ingest (run in the background, ~3 min per 150 s)

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate -of default=nk=1:nw=1 source.MOV
# smaller than 1080x1920? SAY SO NOW: everything below renders 1080x1920, so a 720p source is upscaled and soft.
ffmpeg -v error -y -i source.MOV -r 30 -vsync cfr -c:v h264_videotoolbox -b:v 20M -pix_fmt yuv420p -an source_cfr.mp4
ffmpeg -v error -y -i source.MOV -vn -ac 1 -ar 48000 -c:a pcm_s16le audio48.wav
ffmpeg -v error -y -i audio48.wav -ar 16000 audio16.wav
python $S/scripts/energy.py audio48.wav energy.json --min-pause 0.20
L=$(python $S/scripts/lang.py)        # "auto" unless caption_language is set in preferences.json
whisper-cli -m "$M" -f audio16.wav -l "$L" -np -nt -otxt -of full_transcript >/dev/null 2>&1
python $S/scripts/runs_transcribe.py audio16.wav energy.json runs_pieces.json --model "$M" --min-pause 0.22
whisper-cli -m "$M" -f audio16.wav -l "$L" -otxt -of full_transcript -nt     # whole-file pass: INPUT to merge_text
python $S/scripts/merge_text.py runs_pieces.json full_transcript.txt runs.json
python $S/scripts/align.py audio16.wav runs.json energy.json words.json
cp $S/references/examples/style.json style.json      # then edit key_phrases, must_names
python $S/scripts/suspect_words.py words.json style.json --json suspect.json   # sounds transcribed as words
```
Language: nothing is hardcoded. `runs_transcribe.py` passes the resolved language on (`auto` lets the
transcriber detect it) and writes what it detected into `runs_pieces.json`, `merge_text.py` carries it into
`runs.json`, and `align.py` and `qc_words.py` read it from there — so the aligner is never asked to align one
language as another. Set it explicitly with `caption_language` in `preferences.json`, `REELS_LANG=de`, or
`--lang de`. The filler words of that language come from `scripts/lang.py`.

Several clips: concatenate the CFR copies and the audio first (`ffmpeg concat demuxer`), then continue as one file.

Read `full_transcript.txt` and `runs.json` side by side: the per-piece runs show restarts the whole-clip transcript
merges away. Re-transcribe any unclear piece on its own (`ffmpeg -ss A -t B` → `whisper-cli`) before deciding.

## 2. Cut

```bash
python $S/scripts/plan_cuts.py words.json runs.json decisions.json energy.json plan.json cut_table.md
python $S/scripts/diagnose.py plan.json words.json energy.json none      # writes unaligned.json
python $S/scripts/plan_cuts.py words.json runs.json decisions.json energy.json plan.json cut_table.md   # again: possible fillers
```
`decisions.json` keys: `drop_runs` (exact run text; matches every run with that normalised text — beware "Thank you." vs
"Thank you, everyone"), `drop_word_spans` (`from`/`to`/`occurrence` by normalised tokens across ALL words, dropped ones
included), `drop_words`, `drop_regions` (owner-ticked possible fillers, by source time), `keep_notes`,
`optional_cuts_to_reach_90s` (ranked; the cut table prints cumulative lengths). Words that cannot be cut (no silence
around them) stay in the audio and are hidden from captions — the cut table lists them.

To make a shorter variant of an approved cut: copy the folder, add the cuts to `decisions.json`, re-run plan_cuts, then
`python $S/scripts/remap_windows.py old/plan.json plan.json broll.json titles.json`.

## 3. Captions and titles

```bash
python $S/scripts/captions.py plan.json style.json captions.ass --fix fixes.json --highlight highlights.json --titles titles.json --fontsdir fonts
python $S/scripts/place_titles.py source_cfr.mp4 plan.json titles.json style.json $S/assets/models/haarcascade_frontalface_default.xml
python $S/scripts/fontcheck.py captions.ass fonts
```
captions.py prints which cards were shrunk to fit; check `captions_cards.json` for cards shown under 0.25 s (listed in
the report if any remain). Titles: `{"text","start","end","kind":"title"|"name"|"steps","sub","steps":[...]}` in output
seconds. place_titles writes `y`; a card it cannot place off the face is reported — drop it or move it to the top band.
Note: place_titles assumes the caption block height of the style; with 104 px two-line blocks the band under the face
is usually gone, so name cards need the top band or are dropped.

## 4. B-roll

See `broll-sourcing.md`. Then `broll.json`:
```json
[{"file": "broll_dl/clip.mov", "in": 15.0, "start": 16.83, "end": 20.48, "fit": "full", "source_url": "<where the clip came from>",
  "why": "'the same desk every morning' — the desk clip, vertical (Sep)", "optional": false}]
```
Find the output time of the words a cutaway belongs to with `python $S/scripts/anchors.py plan.json words.json "every morning" "dog"`
(prints start/end in the edit timeline; windows start on the first word and run 1–3 s).
`fit`: `full` (vertical clip fills the frame) or `blur` (horizontal clip over a blurred copy — only when unavoidable).
Stills: `{"file": "stills/x.jpg", "start", "end", "width": 960, "y": 760}` slide in from alternating sides.
Windows are switched by frame number; keep 1–3 s per cutaway; start ≥ 2.2 s.

## 5. Storyboard (stop here for approval)

```bash
python $S/scripts/storyboard.py plan.json captions_cards.json broll.json titles.json source_cfr.mp4 storyboard.png --extra beats.json
# send storyboard.png + storyboard.md + cut_table.md, WAIT for the owner, and only then:
python $S/scripts/approve.py storyboard.md "<what the owner said>"       # render.py and qc.py refuse without this
```
Write `storyboard.md`: a table (beat · out time · the spoken words · on screen + link · title), B-roll share, what was cut,
the length decision with the 90 s order and cumulative lengths, possible fillers, lines flagged for a listen, and what
you still have to do before the render. Send `storyboard.png` + `storyboard.md`. Wait.

## 5b. Graphics (v2) — cards, screenshots, screen recordings, behind-the-speaker layer

`V2=$S/v2`. Write `timeline.json` (events) and `shots.json` (cutaways, from `broll.json` or by hand). Examples:
`examples/v2/timeline-*.json`. Components: `key.card` (Montserrat caps with glitch/typewriter, or your own display font with `font: display`),
`card.screenshot` (image + `focus` crop + annotations: highlight, circle, callout, dashed lines, counting badge, zoom),
`video.card` (a screen recording as a card), `counter`, `stat.icons`, `card.text`. Depth: `behind` (person matte), `front`.

```bash
python $V2/scripts/validate_timeline.py timeline.json --words words.json --must-names "A,B"   # every rejection with its fix; exit 1 = stop
python $V2/scripts/plan_bands.py shots.json timeline.json plan.json source_cfr.mp4            # card boxes from the speaker's face (front cards above the head)
python $V2/scripts/matte.py source_cfr.mp4 plan.json timeline.json matte_src.mkv              # only if any event is behind; Apple Vision, ~0.1 s/frame
python $V2/scripts/build_events.py timeline.json events                                       # alpha clips per event + manifest (gate E1)
python $V2/scripts/compose.py plan.json events/events_manifest.json captions.ass mix.wav final_v1.mp4 --style style.json --fontsdir fonts --shots shots.json --matte matte_src.mkv
python $V2/scripts/qc_v2.py final_v1.mp4 plan.json --manifest events/events_manifest.json --shots shots.json   # L1, E1, L2c (face vs captions)
```
A `notes.card` with `replaces_captions` needs `python $V2/scripts/hide_captions.py captions.ass timeline.json captions_cards.json captions_notes.ass`
and compose with `captions_notes.ass`. Then `qc.py` as below on the composed file. Storyboard = real frames from a `--encoder vt` check render, one per event plus the
first/last frames of every window, at full resolution. Delete `events/ev_*.mov` and check renders after QC.

## 6. Render and verify

```bash
python $S/scripts/audio.py plan.json audio48.wav mix.wav
python $S/scripts/render.py plan.json style.json captions.ass broll.json mix.wav final_v1_raw.mp4 --fontsdir fonts
python $S/scripts/speed.py final_v1_raw.mp4 final_v1.mp4 1.01        # only if ≤ 8 % over 90 s; else cut more
python $S/scripts/qc.py final_v1_raw.mp4 plan.json captions_cards.json style.json energy.json qc_report.md --model "$M" --fontsdir fonts
python $S/scripts/edge_check.py final_v1_raw.mp4 plan.json broll.json --strip check_edges.png
python $S/scripts/qc_edges.py plan.json energy.json
python $S/scripts/sheet.py final_v1_raw.mp4 plan.json style.json sheet.png cuts.png --every 4
ffmpeg -v error -i final_v1.mp4 -f null -          # decodes end to end
```
Optional, slow (re-aligns the render): `python $S/scripts/qc_words.py final_v1_raw.mp4 plan.json words.json` flags a boundary
word that came out > 30 % shorter than in the source (a clipped "ambitious" is how this started).
Then extract and LOOK at the frames with the title, each key card and each cutaway (`ffmpeg select='eq(n\,N)'`).
Gates: G1 duration/frames, G2 re-transcription WER ≤ 8 %, G2b `must_names` present, G3 safe zone, G3b ad-safe (expected
fail at 70 %), G4 cut boundaries, G5 black/frozen, G6 loudness, G7 overlaps, G8 punctuation mid-card / two-line cards.
A failing gate → fix the cause → `final_v2` … Never deliver with a red gate other than G3b.

## 7. Deliver

`report.md` (template: `examples/report-example.md`). Delete every older `final_v*.mp4` and `*_raw.mp4`; keep one.
Add any new ruling to `RULES.md` with the date, so the next edit starts from it.
