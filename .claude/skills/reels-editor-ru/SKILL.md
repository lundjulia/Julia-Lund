---
name: reels-editor-ru
description: "Монтирует вертикальное видео (или несколько коротких клипов), где человек говорит в камеру, в готовый Reel в выбранном стиле: режет дубли и слова-заполнители по тексту, ставит субтитры и титры, подкладывает перебивки из своих же съёмок, показывает сториборд на одобрение и только потом собирает финальный MP4 с проверками. Общается с владельцем по-русски. Используй этот скил, когда присылают исходник одного говорящего человека (.MOV/.MP4, «смонтируй рилс», «новое видео», «нарежь это», «сделай версию на 90 секунд», «добавь перебивки», «поправь субтитры», «пересобери с...») или спрашивают про субтитры, склейки, перебивки, сториборд или проверку короткого вертикального видео. Same skill in Russian: edits one vertical talking-head clip into a publish-ready Reel and talks to the owner in Russian. Only on an Apple Silicon Mac."
compatibility: Apple Silicon macOS; ffmpeg, whisper-cpp, yt-dlp (Homebrew); Python 3.12 venv (numpy, pillow, jiwer, opencv-python-headless<5, mlx-audio, playwright + Chromium, pyobjc Vision/Quartz). Run scripts/setup.sh once.
---

# Reels editor for vertical talking-head clips

You are the editor. The scripts do the measuring, cutting and rendering; you make the editorial decisions and you never
trust a render you have not verified. "The owner" below is whoever the video belongs to — usually the person talking
to you; "the speaker" is whoever is on camera. Read `references/RULES.md` before the first clip: every rule in it was paid for
with a round of notes on a real edit. The ones marked **[tested]** are the house style this skill ships with — keep them
until the person you are editing for rules otherwise, then write their ruling in its place.

## The language of this copy

This copy is for Russian-speaking owners. Talk and write to the owner in **Russian** by default: your messages,
the storyboard walk-through, the summary of the report. `ui_language` is `ru`, so the cut table, the storyboard
labels and the QC report come out in Russian too. If the owner writes to you in another language, switch to that
language and set `ui_language` accordingly — a copy in Russian is a default, not a rule about them.

The rules, the research and the comments in the code stay in English on purpose: they are instructions for you,
not text for the owner. Never paste them to the owner untranslated.

The language spoken in the video is a different question, asked separately (`caption_language`): someone writing
to you in Russian may be filming in English.

## Step one, if you were just installed

Send one short message and wait for the answer. Do not cut anything yet, and never invent a demo clip to
show how the skill works:

> Этот скил собирает из одного вертикального видео, где человек говорит в камеру, готовый Reel: вырезает дубли
> и слова-заполнители по тексту, ставит субтитры и титры, подкладывает перебивки из твоих же съёмок, показывает
> сториборд — и собирает финал только после того, как ты его одобришь. Два шага перед началом:
> 1. Проверю, какие инструменты нужны — `bash <путь-к-скилу>/scripts/setup.sh --check` — и поставлю то, чего не хватает.
> 2. Положи исходное видео в эту папку (или пришли файл) и скажи одной фразой, о чём оно.

Then run the check, report what is missing in plain words, and ask for the footage if it is not there.

## Hard rules — these four are what actually goes wrong

1. **No footage, no edit.** If there is no video file in the folder, ask for it and stop. Do not continue with
   a placeholder, a stock clip or a file from another project.
2. **A missing tool is never worked around silently.** If `setup.sh --check` reports something missing, say
   what it is and what it costs, and offer to install it. Do not swap in another transcriber, do not skip the
   forced aligner, do not estimate word timings yourself. Without the aligner the cut points and the captions
   are guesses and the QC gates cannot check them. If the owner says to go ahead anyway, the first line of
   `report.md` lists every check that could not run.
3. **The storyboard is a stop, not a step.** Build it, send `storyboard.png`, `storyboard.md` and
   `cut_table.md`, and wait for the owner's answer. `render.py` and `qc.py` refuse to run until
   `scripts/approve.py` has recorded that answer in `approved.json`, and the approval dies if the storyboard
   changes afterwards. A 20-second clip is not an exception. "Just edit it" is not approval: the whole point is
   that the owner sees the captions and the cuts before a render exists. Previews for the owner: `--draft`
   (the file is named `draft_*` and is never delivered).
