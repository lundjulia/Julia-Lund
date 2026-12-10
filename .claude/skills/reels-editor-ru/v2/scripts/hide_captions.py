#!/usr/bin/env python3
"""Hide caption cards inside the windows of events that replace them (notes.card with "replaces_captions": true).
Writes a new ASS with every Dialogue line clipped to outside those windows (removed if nothing remains) and marks the
cards in captions_cards.json with "hidden_by". Usage: hide_captions.py captions.ass timeline.json captions_cards.json out.ass
"""
import sys, re, json

def t2s(t): h, m, s = t.split(":"); return int(h) * 3600 + int(m) * 60 + float(s)
def s2t(s): h = int(s // 3600); m = int(s % 3600 // 60); return f"{h}:{m:02d}:{s % 60:05.2f}"

def main():
    ass_p, tl_p, cards_p, out = sys.argv[1:5]
    tl = json.load(open(tl_p)); fps = tl["fps"]
    wins = [(e["start_f"] / fps, e["end_f"] / fps, e["id"]) for e in tl["events"] if e.get("replaces_captions")]
    lines = open(ass_p).read().split("\n"); res = []; cut = 0
    for ln in lines:
        if not ln.startswith("Dialogue:"): res.append(ln); continue
        parts = ln.split(",", 9); s, e = t2s(parts[1]), t2s(parts[2]); keep = True
        for ws, we, _ in wins:
            if s < we and e > ws:
                if s >= ws - 0.001 and e <= we + 0.001: keep = False; break
                if s < ws: e = ws          # ends inside the window: clip its end
                else: s = we               # starts inside: clip its start
                if e - s < 0.08: keep = False; break
        if keep: parts[1], parts[2] = s2t(s), s2t(e); res.append(",".join(parts))
        else: cut += 1
    open(out, "w").write("\n".join(res))
    cards = json.load(open(cards_p)); n = 0
    for c in cards:
        for ws, we, i in wins:
            if c["start"] >= ws and c["start"] < we: c["hidden_by"] = i; n += 1
    json.dump(cards, open(cards_p, "w"), indent=1)
    print(f"{cut} caption lines removed/clipped inside {len(wins)} window(s); {n} cards marked hidden_by")

if __name__ == "__main__":
    main()
