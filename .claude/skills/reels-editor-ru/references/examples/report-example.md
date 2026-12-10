# Report — "I gave an AI my calendar", 90 s variant — final_v3 (sample)

Sample, from the worked example in this folder. One file: `final_v3.mp4`, 89.6 s, 1080×1920, 30 fps.
Older renders and raws deleted.

## Rulings applied in this file

- Retakes: last complete take kept (opening line, the cancelled-meetings line).
- Captions 104 px Montserrat Medium at 70 % height, one line, 1–2 words; a sentence end is always the last word of a card.
- Titles in the title font, never on the face: both titles placed in the band the face detector left free.
- The video opens on the speaker for 2.5 s before the first cutaway; every cutaway is vertical.
- One key card at the close, white bold italic caps, measured to stay inside 680 px.

## v2 → v3: the two caption notes, as rules

- "Never split a sentence across cards" → card merge rule, now gate G8.
- "The highlight should be on the word that carries the point, not the loudest word" → `highlights.json` is written
  from the meaning, one word per card maximum.

Both are in `references/RULES.md` with today's date, so the next edit starts from them.

## What was cut to reach 90 s (on top of the 92.4 s cut)

The framing line "And there are three things that genuinely surprised me" (3.2 s) and a 1.01× speed-up to close
the rest. Nothing else was removed; say the word and the line comes back.

## Verification (scripts)

| Gate | Result |
|---|---|
| G1 duration / frame parity | 89.6 s, video and audio end on the same frame |
| G2 re-transcription vs captions | WER 3.1 % (limit 8 %) |
| G2b must_names | "AI", "8 a.m.", "five days" all present |
| G3 safe zone | every caption and title box inside the organic safe zone |
| G3b ad-safe | FAIL, expected: captions sit at 70 % height, below the ad-safe line |
| G4 cut boundaries | all 11 cuts land in measured silence |
| G5 black / frozen frames | none outside the still windows |
| G6 loudness | −14.1 LUFS, true peak −1.5 dBTP |
| G7 caption overlaps | none |
| G8 punctuation / two-line cards | none |
| B-roll edges | all 8 window edges exact, checked on frame strips |

## Please listen to

- 0:19 — the join after the cancelled-meetings retake: the breath before "Two of them" is short.
- 0:46 — the possible filler at "mornings"; say "cut 0:46" to remove it.

## Not verified

Audio by ear end to end, and whether the optional walk cutaway reads as a mood match or as a non sequitur. Watch
those two and tell me.
