# Editing rules for vertical talking-head Reels (living document)

These are the settings this skill was tested with. Rulings that came from the owner of the footage during the test edits are marked **[tested]** with their date. Everything here can be overruled: when the owner of a video rules otherwise, write their ruling in its place and keep the date.

**Look versus quality (2026-12-10).** The values for the look and the length (caption font, size, height, words per card,
highlight colour, title and key-card look, text behind the speaker, B-roll share, 90 s, no music) are the defaults of
style 01 (`styles/01-krupnye-subtitry/`). The style the owner picks in `styles/` overrides them, and **[tested]** next to
them means "tested", not "mandatory". The quality rules hold for every style: text never on the face, text inside the
safe zone, graphics never outlast their phrase, captions spell-checked and one line where the style says one, the
storyboard gate, originals never touched, the QC gates.

## 1. What to cut
- **Retakes [tested]:** when the speaker restates the same thing in different words, keep the LAST version. When the speaker repeats the same idea verbatim, keep one.
- **False starts, abandoned sentences, hallucinated words** (text Whisper invents inside silence): cut.
- **Fillers:** cut "um / uh / like / I don't know" when isolated. A voiced sound that no word covers (the "ah", "mm") is cut only when it is at least a syllable long (≥ 0.2 s) after keeping 0.12 s of the previous word's tail. Shorter sounds are breaths and stay.
- **Length [tested]:** 90 s is the maximum target, but never cut meaning to reach it without approval. Report the duration and a ranked list of optional cuts and let the owner choose.
- **The 90 s order [tested, adopted 2026-11-20]:** after retakes, fillers and pauses, cut in this order until ≤ 90 s: (1) asides that interrupt the argument ("They are different"), (2) the second CTA, audience questions and personal hedging at the end (keep exactly one CTA line), (3) duplicate framings of the same point, (4) connective words at sentence starts ("So", "Anyways", "But"). Never the payoff line or the homework steps. The cut table must show what this removed.
- **Possible fillers:** short voiced sounds between words (0.10–0.40 s) that no transcript can classify are listed in the cut table with timestamps; the owner ticks the ones to remove ("cut 0:36"). Whisper and the aligner both fail on sounds under ~0.2 s.
- **Spoken but not captioned:** a filler marked for cutting that sits inside continuous voice (no silence around it) stays in the audio but is dropped from the captions ("like,", "I just,", a phantom word the aligner gives zero length). The plan marks these `hide`; the cut table lists them.
- **Never cut** a word's tail or onset: the cut keeps ≥ 0.12 s after the last kept word and ≥ 0.10 s before the next one. Word boundaries come from a forced aligner snapped to the audio envelope, never from Whisper's timestamps.

## 1b. Landing under 90 s
- After the 90 s order is applied, a residual overshoot of up to 8% may be closed with a uniform speed-up (pitch preserved, `speed.py`); 1.05× is imperceptible on talking-head speech. Above 8%, cut more instead.

## 2. Pauses and where a cut may land
- Pauses ≤ 0.45 s stay as they are.
- Longer pauses are trimmed, not removed: 0.32 s of air at a sentence end, 0.22 s mid-sentence.
- **A cut may only land in measured silence:** at least 100 ms below the recording floor + 12 dB, on the quietest frame beside the voice, snapped to the grid frame with the lower energy. Word timestamps are hints only: when voiced sound continues straight out of a word (a stretched "-ous", "So-oo"), the word is extended over it before any cut is placed. If no real silence exists in a pause, the pause is left alone.
- A short filler (< 0.8 s) inside continuous voice is kept. A long told-twice span with no silence is cut on the word boundary with a 40 ms fade and listed for a listen.
- Sentence restarts ("But they… but when you're building… when you're building a pizza shop"): the clip is split at pauses ≥ 0.22 s relative to its own floor so restarts become visible, and the last complete start is kept.
- Breath-only pieces (peak < floor + 18 dB) are never transcribed: Whisper invents words on them ("Okay.", "Thank you.").
- Every cut that removes ≥ 0.4 s changes the framing (punch-in cycle 1.0 / 1.10 / 1.0 / 1.16 / 1.0 / 1.08, face kept high). Hard cuts get a 30 ms audio fade-in; all joins get 12 ms fades.

