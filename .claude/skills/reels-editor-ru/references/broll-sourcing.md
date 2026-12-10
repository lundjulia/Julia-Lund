# B-roll sourcing — your own footage first, then what is named

Order of preference, always: (1) the speaker's own archive, (2) their own channel for a past guest, (3) a real
picture of the person or product with a licence, (4) nothing. Stock footage never. Every clip or image in
`broll.json` carries a `source_url` so the storyboard shows where it came from.

## 1. Your own library

Keep the clips in one place: a folder on the machine, or cloud storage you can list and download from. Point Claude
at it and keep an index of what each folder holds, so a search is by subject and not by file name.

- With a cloud connector (Google Drive, Dropbox, …), list a folder with the connector's own search and copy the
  candidates down. With Drive: `search_files(query="parentId = '<folder id>'")` — the `in ancestors` form returns
  nothing. `scripts/drive_dl.sh name<TAB>id` lines downloads a shortlist from Drive.
- Without a connector, point Claude at the local folder and let it list the files.
- Shortlist by subject, not by file name: file names lie. A clip named "…_Kids_0094" turned out to be the speaker
  alone in a robe.
- Look before choosing: `broll_strips.py broll_dl check/broll` → look at every strip; `probe.tsv` says which clips
  are VERTICAL. Horizontal clips are excluded unless nothing vertical shows the thing and it must be shown **[tested]**.
- Pick the in-point on a 1 fps strip: `broll_strips.py --inpoints clip.mov check/in_clip.png --from 13`.
- 1–3 s per cutaway, hard cuts, the first one no earlier than 2.2 s.

**Before you use a clip, check who is in it.** Family, children, other people's homes, anything filmed in private:
use it only if the person whose video this is has decided it goes out. The skill cannot know; ask.

## 2. People they name **[tested]**

A named person gets their picture on screen while the name is said.
1. `channel_lookup.py "First Last"` — if your own show interviewed them, use the interview: pick 1–3 s where the guest
   is clearly on camera, `channel_lookup.py --clip <url> START END broll_dl/guest.mp4`, `"fit": "blur"` (a podcast is
   horizontal: this is the allowed exception), `source_url` = the video link. A name card (title font for the name,
   Montserrat for the role) can go with it when the role matters. Set the channel in the script to your own.
2. Otherwise your own archive: behind-the-scenes footage from your own shoots.
3. Otherwise Wikimedia Commons: search the name, take a CC-licensed portrait, record title/author/licence/URL in
   `web_assets/ATTRIBUTION.txt`, show it as a still at native ratio. If only a first name is spoken, say in the
   storyboard who you think it is and that it is unconfirmed.

## 3. Products they mention **[tested]**

A named product or company is shown while it is named: your own demo footage first, then a screen recording you
provide, then an official product image or a Commons photo with attribution. Your own podcast → a channel card
(`channel_card.py`, built from live channel data; set the channel to yours).

## 4. What goes in `broll.json` and the storyboard

```json
{"file": "broll_dl/guest_interview.mp4", "in": 0.0, "start": 41.2, "end": 43.6, "fit": "blur",
 "source_url": "https://www.youtube.com/watch?v=...", "why": "'[guest name]' — their interview on my channel (Jul 2026)"}
```
The storyboard table has a column "on screen" with the source; the owner ticks or swaps from there. Mood matches are
marked OPTIONAL and default off.