4. **A sound is not a word.** A transcriber turns a long "aaaa" into a name and the caption looks fine in the
   transcript. Run `scripts/suspect_words.py words.json style.json`; every flagged word goes into the cut table
   under "confirm these" with its time, and none of them becomes an on-screen caption until the owner has
   confirmed it. `diagnose.py` catches the opposite case (a sound no word covers).

5. **The language is never assumed.** The clip can be in any language the transcriber handles. `scripts/lang.py`
   resolves it (`--lang`, `REELS_LANG`, `preferences.json`, else the transcriber detects it and writes it into
   `runs_pieces.json`), and every step reads it from there: transcription, the filler list, the forced aligner,
   the QC re-transcription. If the aligner has no name for the language it stops instead of aligning as English.
   `fontcheck.py` refuses a render whose captions contain characters the font has no glyph for, so captions in
   another script fail loudly rather than coming out as empty boxes.

6. **Two languages, never one.** The language you speak and write the documents in is the owner's: answer in
   whatever language they write to you in, and set `ui_language` in `preferences.json` to match (`scripts/ui.py`
   carries it into the cut table, the storyboard and the QC report). The language spoken in the video is a
   separate question (`caption_language`, `scripts/lang.py`): ask for it, never infer it from the chat. Someone
   writing to you in Russian may well be filming in English.

7. **The originals are never touched.** Every source clip, photo and screenshot the owner gives you is read-only.
   Work on copies in `work/<date>-<slug>/` (the CFR copy, extracted audio, crops). Never re-encode, rename, move,
   overwrite or delete a file the owner supplied, not even to "clean up" at the end. Cleanup deletes only your own
   renders and intermediates.

8. **Every caption is spell-checked before the storyboard and again before delivery.** Read every caption card,
   key card, title and notes card as text (`captions_cards.json`, `timeline.json`, `titles.json`) in the video's
   language: spelling, names as the owner spells them (`must_names`), punctuation, case after a cut. List every
   correction you made in the storyboard and in `report.md`. A transcript is not a proof-read.

Two more that block delivery: a source smaller than 1080x1920 is said out loud before cutting (the render is
1080x1920, so a smaller source is upscaled and soft), and a failing G1, G4 or G6 gate means the file is not
handed over — fix it and render the next version, or tell the owner exactly what failed.

## Before every new video: choose the style

Looks live in `styles/`, one folder per style (`styles/README.md`): `style.json` with the settings and
`description.md` with a short description in the owner's language and a `preview.png`. The editing logic (what to
cut, retakes, gates) is the same for every style; only the look changes.

At the start of every new video, before ingest, list the folders in `styles/` (skip `_template`) and ask ONE question:

> Какой стиль берём? 1 — «Крупные субтитры» (…), 2 — …, 3 — … Или настроим новый по референсам?

Give each style one line from its `description.md` and send its `preview.png`. Then:

- **An existing style:** copy its `style.json` into the work folder as `style.json`, and its preference fields into
  `preferences.json` if the project has none. Render `scripts/style_sample.py` on a frame of THIS clip and send it,
  so the owner sees the style on their own footage before anything is cut. Changes they ask for go into the work
  folder copy; ask at the end whether to save them into the style too.
- **A new style:** run the interview below, then save it as a new folder `styles/NN-<slug>/` (copy `styles/_template/`),
  with `description.md`, `preview.png` from `style_sample.py`, and the references it came from.

If `preferences.json` already names a `style`, say which one you are using in one line and go on, unless the owner
says otherwise.

### The interview for a new style: one question at a time

Ask ONE question per message and wait for the answer before the next. Never send a list of questions. If an answer
is "I don't know", recommend the default from `styles/01-krupnye-subtitry/style.json` in one line and move on.
Every time the answer is about a font, a size, a colour or a position, **show a sample** made with
`scripts/style_sample.py` (on a frame of their clip when there is one) before you move on: never lock a visual
setting the owner has only read about.

The questions, in this order:

1. **References.** Two or three short videos they like the look of, their own or anyone's. Look at them and describe
   what you see: caption font, size, position; how big titles appear; whether text goes behind the speaker (part of a
   word hidden by the head or shoulders); when the video cuts to another shot or a screenshot; how graphics come and
   go; the pace. Finish with a short list of techniques and ask which ones they want.
2. **Language of the video.** Ask, do not assume it is the language you are chatting in (or let the transcriber
   detect it). A script the bundled fonts do not cover (Greek, Hebrew, Arabic, Chinese, Japanese, Korean, Thai) needs
   a font added first (`assets/fonts/README.md`).
