#!/usr/bin/env python3
"""Find words the transcript probably got wrong, before they end up in a caption.

A transcriber turns a long sound into a real word: "aaaa" becomes "I'm Ann", "mmm" becomes "him".
The result reads fine in the transcript and only looks wrong on screen. These are mechanical
giveaways, so a script can list them and the owner can confirm or kill each one.

Usage: suspect_words.py words.json [style.json] [--json out.json]

Flags a word when:
  slow      its duration per character is far above the speaking rate of the clip (a 1.5 s "Ann")
  letters   it is a repeated-letter or vowel-only sound ("aaah", "mmm", "ээ")
  alone     it sits between two pauses of 0.35 s or more and is four characters or shorter
  name      it is capitalised mid-sentence and is not in style.json "must_names"
"""
import sys, json, re, statistics, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui

VOWELS = re.compile(r"^[aeiouyаеёиоуыэюя]+$", re.I)
RUN = re.compile(r"(.)\1{2,}", re.I)
WORD = re.compile(r"[^\W\d_]+", re.U)

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_p = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    words = json.load(open(args[0]))["words"]
    must = set()
    if len(args) > 1:
        try: must = {m.lower() for m in json.load(open(args[1])).get("must_names", [])}
        except Exception: pass

    def core(t): 
        m = WORD.search(t or ""); return m.group(0) if m else ""
    rates = []
    for w in words:
        c = core(w["text"])
        if len(c) >= 3:
            rates.append((w["end"] - w["start"]) / len(c))
    med = statistics.median(rates) if rates else 0.07

    rows = []
    for i, w in enumerate(words):
        c = core(w["text"]); dur = round(w["end"] - w["start"], 2)
        if not c: continue
        why = []
        rate = dur / max(1, len(c))
        if rate > max(0.22, med * 2.6) and dur >= 0.35:
            why.append(ui.t("sw_slow", dur=dur, k=len(c), kw=ui.letters(len(c)), rate=rate, med=med))
        if RUN.search(c) or (VOWELS.match(c) and len(c) >= 2):
            why.append(ui.t("sw_letters"))
        gap_before = w["start"] - words[i-1]["end"] if i else 9
        gap_after = words[i+1]["start"] - w["end"] if i + 1 < len(words) else 9
        if len(c) <= 4 and gap_before >= 0.35 and gap_after >= 0.35:
            why.append(ui.t("sw_alone", b=gap_before, a=gap_after))
        if (c[:1].isupper() and len(c) > 1 and c.lower() != "i" and i > 0
                and not re.search(r"[.?!]$", words[i-1]["text"].strip()) and c.lower() not in must):
            why.append(ui.t("sw_name"))
        if why:
            rows.append({"i": w.get("i", i), "text": w["text"], "start": w["start"], "end": w["end"],
                         "dur": dur, "why": why})

    print(ui.t("sw_summary", n=len(rows), m=len(words), med=med) + "\n")
    if rows:
        print(ui.t("sw_head"))
        print("|---|---|---|")
        for r in rows:
            print(f"| {r['start']:.2f} | {r['text']} | {'; '.join(r['why'])} |")
        print("\n" + ui.t("sw_ask"))
    if out_p:
        json.dump(rows, open(out_p, "w"), indent=1)
        print(f"\nwritten: {out_p}")

if __name__ == "__main__":
    main()