## 3. Captions (measured from the references)
- Montserrat Medium **104 px [tested 2026-11-20]** (was 52), white with a subtle dark edge, centred at 70% of frame height **[tested]**, sentence case with punctuation, no orphan one-word cards. At this size cards are 1–2 words so they stay on one line; a card whose widest line still does not fit 680 px (a single long word) is shrunk only as far as needed, measured with the real font. Key cards are set at the same 104 px (bold italic white caps) because 1.45× wrapped to three lines over the face.
- **[tested 2026-11-20] One line, always.** A regular card is never wrapped: a wide card shrinks to fit (never below 85 % of the size, so neighbours look alike); if it would have to shrink further it is split into one-word cards. Key cards may wrap (up to three lines).
- **[tested 2026-11-20] A sentence end is only ever the last word of a card** — never "me. And I": a short card that ends a sentence folds backward ("is just me."), never forward. Gate G8 fails the render otherwise.
- **No flash cards:** a card that would be SHOWN for under 0.3 s (the next card's start decides, since aligner word times overlap) merges with a neighbour — forward unless it ends a sentence, else backward — as long as the result still fits one line. Key cards are at most 680 px wide: the safe zone is not centred on the frame.
- **Cards never overlap in time:** a card ends one frame before the next starts at the latest (word timings from the aligner can overlap; a minimum card length may not push a card into the next). The QC gate G7 fails the render otherwise.
- Caption text follows the intended meaning, not the literal slip: "it can be otherwise" (the speaker says "can't") **[tested]**; phrase-level corrections live in `fixes.json`.
- **[tested, adopted 2026-11-20]** Cards are one line of 1–3 words (faster rhythm). One or two key sentences per video (the question, the punchline) are set in Montserrat Bold Italic, white ALL CAPS, 1.6× size, on one card ("ARE WE AMBITIOUS ENOUGH?"). Yellow single-word highlights stay for the rest.
- Highlights: yellow ALL CAPS, at most one word per card, only words that carry the point **[tested]**. CTA keywords ("SUBSCRIBE", "COMMENT …") white caps, 1.5× size, as in the references.
- Caption text is corrected English (because, not 'cause), names and numbers verified.

## 4. Titles and cards (the title font)
- The title font (by default the bundled Montserrat Bold Italic; `assets/fonts/README.md` for your own), yellow, for titles, guest names and quote cards; a Montserrat sub-line underneath for the role ("co-founder of Waymo"). A title is measured with the real font file: wider than the safe zone (768 px) it wraps into two balanced lines (and only then shrinks); a two-line title in the top band moves down to stay inside the safe zone. A sub-line is dropped when a key caption right under it says the same thing.
- **Never on the face [tested].** Before placing any title or step list over footage, the face box is detected on the frames it covers; the block goes in the top band or the band above the captions, whichever is free of the face (with margin for hair and chin).
- The font must resolve to the bundled file: the pre-render font gate fails the build on any system fallback.

## 5. Stills and B-roll **[tested]**
- No B-roll is better than the wrong B-roll. No stock footage.
- **[tested 2026-11-20] Vertical B-roll only.** A horizontal clip is used only when it is absolutely necessary — nothing vertical shows the thing and it must be shown. Mark orientation per clip in your own library index (ffprobe rotation) and filter candidates to vertical first.
- Stills keep their own proportion: shown over a blurred, darkened copy of themselves, sliding in from alternating sides, then holding still. No slow drift: ffmpeg's overlay moves in whole pixels, so a slow drift steps and reads as a glitch **[tested]**. Never crop a photo to fill 9:16.
- **[tested 2026-11-20] When the speaker names a person, their picture goes on screen.** First check whether your own show interviewed them (`channel_lookup.py`): if so, show the interview itself (1–3 s of the guest on camera, over a blurred copy since the podcast is horizontal — the allowed exception). Otherwise your own archive, otherwise Wikimedia Commons with licence and attribution; flag identity when only a first name is spoken.
- **[tested 2026-11-20] When the speaker mentions a product or company, show it**: your own demo footage first, then a screen recording the speaker provides, then an official image with attribution.
- **[tested 2026-11-20] Every B-roll item carries its source** (`source_url`: the file it came from, a YouTube video, a Commons page) and the storyboard shows it next to the beat, so the owner can check or swap it.
- When the speaker talks about their own show, show its YouTube channel (channel card built from the live channel: banner, avatar, subscriber count, latest episodes; set the channel in the project's preferences).
- Target shape: about 30 % B-roll, all of it your own footage, 1–2 s straight cuts matched to the words (an event clip for "ambitious", the studio for "the business", you at a desk for the homework), a guest shown on stage with a title over it. **[tested, adopted 2026-11-20]** Prefer your own archive over any outside image. **[tested] The video always starts on the speaker: at least ~2 s of the speaker before the first still.**
- Stills and B-roll windows are switched by frame number (a window end rounded to 4 decimals kept the B-roll one frame too long), and their frames run 0.2 s past the window, so a still never leaves a one-frame flash of footage at its end (seen in v7). Every render is checked with a frame strip at each window edge plus a frame-difference test that the one big change sits exactly on the edge frame.
- The concatenated video ends up to two frames before the audio (the plan length is not a multiple of 1/30 s); the renderer clones the last frame past the end so video and audio cut at the same point (G1).
- **Video B-roll from your own archive (adopted 2026-11-20):** list your library folder by folder, download or copy only the candidates, and look at a 5-frame strip of each before choosing — file names lie. A clip is used only where it shows what the speaker names; mood matches are listed as optional and default off. 1–3 s per cut, in-point chosen on a 1 fps strip. Portrait clips full frame; a landscape clip goes over a blurred copy of itself like a still. The storyboard (`storyboard.md` + `storyboard.png`: source frame · B-roll frame · title · captions per beat) is approved before any render.
- Screen recordings the speaker provides go exactly where the feature is mentioned.
- **[tested 2026-11-21] A graphic may appear from frame 0** (split screen, card, title) as long as the speaker is in the frame; the "≥ 2 s of the speaker before the first still" rule now applies only to full-screen cutaways that remove them.
- **[tested 2026-11-21] Captions are always visible.** A card never covers or replaces the caption band; a big card never hides the caption band.
- **[tested 2026-11-21] Shoot and ingest in 4K.** Ingest keeps the 4K source (no 1080p transcode); punch-ins and close crops are cut from 4K and may go to 1.5×. 1080p sources stay capped at 1.16×.
- **[tested 2026-11-21] Caption style stays as built on 2026-11-20** (preset `tested-104`: 104 px Montserrat Medium at 70 %, one line, yellow single-word highlights, white bold-italic key cards). Reveal animations are used on key cards only, never on the captions.
- **[tested 2026-11-21] Outside sources are allowed:** when the speaker quotes a person or product, a clip supplied with the footage comes first; if none is supplied, go online (article screenshots with the quoted phrase highlighted, official product material, other people's reels in a phone frame), always with `source_url` and licence recorded and the link shown in the storyboard; third-party YouTube video is not downloaded.
- **[tested 2026-11-21] Sound effects are wanted** (no music still stands). Each graphic component declares its cue (whoosh on a card slide, tick on a checklist line, pop on a counter stop); cues come from one pack downloaded once by hand from Epidemic Sound (no API there) into `assets/sfx/` with a fixed name-to-cue mapping, are placed at the event's start frame, ducked under the voice, and a gate checks that every cued event has its sound at the right frame and level.

## 6. Homework **[tested]**
- "Weekend homework" is a recurring segment. When the speaker gives homework, a title card "Weekend homework" appears and each step is written on screen as the speaker says it, numbered, and all steps stay until the segment ends. Step text is a short paraphrase of the spoken words (not the caption text).
- This rule is inferred from a previous homework reel and from the phrasing; replace it with your own format if you have one.

## 7. Audio
- Transcribe from the raw track; then declip, highpass 80 Hz, light denoise, gentle compression, static gain to −14 LUFS, true-peak limiter at −1.5 dBTP. No music for now **[tested]**; Epidemic Sound library later.

## 8. Verification before anyone watches
Scripts compute: duration; A/V length match; per-run re-transcription vs captions (WER ≤ 8%); every boundary word re-aligned on the render and compared with its source duration (no word shortened > 30%); caption boxes inside the safe zone; no black/frozen frames outside still windows; loudness. Every report ends with what was NOT verified (audio by ear).

## 9. Deliverables and versioning
- Deliverables: the MP4 only. **[tested 2026-11-20] No cover image** — cover.py is not run any more.
Every render is numbered (final_v1, v2, v3 …) and the report says which version each note refers to. **[tested 2026-11-20] Only the final file stays on disk:** when a new version replaces an older one, the older render (and any pre-speed raw) is deleted; the version history lives in the report, not in files.

- In band layouts (screenshot in the top third) captions must never sit on the speaker's face: the band height and the
  footage offset are planned from the speaker's face per window (`plan_bands.py`), band shots use the un-punched footage, and gate L2c checks the
  output. A card may never reveal the un-pushed footage while animating: the band is filled for the whole window and band cards fade.
- Caption text hygiene is a rule, not a hand fix: no doubled punctuation; a whisper sentence-start capital that
  follows a cut join is lower-cased unless it is a name or "I".
- "Behind the speaker" is in: key cards at the open/close and headline screenshots go BEHIND the speaker (Apple Vision matte on macOS); chart/slide cards with things to read stay in a pushed-down top band. A graphic may sit in the top zone
  above the safe line (y ≥ 100, flagged `zone: top-edge`) when there is no room between the safe line and the speaker's hairline; captions and titles keep the safe zone.
- Screenshots go BEHIND the speaker as floating cards at the crop's own proportions with a drop shadow,
  never letterboxed in a band; the speaker's head overlaps the card's lower part (footage shifted per window). Only a few huge words may go
  behind the speaker; a sub-line of normal text behind the speaker is unreadable and is dropped. The opener uses the title font.
  Every graphic change is approved on a storyboard of real composited frames before the final render.
- Never shift the footage under a card; cards sit over the un-moved frame and the speaker's head simply overlaps
  their lower part. B-roll picks must match the direction of the words (towards the desk, already working): check the B-roll sheet
  for motion direction, not only content. When the speaker restarts a sentence and the transcript missed it, put the repeat into the run
  text and re-align, then cut it by text.
- Text is never on the speaker's face, including while they move: a key card over a moving shot goes BEHIND them
  (the matte occludes it) rather than in front. A card ends at the latest on the cut that ends its sentence. In a close-up where no
  card fits off the speaker's face, no card at all: the normal captions carry the words.
- When the speaker reads a prompt aloud, show it typed into an Apple Notes card in sync with the reading (condensed to what
  the speaker says, the key phrase highlighted in yellow once typed), below the chin inside the safe zone. The card REPLACES the captions
  inside its window because it is the spoken words verbatim; captions return on the first word of the next sentence. This is the only
  exception to "captions always visible" (word-for-word notes.card only; validator-enforced).
- A key card that carries the exact spoken words (the hook) replaces the captions for its window too, like the
  Notes card; captions return on the first word after it.

## 9. Rulings from the first installs (2026-11-30)

- **A sound is not a word.** A transcriber will turn a long "aaaa" into a real word or a name, and it reads fine
  in the transcript. `suspect_words.py` flags them by duration per letter, repeated letters, isolation between
  pauses, and names that appear once. Every flagged word goes in the cut table under "confirm these" with its
  time, and none of them becomes a caption until the owner has confirmed it. Seen in the wild: a filler "aaaa"
  transcribed as a second speaker introducing herself, kept in the cut and captioned.
- **The storyboard is a hard gate, not a courtesy.** `render.py` and `qc.py` refuse to run without
  `approved.json` from `approve.py`, and the approval expires if the storyboard file changes. The owner's own
  wording is stored with it. Short clips are not an exception: the storyboard is where wrong captions and wrong
  cuts get caught, which is the whole reason it exists.
- **No silent workarounds.** When a dependency is missing, say what it is, what it costs, and offer to install
  it. Never substitute another transcriber, never skip the forced aligner, never estimate word timings. If the
  owner chooses to go ahead anyway, the first line of `report.md` names every check that could not run.
- **Source resolution is said out loud.** The render is 1080x1920. A smaller source is upscaled and looks soft,
  so the owner hears about it before the edit starts, not in the report afterwards.
- **G1, G4 and G6 block delivery.** Duration parity, cut boundaries and loudness are mechanical: a fail means
  the next version, or an explicit handover of the problem to the owner. The other gates are warnings.
- **Any language, never assumed.** The language comes from `scripts/lang.py` (flag, environment, preferences, or
  what the transcriber detected) and is passed to every step that needs it. Word matching is Unicode, so accents
  and non-Latin scripts survive normalisation. Fillers are per language. The bundled Montserrat covers Latin,
  Cyrillic, Polish, Turkish and Vietnamese; for any other script a font has to be added, and `fontcheck.py`
  blocks the render until it is. Longer words (Russian, German) hit the safe zone sooner: keep one line and
  expect fewer words per card, which the geometry gate (G3) measures rather than guesses.
