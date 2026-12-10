#!/usr/bin/env python3
"""Which language the clip is in — one place, so nothing else hardcodes it.

Resolution order: --lang on the command line, REELS_LANG in the environment, "language" in runs.json
(what the transcriber detected), "caption_language" in preferences.json, then "auto".

Usage: lang.py            -> prints the resolved code ("auto" if nothing is set)
       lang.py --name     -> prints the name the forced aligner expects (fails on "auto")
       lang.py --fillers  -> prints the filler words of that language, one per line
"""
import sys, os, json, re

NAMES = {"en": "English", "ru": "Russian", "de": "German", "es": "Spanish", "fr": "French",
         "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "pl": "Polish", "uk": "Ukrainian",
         "tr": "Turkish", "cs": "Czech", "sv": "Swedish", "da": "Danish", "no": "Norwegian",
         "fi": "Finnish", "ro": "Romanian", "hu": "Hungarian", "el": "Greek", "he": "Hebrew",
         "ar": "Arabic", "hi": "Hindi", "id": "Indonesian", "vi": "Vietnamese", "ja": "Japanese",
         "ko": "Korean", "zh": "Chinese"}

# Sounds that are words in a transcript but noise in the edit. Normalised: lowercase, no punctuation.
FILLERS = {
 "en": "uh um umm uhm erm hmm mm mmm ah ahh er like so okay right yeah",
 "ru": "э ээ эээ эм ммм мм ну вот типа значит такое какбы ага аа",
 "de": "äh ähm ähh hm hmm also ja halt eben quasi sozusagen",
 "es": "eh ehh em este pues osea bueno vale mmm",
 "fr": "euh euhh ben bah alors donc quoi ducoup hein",
 "it": "eh ehm mmm cioè allora tipo insomma niente",
 "pt": "eh ehh né então tipo assim pois",
 "nl": "eh ehm uhm nou dus gewoon",
 "pl": "eee yyy no znaczy wiesz",
 "uk": "е ее ну от тобто типу ага",
 "tr": "ee eee ııı yani işte şey",
}
# Any language: a run of the same letter, or a short vowel-only token, is a sound and not a word.
SOUND = re.compile(r"^(?:(.)\1{1,}|[aeiouyäöüаеёиоуыэюяıœ]{1,4})$", re.I)

def _pref(path="preferences.json"):
    for p in (path, os.path.join("..", path), os.path.join("..", "..", path)):
        try:
            return (json.load(open(p)).get("caption_language") or "").strip().lower()
        except Exception:
            pass
    return ""

def _runs(path="runs.json"):
    cands = [path, "runs_pieces.json", os.path.join("..", path), os.path.join("..", "runs_pieces.json")]
    for p in cands:
        try:
            return (json.load(open(p)).get("language") or "").strip().lower()
        except Exception:
            pass
    return ""

def resolve(argv=None, runs_json=True):
    argv = sys.argv if argv is None else argv
    if "--lang" in argv:
        c = argv[argv.index("--lang") + 1].strip().lower()
        if c: return c
    for c in (os.environ.get("REELS_LANG", "").strip().lower(), _runs() if runs_json else "", _pref()):
        if c: return c
    return "auto"

def aligner_name(code=None, strict=True):
    code = (code or resolve()).lower()
    if code in NAMES: return NAMES[code]
    if strict:
        raise SystemExit(
            f"language is '{code}': the forced aligner needs a known language.\n"
            "Transcribe first (that detects it and writes it into runs.json), or pass --lang <code>,\n"
            f"or set caption_language in preferences.json. Known: {', '.join(sorted(NAMES))}")
    return None

def fillers(code=None):
    code = (code or resolve()).lower()
    return set(FILLERS.get(code, FILLERS["en"] if code == "auto" else "").split())

def is_sound(token):
    """True when a token looks like a sound in any language (aaa, mmm, ээ, äh)."""
    t = re.sub(r"[\W_]+", "", (token or "").lower())
    return bool(t) and bool(SOUND.match(t))

def whisper_prompt(code=None):
    """A prompt made of that language's fillers keeps the transcriber from tidying them away."""
    f = sorted(fillers(code))
    return ", ".join(f[:8]) + "..." if f else ""

if __name__ == "__main__":
    code = resolve()
    if "--name" in sys.argv: print(aligner_name(code))
    elif "--fillers" in sys.argv: print("\n".join(sorted(fillers(code))))
    else: print(code)
