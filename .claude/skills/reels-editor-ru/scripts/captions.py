#!/usr/bin/env python3
"""Build static caption cards (1–4 words, ≤2 lines) in the tested reference style and write an ASS file.

Usage: captions.py plan.json style.json captions.ass [--fix fixes.json] [--highlight highlights.json] [--titles titles.json]
  fixes.json       {"from text": "to text", ...}  word-level corrections applied to caption text only
  highlights.json  ["ambitious", "easier", ...]  words shown in yellow ALL CAPS (first match in each card)
  titles.json      [{"text":"...", "start":s, "end":e, "y":1180, "kind":"name"|"title"}]  title cards
Style numbers come from style.json (measured from the reference edits).
"""
import sys, json, re, os
from PIL import ImageFont

def ass_time(t):
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

_FONT = None; _KEYFONT = None
def key_width(txt):
    global _KEYFONT, _KEYFONT_SIZE
    try:
        size = int(int(os.environ.get("CAPTION_FONT_SIZE", "52")) * float(os.environ.get("KEY_SCALE", "1.45")))
        if _KEYFONT is None or globals().get("_KEYFONT_SIZE") != size:   # the key scale may shrink for a long phrase
            from PIL import ImageFont
            _KEYFONT = ImageFont.truetype(os.environ.get("KEY_FONT_FILE", "fonts/Montserrat-BoldItalic.ttf"), size); _KEYFONT_SIZE = size
        return _KEYFONT.getlength(txt)
    except Exception:
        return len(txt) * 48

def wrap_key(plain, maxw=660):   # 680 minus the rendered outline+shadow (G3 measured a 7 px overrun at 680)   # safe zone x 120..888 is not centred on 540: a centred block may be at most 2*(888-540)-8 px wide
    lines, cur = [], ""
    for w in plain.split():
        cand = (cur + " " + w).strip()
        if cur and key_width(cand) > maxw:
            lines.append(cur); cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines            # never truncate: the caller fits the font until it is <= 3 lines

def text_width(txt):
    """Rendered width in px of caption text (tags stripped) with the real font, or a char estimate."""
    global _FONT
    plain = re.sub(r"\{[^}]*\}", "", txt)
    try:
        if _FONT is None:
            from PIL import ImageFont
            _FONT = ImageFont.truetype(os.environ.get("CAPTION_FONT_FILE", "fonts/Montserrat-Medium.ttf"), int(os.environ.get("CAPTION_FONT_SIZE", "52")))
        return _FONT.getlength(plain)
    except Exception:
        return len(plain) * 30

def fit_fs(lines, width_fn, base, maxw=680):
    """Font size for a card: the base size, shrunk only as far as needed for its widest line to fit the safe zone
    (a single long word such as 'management' at 104 px is wider than the zone; measured with the real font)."""
    w = max(width_fn(l) for l in lines)
    return base if w <= maxw else int(base * maxw / w)

def split_lines(words):
    """One line, always [tested]: a wide card is shrunk (fit_fs) or split into one-word cards upstream."""
    return [" ".join(words)]
    txt = " ".join(words)
    if len(words) == 1 or text_width(txt) <= 680:   # safe zone x 120..888 is not centred on 540
        return [txt]
    best, bd = None, 1e9
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        d = abs(len(a) - len(b))
        if d < bd:
            best, bd = (a, b), d
    return list(best)