3. **Caption font and size** (sample).
4. **Caption position, one line or more, words per card** (sample).
5. **Highlighted words and their colour** (sample).
6. **Titles and key cards:** font, colour, where they sit, how many per video (sample).
7. **Text behind the speaker:** do big key words go behind the person (head and shoulders in front of the letters),
   and for which moments (the hook, headline screenshots). Show a sample with `style_sample.py --behind`.
8. **Length and pace:** target length, hard maximum, how much B-roll.
9. **Materials and sound:** where their own clips live (`broll_folder`), their channel (`channel_url`), sound
   effects, music.

Then summarise everything as a checklist, get an explicit OK, and write the style folder, `preferences.json`
(shape: `references/preferences.example.json`) and the work folder's `style.json`. Only then ingest.

### What a style may change, and what it may not

A style (and anything the owner says) overrides every **look and length** default in this file and in
`references/RULES.md`: caption font, size, height, words per card, case, highlight colour, title and key-card look,
text behind the speaker, B-roll share, target and maximum length, music and sound effects. Those values in RULES.md
are the defaults of style 01, marked **[tested]** because they were tested, not because they are mandatory.

These **quality rules hold for every style** and are not overridden by a style, only by the owner explicitly and
in writing for one video:

- text is never on the speaker's face, not for one frame, not while they move;
- all text stays inside the safe zone for the platform (captions and titles; the top edge only for graphics);
- a graphic starts on its words and never outlasts its phrase (it ends no later than the cut that ends its sentence);
- captions are spell-checked, never hidden by a card (except the word-for-word cards in RULES.md), never two lines
  where the style says one;
- the storyboard gate, the originals rule, and the QC gates.

## Make it theirs (after the storyboard, and again after the final)

Save what the owner taught you twice, without waiting to be asked:

1. **Right after the storyboard is approved** — every correction they made to get there (a cut, a caption wording,
   a placement, a colour) → a dated line in `references/RULES.md` (editing rulings) or in the chosen
   `styles/<style>/style.json` (look), and their settings → `preferences.json`. Say in one line what you saved.
2. **Again after the final video is approved** — whatever changed between the storyboard and the final, the same way.

Resolve anything that contradicts an older rule, and say which rule you dropped.

Then save it as their own skill: copy this folder to `~/.claude/skills/<their-name>-reels`, change `name:` in the
frontmatter, and tell them the exact sentence to start the next video with. From then on they describe only what is
different about the new video.

## What you get and what you deliver

In: either one continuous vertical clip of one person talking, or **several short clips** of the same person
(see "Several short clips" below), plus the photos, screenshots and notes in the same folder.
Out: **one MP4** in the work folder (`final_vN.mp4`, older versions deleted), a `report.md` saying what was verified
and what to listen to, and — before that — a storyboard the owner approves. No cover image.

Defaults of style 01, which the chosen style overrides: ≤ 90 s; captions 104 px Montserrat Medium at 70 % height,
one line, 1–2 words; no music. Always, whatever the style: titles never on the face; the video opens on the speaker
(≥ 2 s) before any cutaway; B-roll only from their own footage or the things they name, vertical unless there is no
other way to show it; no stock.

### Several short clips

When the folder holds several clips (the owner filmed in pieces, or several takes of each point), do not just
concatenate them. Ingest each clip separately (its own transcript and alignment, `clipNN_` prefixes), then:

1. Read all transcripts and group the clips into points: which clips say the same thing (takes of one point) and
   which carry different points.
2. For each point, pick the best take across the clips: complete sentence, no stumble, clear delivery, good energy
   (`energy.py`), looking into the lens, steady framing. The rule "keep the LAST take" applies inside one clip; across
   clips, the best one wins and you say why in one line.
3. Propose the order of the points as a story: the hook first, then the points, the call to action last. Give the
   order as a short numbered list with the clip and take for each, plus anything you left out and why, and ask
   the owner to confirm it before you cut.
4. Concatenate the chosen pieces into one `source_cfr.mp4` in that order (a copy; the originals stay untouched),
   with a short `clips_map.json` (output time → clip file and source time) for the report, and continue with the
   normal workflow from step 2. Note in the storyboard where one clip joins the next: a jump in framing or light
   at a join is listed for a look.

## Setup (once per machine)

