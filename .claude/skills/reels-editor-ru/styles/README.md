# Styles

One folder per look. The editing logic (what to cut, retakes, the storyboard gate, QC) is shared by every style;
a style changes only how the video looks and how long it is.

```
styles/
  01-krupnye-subtitry/     the skill author's tested style
    style.json             settings (copied into the work folder as style.json)
    description.md         one paragraph for the owner, in their language, + what it is good for
    preview.png            a sample frame made with scripts/style_sample.py
  _template/               copy this for a new style
```

At the start of every new video the skill lists the styles and asks which one, or offers to make a new one from
references (SKILL.md, "Before every new video: choose the style"). A new style is saved here as `NN-<slug>/`.

## Fields a style may set (style.json)

| Field | What it changes |
|---|---|
| `caption_font`, `caption_font_file`, `font_size`, `caption_center_y`, `card_max_words`, `caption_case` | captions |
| `highlight_color_hex` (or `highlight_color_ass`), `highlight_caps`, `highlight_rule` | the highlighted word |
| `edge_*`, `shadow*` | caption outline and shadow |
| `title_font`, `title_font_file`, `title_size`, `title_center_y` | plain titles |
| `key_font`, `key_font_file`, `key_colors`, `key_scale`, `key_card_rule` | key cards (the hook in huge words) |
| `behind_speaker` | text behind the person: on/off, for which moments, size, how many words (below) |
| `punch_cycle`, `punch_top_share` | punch-ins between cuts |
| `target_length_s`, `hard_max_length_s`, `open_on_speaker_s`, `broll_share_pct`, `tone` | length and pace |
| `music`, `sound_effects` | sound |
| `safe_zone` | platform safe zone (change only for another platform, never to fit a bigger font) |

Per video, the work-folder copy also gets `key_phrases` and `must_names`.

## Text behind the speaker (`behind_speaker`)

The letters sit between the background and the person: the head and shoulders cover part of the words. It is made
with a person matte: Apple Vision segments the speaker on every frame of the window (`v2/scripts/matte.py`), and
`v2/scripts/compose.py --matte` stacks background → key card → the person cut out of the same frame → captions.

```json
"behind_speaker": {
  "enabled": true,
  "use_for": ["hook key card at the open", "closing key card", "headline screenshots"],
  "max_words": 3, "min_font_px": 170, "font_px": 300, "box_top_px": 120,
  "head_overlaps_lower_part": true
}
```

Rules that come with it (RULES.md): only 2–3 huge words or a picture go behind; a sub-line of normal text behind the
speaker is unreadable, so it is dropped; the top of the letters must stay visible above the head, so the word reads;
captions are never behind. macOS only: on another system the effect is not available and the skill says so before
the storyboard instead of quietly putting the text in front.

## What a style may not change

Text on the face, text outside the safe zone, graphics longer than their phrase, unchecked spelling, touching the
owner's originals, skipping the storyboard: these hold for every style (SKILL.md, "What a style may change").