def main():
    plan_p, style_p, out = sys.argv[1:4]
    args = sys.argv[4:]
    def opt(flag, default):
        return json.load(open(args[args.index(flag) + 1])) if flag in args else default
    fixes = opt("--fix", {}); highlights = [h.lower() if isinstance(h, str) else h for h in opt("--highlight", [])]; titles = opt("--titles", [])
    plan = json.load(open(plan_p)); st = json.load(open(style_p))
    # the measuring fonts (text_width / key_width) take their size from style.json, not from a 52 px default
    os.environ["CAPTION_FONT_SIZE"] = str(st["font_size"]); os.environ["KEY_SCALE"] = str(st.get("key_scale", 1.45))
    W = {int(k): v for k, v in plan["word_out_times"].items()}
    order = sorted(W)
    for k, v in list(fixes.items()):
        if " " in k:
            kt, vt = k.split(), v.split()
            if len(kt) != len(vt):
                # unequal length: the whole replacement goes into the first token, the others are blanked
                vt = [v] + [""] * (len(kt) - 1)
            norm_t = [re.sub(r"[^\w']", "", W[i]["text"]).lower() for i in order]
            kn = [re.sub(r"[^\w']", "", x).lower() for x in kt]
            for a in range(len(order) - len(kt) + 1):
                if norm_t[a:a + len(kt)] == kn:
                    last = W[order[a + len(kt) - 1]]["text"]; last_trail = last[len(last.rstrip(".,?!\"")):]
                    for j, rep in enumerate(vt):
                        old = W[order[a + j]]["text"]; trail = old[len(old.rstrip(".,?!\"")):]
                        # a replacement token may carry its own punctuation ("video,"): keep ONE trail, the old one if present
                        core = rep.rstrip(".,?!\""); own = rep[len(core):]
                        use = (last_trail if j == 0 and len(k.split()) != len(v.split()) else trail) or own
                        W[order[a + j]]["text"] = (core + use) if rep else ""
            del fixes[k]
    # words that are spoken but not captioned: un-cuttable fillers (plan 'hide') and tokens blanked by a fix
    order = [i for i in order if not W[i].get("hide") and W[i]["text"].strip()]
    # text hygiene after cuts and fixes: no doubled punctuation ("video,,"); a run that whisper capitalised as a sentence start
    # but now follows a word without a sentence end ("work there, Meaning") is lower-cased unless it is a name/"I"
    proper = {t for m in st.get("must_names", []) for t in m.split()} | {"I", "I'm", "I've", "I'll", "I'd"}
    prev = None
    for i in order:
        t = re.sub(r"([.,?!])\1+", r"\1", W[i]["text"])
        if prev is not None and re.fullmatch(r"[A-Z][a-z']+[.,?!]*", t) and t.rstrip(".,?!") not in proper and prev.rstrip('"')[-1:] not in ".?!":
            t = t[0].lower() + t[1:]
        W[i]["text"] = t; prev = t
    # group into cards: break on punctuation end, on gaps > gap_break, or at max_words
    cards, cur = [], []
    for i in order:
        w = W[i]
        if cur:
            gap = w["start"] - W[cur[-1]]["end"]
            prev_txt = W[cur[-1]]["text"]
            if gap > st["card_gap_break"] or len(cur) >= st["card_max_words"] or prev_txt.rstrip()[-1:] in ".?!,":
                cards.append(cur); cur = []
        cur.append(i)
    if cur:
        cards.append(cur)
    # merge tiny trailing cards (1 word < min duration) into previous when no sentence end
    out_cards = []
    for c in cards:
        dur = W[c[-1]]["end"] - W[c[0]]["start"]
        if out_cards and len(c) == 1 and dur < st["card_min_s"] and W[out_cards[-1][-1]]["text"].rstrip()[-1:] not in ".?!" and len(out_cards[-1]) < st["card_max_words"]:
            out_cards[-1] += c
        else:
            out_cards.append(c)
    cards = out_cards
    # no orphan: a 1-word card that closes a sentence takes one word back from a ≥3-word previous card
    for k in range(1, len(cards)):
        prev, c = cards[k - 1], cards[k]
        # (but not when the shortened previous card would flash: aligner word times can overlap)
        if len(c) == 1 and len(prev) >= 3 and W[prev[-1]]["text"].rstrip()[-1:] not in ".?!" and W[prev[-2]]["end"] - W[prev[0]]["start"] >= 0.3:
            c.insert(0, prev.pop())

    # a card whose words span < 0.25 s flashes (aligner times overlap): fold it into the NEXT card, unless it ends a
    # sentence — a sentence end is only ever the last word of a card ("me. And I" is wrong); such a card folds
    # BACKWARD into the previous card ("is just me.") when that one does not end a sentence itself
    ends_sentence = lambda cd: W[cd[-1]]["text"].rstrip()[-1:] in ".?!,"   # a comma is a break too ("thought, the" is wrong)
    merged = []
    for cd in cards:
        if merged and W[merged[-1][-1]]["end"] - W[merged[-1][0]]["start"] < 0.25:
            if not ends_sentence(merged[-1]) and len(merged[-1]) + len(cd) <= st["card_max_words"] + 1:
                merged[-1] = merged[-1] + cd; continue
            if ends_sentence(merged[-1]) and len(merged) >= 2 and not ends_sentence(merged[-2]) and len(merged[-2]) + len(merged[-1]) <= st["card_max_words"] + 1:
                merged[-2] = merged[-2] + merged[-1]; merged[-1] = cd; continue
        merged.append(cd)
    cards = merged
    # safety net: a sentence end anywhere but the last word splits the card there
    split = []
    for cd in cards:
        cur = []
        for i in cd:
            cur.append(i)
            if W[i]["text"].rstrip()[-1:] in ".?!," and i != cd[-1]:
                split.append(cur); cur = []
        if cur:
            split.append(cur)
    cards = split
    # one line always: a card wider than the safe zone shrinks to fit; if it would have to shrink below 85 %
    # (visibly smaller than its neighbours) it is split into one-word cards instead
    def fits(cd, floor=0.85):
        return text_width(" ".join(fixes.get(W[i]["text"], W[i]["text"]) for i in cd)) * floor <= 680
    one_line = []
    for cd in cards:
        if len(cd) > 1 and not fits(cd):
            one_line += [[i] for i in cd]
        else:
            one_line.append(cd)
    cards = one_line
    def timing(cards):
        starts = [W[c[0]]["start"] for c in cards]
        ends = []
        for k, c in enumerate(cards):
            e = max(W[c[-1]]["end"], starts[k] + st["card_min_s"])
            if k + 1 < len(cards):
                e = min(e, starts[k + 1] - 1 / 30)
            floor = starts[k] + 0.1
            if k + 1 < len(cards):
                floor = min(floor, starts[k + 1] - 1 / 30)   # the floor may never push a card into the next one (G7)
            ends.append(max(e, floor))
        return starts, ends
    # no card on screen for less than 0.3 s: the next card's start decides what is SHOWN (word times overlap), so a
    # short card merges with a neighbour — forward unless it ends a sentence, else backward — when the result still
    # fits one line at ≥ 85 % and has at most max_words + 2 words
    while True:
        starts, ends = timing(cards); changed = False
        for k, cd in enumerate(cards):
            if ends[k] - starts[k] >= 0.25:   # shown time is next start − 1 frame, so 0.29 s is a real 0.32 s gap
                continue
            nxt = cards[k + 1] if k + 1 < len(cards) else None
            for floor in (0.85, 0.7):   # a flash is worse than a card shrunk to 70 %: the lower floor is the last resort
                if nxt and not ends_sentence(cd) and len(cd) + len(nxt) <= st["card_max_words"] + 2 and fits(cd + nxt, floor):
                    cards[k:k + 2] = [cd + nxt]; changed = True; break
                if nxt and not ends_sentence(cd) and len(nxt) >= 2 and fits(cd + nxt[:1], floor) and W[nxt[0]]["text"].rstrip()[-1:] not in ".?!,":
                    cards[k:k + 2] = [cd + nxt[:1], nxt[1:]]; changed = True; break   # take only the next card's first word
                if k > 0 and not ends_sentence(cards[k - 1]) and len(cards[k - 1]) + len(cd) <= st["card_max_words"] + 2 and fits(cards[k - 1] + cd, floor):
                    cards[k - 1:k + 1] = [cards[k - 1] + cd]; changed = True; break
            if changed:
                break
        if not changed:
            break

    for phrase in st.get("key_phrases", []):
        kp = [re.sub(r"[^\w']", "", x).lower() for x in phrase.split()]
        flat = [(ci, i) for ci, c in enumerate(cards) for i in c]
        toks = [re.sub(r"[^\w']", "", W[i]["text"]).lower() for _, i in flat]
        for a in range(len(toks) - len(kp) + 1):
            if toks[a:a + len(kp)] == kp:
                c0, c1 = flat[a][0], flat[a + len(kp) - 1][0]
                span = [i for _, i in flat[a:a + len(kp)]]                      # exactly the phrase's words
                before = [i for c in cards[c0:c1 + 1] for i in c if i < span[0]]  # words of the same cards outside the phrase
                after = [i for c in cards[c0:c1 + 1] for i in c if i > span[-1]]  # stay as their own cards
                cards[c0:c1 + 1] = [c for c in ([before] if before else []) + [span] + ([after] if after else [])]
                key_cards = globals().setdefault("KEY_CARDS", set()); key_cards.add(id(span))
                break
    # card timing: start at the first word, end at the last word (≥ card_min_s), but never past the next card's start
    starts, ends = timing(cards)
    f = st["font_size"]; yellow = st["highlight_color_ass"]
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{st['caption_font']},{f},&H00FFFFFF,&H00FFFFFF,&H{st['edge_alpha']}000000,&H{st['shadow_alpha']}000000,0,0,0,0,100,100,0,0,1,{st['edge_width']},{st['shadow']},5,60,60,0,1
Style: Title,{st['title_font']},{st['title_size']},&H00{yellow},&H00FFFFFF,&H{st['edge_alpha']}000000,&H{st['shadow_alpha']}000000,0,0,0,0,100,100,0,0,1,{st['edge_width']},{st['shadow']},5,60,60,0,1
Style: Key,{st.get('key_font', 'Montserrat BoldItalic')},{int(f*st.get('key_scale', 1.45))},&H00FFFFFF,&H00FFFFFF,&H{st['edge_alpha']}000000,&H{st['shadow_alpha']}000000,-1,-1,0,0,100,100,0,0,1,{st['edge_width']},{st['shadow']},5,60,60,0,1
Style: Sub,{st['caption_font']},{int(f*0.8)},&H00FFFFFF,&H00FFFFFF,&H{st['edge_alpha']}000000,&H{st['shadow_alpha']}000000,0,0,0,0,100,100,0,0,1,{st['edge_width']},{st['shadow']},5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    cx, cy = 540, st["caption_center_y"]
    blur = st["edge_blur"]
    for c in cards:
        words = []
        for i in c:
            t = W[i]["text"]
            t = fixes.get(t, t)
            words.append(t)
        # highlight: first word in card matching list → yellow ALL CAPS (strip punctuation for match)
        # list items: "word" (any card) or {"word": "...", "context": "substring the card must contain"}
        card_txt = " ".join(words).lower()
        done = False
        for k, t in enumerate(words):
            core = re.sub(r"[^\w']", "", t).lower()
            hit = any((h == core) if isinstance(h, str) else (h["word"].lower() == core and h.get("context", "").lower() in card_txt) for h in highlights)
            if not done and hit:
                lead = t[:len(t) - len(t.lstrip('"“'))]
                trail = t[len(t.rstrip('.,?!"”')):]
                body = t[len(lead):len(t) - len(trail)] if trail else t[len(lead):]
                words[k] = f"{lead}{{\\c&H{yellow}&}}{body.upper()}{{\\c&HFFFFFF&}}{trail}"
                done = True
        # CTA keyword: white caps, larger (reference "Comment PRIVATE")
        for k, t in enumerate(words):
            core = re.sub(r"[^\w']", "", t).lower()
            if core in [x.lower() for x in st.get("cta_words", [])]:
                words[k] = f"{{\\fs{int(f*1.5)}}}{t.upper()}{{\\fs{f}}}"
        s, e = starts[cards.index(c)], ends[cards.index(c)]
        if id(c) in globals().get("KEY_CARDS", set()):
            plain = " ".join(fixes.get(W[i]["text"], W[i]["text"]) for i in c).upper()
            klines = wrap_key(plain)
            kscale = float(os.environ.get("KEY_SCALE", st.get("key_scale", 1.45)))
            while len(klines) > 3 and kscale > 0.8:       # a long key phrase: smaller key font, never a dropped word
                kscale = round(kscale - 0.05, 2); os.environ["KEY_SCALE"] = str(kscale); klines = wrap_key(plain)
            if len(klines) > 3: raise SystemExit(f"key card does not fit in 3 lines even at scale {kscale}: {plain!r}")
            kfs = min(fit_fs(klines, key_width, int(f * kscale)), int(f * kscale))   # the shrunk scale is RENDERED, not only measured
            kh = len(klines) * kfs * 1.15
            kcy = int(min(cy, st["safe_zone"]["y_max_organic"] - kh / 2 - 8))   # keep the block above the UI line
            kfst = f"\\fs{kfs}" if kfs != int(f * st.get("key_scale", 1.45)) else ""
            ev.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Key,,0,0,0,,{{\\an5\\pos({cx},{kcy}){kfst}\\blur{blur}}}{'\\N'.join(klines)}")
            continue
        lines = split_lines(words)
        text = "\\N".join(lines)
        cfs = fit_fs(lines, text_width, f)
        ccy = int(min(cy, st["safe_zone"]["y_max_organic"] - len(lines) * cfs * 1.2 / 2 - 8))   # a two-line card stays above the UI line
        cfst = f"\\fs{cfs}" if cfs != f else ""
        ev.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{{\\an5\\pos({cx},{ccy}){cfst}\\blur{blur}}}{text}")
    # title fit: the title font file is measured with Pillow; a title wider than the safe zone (768 px) is wrapped into
    # two balanced lines, and shrunk with \fs only if a single line still does not fit (seen clipped at both edges in v2)
    fontsdir = args[args.index("--fontsdir") + 1] if "--fontsdir" in args else "fonts"
    tfont = None
    # the title font file: style.json "title_font_file" (a file-name prefix), else the bundled Montserrat Bold Italic
    prefs = [str(st.get("title_font_file", "")).lower(), "display", "montserrat-bolditalic"]
    files = sorted(os.listdir(fontsdir)) if os.path.isdir(fontsdir) else []
    for pref in [p for p in prefs if p]:
        for fn in files:
            if fn.lower().startswith(pref):
                tfont = ImageFont.truetype(os.path.join(fontsdir, fn), st["title_size"]); break
        if tfont is not None: break
    def fit_title(text):
        if tfont is None:
            return text, st["title_size"], 1
        width = lambda s: tfont.getlength(s)
        if width(text) <= 768:
            return text, st["title_size"], 1
        ws = text.split(); best = None
        for k in range(1, len(ws)):
            a, b = " ".join(ws[:k]), " ".join(ws[k:]); w = max(width(a), width(b))
            if best is None or w < best[0]:
                best = (w, a + "\\N" + b)
        if best and best[0] <= 768:
            return best[1], st["title_size"], 2
        scale = 768 / (best[0] if best else width(text))
        return (best[1] if best else text), int(st["title_size"] * scale), (2 if best else 1)
    for t in titles:
        style = "Title"
        y = t.get("y", st["title_center_y"])
        fad = t.get("fade_ms", 150)
        if t.get("steps"):   # for a steps block, y is the block's TOP edge; the title is centred half a title below it
            y = y + st["title_size"] // 2
        text, fs, nlines = fit_title(t["text"])
        if nlines == 2 and y - fs < 288:
            y = 288 + fs          # a two-line block in the top band must stay below the safe-zone top
        fstag = f"\\fs{fs}" if fs != st["title_size"] else ""
        ev.append(f"Dialogue: 1,{ass_time(t['start'])},{ass_time(t['end'])},{style},,0,0,0,,{{\\an5\\pos(540,{y}){fstag}\\blur{blur}\\fad({fad},{fad})}}{text}")
        if nlines == 2:
            print(f"  title wrapped to two lines: {t['text']!r} (fs {fs}, y {y})")
        if t.get("sub"):
            ev.append(f"Dialogue: 1,{ass_time(t['start'])},{ass_time(t['end'])},Sub,,0,0,0,,{{\\an5\\pos(540,{y + st['title_size']*0.75 + (fs*0.55 if nlines == 2 else 0)})\\blur{blur}\\fad({fad},{fad})}}{t['sub']}")
        # "steps": numbered lines that appear one by one under the title and stay until the title ends
        # (homework rule: when the speaker gives homework, the steps go on screen as they are said)
        for k, s in enumerate(t.get("steps", [])):
            yy = y + st["title_size"] * 0.9 + k * int(f * 1.25)
            ev.append(f"Dialogue: 1,{ass_time(s['start'])},{ass_time(t['end'])},Sub,,0,0,0,,{{\\an5\\pos(540,{yy})\\blur{blur}\\fad({fad},{fad})}}{{\\c&H{yellow}&}}{k+1}{{\\c&HFFFFFF&}}  {s['text']}")
    open(out, "w").write(hdr + "\n".join(ev) + "\n")
    def card_lines(c):
        ws = [fixes.get(W[i]["text"], W[i]["text"]) for i in c]
        if id(c) in globals().get("KEY_CARDS", set()):
            return wrap_key(" ".join(ws).upper())
        return split_lines(ws)
    def card_fs(c, lines):
        if id(c) in globals().get("KEY_CARDS", set()):
            ks = float(os.environ.get("KEY_SCALE", st.get("key_scale", 1.45)))
            return min(fit_fs(lines, key_width, int(f * ks)), int(f * ks))
        return fit_fs(lines, text_width, f)
    recs = []
    for c in cards:
        ls = card_lines(c)
        recs.append({"start": starts[cards.index(c)], "end": W[c[-1]]["end"], "end_shown": ends[cards.index(c)], "text": " ".join(fixes.get(W[i]["text"], W[i]["text"]) for i in c),
                     "lines": ls, "fs": card_fs(c, ls), "key": id(c) in globals().get("KEY_CARDS", set())})
    json.dump(recs, open(out.replace(".ass", "_cards.json"), "w"), indent=0)
    shrunk = [(r["text"], r["fs"]) for r in recs if r["fs"] != (int(f * st.get("key_scale", 1.45)) if r["key"] else f)]
    if shrunk:
        print(f"  {len(shrunk)} cards shrunk to fit the safe zone: {shrunk}")
    print(f"{len(cards)} caption cards, {len(titles)} title cards -> {out}")
    for c in cards[:12]:
        print(f"  {W[c[0]]['start']:6.2f}-{W[c[-1]]['end']:6.2f}  {' '.join(W[i]['text'] for i in c)}")

if __name__ == "__main__":
    main()