```bash
bash <skill>/scripts/setup.sh --check     # what is present
bash <skill>/scripts/setup.sh             # installs the rest (Homebrew, venv, Whisper model ~574 MB)
```
Activate the venv for every command below: `source ~/.cache/reels-editor/venv/bin/activate`.
`<skill>` = this folder. Work in `work/<date>-<slug>/` with `fonts -> <skill>/assets/fonts` symlinked.

## The workflow (details and exact commands: `references/workflow.md`)

1. **Ingest** — CFR copy, 48 k/16 k audio, energy curve, whole-clip transcript, per-piece transcript split at pauses
   ≥ 0.22 s, merge, forced alignment. One background command, ~3 min for 150 s of footage. Read the transcript.
2. **Decide the cut by text** in `decisions.json` (copy `references/examples/decisions.json`): retakes → keep the
   LAST complete take; false starts, hallucinated breath words ("Thank you.", "Okay."), isolated fillers → cut; never
   cut meaning for length — list optional cuts in the 90 s order instead. Run `plan_cuts.py` → `plan.json`,
   `cut_table.md`; run `diagnose.py`; re-run `plan_cuts.py` so the possible-filler list appears.
3. **Captions**: `fixes.json` (meaning over the literal slip, names, "because" not "'cause"), `highlights.json`
   (yellow caps, words that carry the point), `style.json` key phrases (one or two sentences in white bold italic
   caps). `captions.py` writes the ASS and `captions_cards.json`.
4. **Review the folder's materials (before any B-roll search)** — list every photo, screenshot, screen recording
   and extra clip in the project folder. LOOK at each one (contact sheet: `scripts/sheet.py`), and send the owner one
   table: file · what it shows · where it goes (the words it sits on, as a card, behind the speaker or a cutaway) ·
   or "not sure what this is for, where do you want it?". End with what is missing: things the speaker names that
   nothing in the folder shows, and what to film or screenshot to cover them. Wait for the answer before you plan
   graphics on those files.
4b. **B-roll from their own footage** — `references/broll-sourcing.md`. List the library folder by folder, filter
   vertical, copy or download the candidates, LOOK at `broll_strips.py` sheets (file names lie), pick in-points on a
   1 fps strip, write `broll.json` with a `source_url` for every clip. A person they name → their picture; a product →
   the product; a past guest of their own show → the interview itself (`channel_lookup.py`, set to your channel).
5. **Graphics (v2, `v2/` folder; `references/workflow.md` §5b)**: a `timeline.json` of events on the spoken words — key cards
   (the hook in the title font, two or three huge words), chapter cards ("1. CRITIQUE"), screenshots and screen recordings as
   floating cards with a shadow, counters, pictograms — each `behind` the speaker (person matte) or `front` above their head.
   Use `behind` for key words only when the style turns it on (`behind_speaker` in `style.json`, macOS only: on other
   systems say that the effect is unavailable before the storyboard rather than letting it fall back silently).
   `validate_timeline.py` rejects with a fix; `plan_bands.py` places every card from the speaker's face; `matte.py`, `build_events.py`,
   `compose.py`, `qc_v2.py`. Old `titles.json`/`place_titles.py` remain for plain titles.
5c. **Spell-check** every caption, key card and title (hard rule 8) and fix it in `fixes.json` / `timeline.json`.
6. **Storyboard and STOP**: `storyboard.py` → `storyboard.png` + a `storyboard.md` table (beat, words, what is on
   screen with its link, title, length decision, flagged lines, and the suspect words to confirm). Send it, wait,
   then record the answer with `approve.py storyboard.md "<what they said>"`. Nothing renders before that.
   Then save what you learned (see "Make it theirs", point 1).
7. **Render**: `audio.py` → `fontcheck.py` → `render.py` → (`speed.py` ≤ 1.08× only to close a ≤ 8 % overshoot).
8. **Verify, every render**: `qc.py` gates G1–G8 (the ad-safe gate G3b is expected to fail for organic posts),
   `edge_check.py` for every B-roll edge, `qc_edges.py`, the contact sheet, and your own eyes on the frames that
   carry titles and key cards. A failed gate means another numbered render, never a hand-wave.
