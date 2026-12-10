# Fonts in this skill

- `Montserrat-Medium.ttf` — captions.
- `Montserrat-BoldItalic.ttf` — key cards and, by default, titles.
- `LICENSE-Montserrat.txt` — the SIL Open Font License 1.1, which both files are under. It allows you to use,
  change and pass them on, including inside this skill. Keep this file with them if you share the skill.

**Alphabets.** Both files cover Latin, Cyrillic (with ё), Polish, Turkish and Vietnamese — so English, Russian,
German, Spanish, French, Polish, Ukrainian and the like work out of the box. They do NOT cover Greek, Hebrew,
Arabic, Chinese, Japanese, Korean or Thai: for those, add a font that does (as `display.otf` for titles, and for
captions set `caption_font` in preferences and drop the file here). `scripts/fontcheck.py` checks every character
of every caption against the font and refuses the render if a glyph is missing, so this fails before the file is
built, not after.

Both files are bundled so a render never depends on what is installed on the machine. The pre-render font gate
(`scripts/fontcheck.py`) fails the build if a style falls back to a system font.

## Using a different font for titles

1. Put the file in this folder as `display.otf` (or `display.ttf`).
2. In `style.json` set `"title_font"` to the font's real family name and `"title_font_file": "display"`.
3. For key cards, pass `"font": "display"` in the event props.

Check the licence of any font you add here. Many free display fonts are free for personal use only: you may use
them in your own videos but you may not pass the file on, so do not add one to a copy of this skill that you share.