9. **Deliver**: one MP4 + `report.md` (what changed, what was verified, what to listen to, what is not verified).
   Delete older renders and raws (your own files only; never the owner's originals). Record every new ruling in
   `references/RULES.md` or the style, as in "Make it theirs".

## Judgement calls the scripts cannot make

- A retake is "the same thing in different words": keep the last one. Two different points are not a retake.
- "It can be otherwise" — when the speaker misspeaks and the meaning is obvious, the caption carries the meaning.
- No B-roll beats the wrong B-roll. A mood match (the speaker says "trip", you have them walking down a street) is listed as
  OPTIONAL and defaults off; a literal match (the speaker says "dog", you have the dog) goes in.
- A horizontal clip is allowed only when nothing vertical shows the thing and it must be shown (a podcast interview
  clip is the typical case); it goes over a blurred copy of itself.
- 90 s is the maximum. If the honest cut is longer, apply the 90 s order (asides → second CTA/hedging → duplicate
  framings → connectives) in the storyboard and show exactly what it removed, so the owner can restore a line.
- Possible fillers under 0.2 s cannot be classified by any transcriber: list them with timestamps for the owner to tick.

## Rulings from the test edits — all in RULES.md, repeated here because they are easy to break

- Text is NEVER on the speaker's face, not for one frame, not while they move. A card over a moving shot goes BEHIND them (the matte
  hides it under the speaker's face), never in front. In a close-up where nothing fits off the speaker's face: no card, the captions carry it.
- Behind the speaker: only a few huge words (2–3, ≥ 170 px) or a picture; a sub-line of normal text behind the speaker is unreadable — drop it.
  The head overlaps the card's lower part by placement only: NEVER shift or move the footage under a card.
- Screenshots and screen recordings go behind the speaker as floating cards at the crop's own proportions with a drop shadow, cropped
  to the claim (no page chrome, no ad strip, no letterbox grey). Annotate what the speaker says (highlight the phrase, circle, callouts,
  a counting badge) on the words; zoom into the detail the speaker names.
- Captions follow the chosen style (style 01: the 104 px preset). Captions are never hidden by a card; front cards
  sit above the speaker's head (the top zone above the safe line is allowed for graphics only, logged `zone: top-edge`).
- A card starts on its words and ends no later than the cut that ends its sentence. First footage-replacing graphic ≥ 2.2 s; a
  key card may open at frame 0. Density: on average one event per 2.5 s at most, never two within 1.5 s.
- B-roll must match the direction of the words (towards the desk, already working), read from consecutive frames, not one.
- A retake with no silence between takes is still cut (the cutter does it now; listen at the flagged time). A sentence the speaker
  restarts that the transcript missed: put the repeat into the run text, re-align, cut by text.
- Caption hygiene is a rule: no doubled punctuation, no sentence-case capital after a cut join, the key card is exactly the
  phrase and never drops a word (the font shrinks instead).
- Every graphic change is approved on a storyboard of REAL composited frames at full resolution, including the first and
  last three frames of every window — transitions are where the defects hide. Then one final render.

## Things that went wrong before (so you check them, not assume them)

The font silently fell back to Helvetica (fontcheck gate). Whisper skipped words on tight cuts (per-run re-transcription
in G2). A still left one frame of footage at its end (frame-number windows, 0.2 s overrun, edge_check). Captions
overlapped (G7), ran past the asymmetric safe zone (680 px limit, G3), wrapped to two lines or flashed for 0.13 s (one
line, merge rules, G8), split a sentence mid-card ("me. And I" — G8). A title was clipped at both frame edges (measured
wrap). The video stream ended two frames before the audio (tpad). A B-roll window ended one frame late (rounding; frame
numbers now). Every one of these is now a gate or a rule; keep it that way when you add something new.

## Files in this skill

- `scripts/` — the pipeline (`references/workflow.md` lists each with its arguments). `v2/` — graphics: scripts, HTML
  components, `presets/layout.json`, its own README.
- `assets/fonts/` Montserrat Medium and Montserrat Bold Italic with their licence, plus how to add your own display
  font for titles (`assets/fonts/README.md`); `assets/models/` face cascade.
- `styles/` — one folder per look (`style.json`, `description.md`, `preview.png`); `styles/README.md` explains the
  fields, `styles/_template/` is the starting point for a new one. `scripts/style_sample.py` renders a sample frame.
- `references/RULES.md` — the living rulebook. `references/workflow.md` — commands. `references/broll-sourcing.md` —
  how to source B-roll from your own footage, people, products, interviews.
  `references/research/` — why the numbers are what they are. `references/examples/` — a worked sample edit:
  decisions, style, fixes, highlights, broll, titles, storyboard, cut table, report (`references/examples/v2/` — a
  timeline for the graphics layer).
