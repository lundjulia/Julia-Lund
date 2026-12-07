#!/usr/bin/env python3
"""Validate timeline.json against the layout preset and the registry. Prints every rejection with its fix; exit 1 if any.

Usage: validate_timeline.py timeline.json [--layout v2/presets/layout.json] [--words words.json] [--faces faces_yunet.json]
                            [--must-names a,b,c] [--json]
faces_yunet.json (optional, P5): [{"f": out_frame, "box": [x, y, w, h]}, ...] on the OUTPUT timeline.
"""
import sys, os, json, argparse, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from components import COMPONENTS, DEPTHS, MOTIONS, REVEALS, LAYOUTS

NUMWORDS = {"zero":0,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"nine":9,"ten":10,"eleven":11,"twelve":12,
            "thirteen":13,"fourteen":14,"fifteen":15,"sixteen":16,"seventeen":17,"eighteen":18,"nineteen":19,"twenty":20,"thirty":30,
            "forty":40,"fifty":50,"sixty":60,"seventy":70,"eighty":80,"ninety":90,"hundred":100,"thousand":1000,"million":10**6,"billion":10**9,
            "half":0.5,"quarter":0.25}

def words_to_number_tokens(text):
    """Return the set of number strings a phrase can stand for: digits as written plus number words combined (seven billion -> 7000000000)."""
    out = set(re.findall(r"\d[\d,\.]*", text))
    out |= {d.replace(",", "") for d in out}
    toks = re.findall(r"[a-z]+", text.lower()); total = 0; cur = 0; seen = False
    for w in toks:
        if w not in NUMWORDS:
            if seen: out.add(str(int(total + cur))); total = cur = 0; seen = False
            continue
        v = NUMWORDS[w]; seen = True
        if v >= 1000: total += (cur or 1) * v; cur = 0
        elif v == 100: cur = (cur or 1) * 100
        else: cur += v
    if seen: out.add(str(int(total + cur)))
    return out

def rect_hit(a, b):
    ax, ay, aw, ah = a; bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah

def validate(tl, layout, words=None, faces=None, must_names=()):
    R = []  # rejections
    W = []  # warnings (not checked)
    def rej(ev, msg, fix): R.append(f"{ev.get('id','?')}: {msg} -> {fix}")
    fps = tl.get("fps"); frames = tl.get("frames")
    if tl.get("version") != 2: R.append("timeline: version must be 2 -> set \"version\": 2")
    if not isinstance(fps, int) or fps <= 0: R.append("timeline: fps must be a positive int"); fps = fps or 30
    if not isinstance(frames, int) or frames <= 0: R.append("timeline: frames must be a positive int (plan duration * fps)"); frames = frames or 0
    tone = tl.get("tone"); tones = layout["tones"]
    if tone not in tones: R.append(f"timeline: tone must be one of {list(tones)} -> set tone"); tone = "explainer"
    evs = tl.get("events")
    if not isinstance(evs, list): R.append("timeline: events must be a list"); return R, W
    sz = layout["safe_zone"]; band = layout["caption_band"]; allowed = tones[tone]["components"]
    ids = set(); transcript = " ".join(w.get("word", w.get("text", "")) for w in (words or [])).lower()
    for ev in evs:
        if not isinstance(ev, dict): R.append("events: every event must be an object"); continue
        i = ev.get("id")
        if not i or i in ids: rej(ev, "missing or duplicate id", "give each event a unique id (ev01, ev02, ...)")
        ids.add(i)
        comp = ev.get("component")
        if comp not in COMPONENTS: rej(ev, f"unknown component {comp!r}", f"use one of {list(COMPONENTS)}"); continue
        if allowed != "all" and comp not in allowed: rej(ev, f"component {comp} not allowed in tone {tone!r}", f"use one of {allowed} or set tone: explainer (needs the owner's OK)")
        if ev.get("depth") not in DEPTHS: rej(ev, f"depth {ev.get('depth')!r}", f"use one of {DEPTHS}")
        s, e = ev.get("start_f"), ev.get("end_f")
        if not (isinstance(s, int) and isinstance(e, int)): rej(ev, "start_f/end_f must be ints (frames, not seconds)", "snap: round(t * fps)"); continue
        if not (0 <= s < e <= frames): rej(ev, f"frames [{s},{e}) outside [0,{frames}) or empty", "fix the window")
        props0 = ev.get("props") or {}
        animated = comp == "notes.card" or bool(props0.get("zoom")) or any((a.get("t_ms") or 0) > 0 for a in (props0.get("annotations") or [])) or comp in ("counter", "stat.icons", "video.card")
        cap = 14.0 if comp == "notes.card" else (layout.get("max_event_s_animated", 8.0) if animated else layout["max_event_s"])   # a Notes card types for as long as the reading takes
        if (e - s) > cap * fps and ev is not evs[0]: rej(ev, f"event longer than {cap} s", "shorten or split it (nothing static > 5 s; zoomed/annotated cards up to 8 s)")
        props = ev.get("props") or {}
        spec = COMPONENTS[comp]
        for k, t in spec["props"].items():
            if k not in props: rej(ev, f"props.{k} missing", f"{comp} needs {list(spec['props'])}")
            elif not isinstance(props[k], t): rej(ev, f"props.{k} has type {type(props[k]).__name__}", f"expected {t}")
        for k in props:
            if k not in spec["props"] and k not in spec["optional"]: rej(ev, f"props.{k} unknown for {comp}", f"allowed: {list(spec['props']) + list(spec['optional'])}")
        box = props.get("box")
        if isinstance(box, list):
            if len(box) != 4 or not all(isinstance(v, int) for v in box) or box[2] <= 0 or box[3] <= 0: rej(ev, f"box {box}", "box = [x, y, w, h] ints")
            else:
                x, y, w, h = box
                if ev.get("shift_overlap") is not None and ev.get("depth") != "behind": rej(ev, "shift_overlap on a non-BEHIND event", "only BEHIND cards shift the footage")
                if ev.get("layout") and ev["layout"] not in LAYOUTS: rej(ev, f"layout {ev['layout']!r}", f"one of {LAYOUTS}")
                band_card = ev.get("layout") == "top-third"
                if ev.get("depth") in ("top", "front"):
                    if band_card and (y != 0 or x != 0 or w != layout["width"]): rej(ev, "top-third card must be the full-width band from y=0", "box = [0, 0, 1080, h]")
                    y_min = 100 if ev.get("zone") == "top-edge" else sz["y_min"]
                    if ev.get("fixed_box") and y + h > band[0] and not ev.get("replaces_captions"): rej(ev, f"fixed box reaches the caption band {band}", "bottom edge must be < 1270, or set replaces_captions (word-for-word text only)")
                    if ev.get("replaces_captions") and comp not in ("notes.card", "key.card"): rej(ev, "replaces_captions on a non-text card", "only a notes.card or key.card with the exact spoken words may replace captions")
                    if ev.get("zone") == "top-edge" and y < sz["y_min"]: W.append(f"{i}: in the top zone (y {y} < {sz['y_min']}), zone: top-edge — allowed for graphics; the safe zone applies to captions/titles")
                    if not band_card and (x < sz["x_min"] or x + w > sz["x_max"] or y < y_min or y + h > sz["y_max"]):
                        rej(ev, f"box {box} leaves the safe zone {sz}", "move/shrink the card (BEHIND cards may use the full frame)")
                    if y < band[1] and y + h > band[0] and not ev.get("replaces_captions"):
                        rej(ev, f"box {box} crosses the caption band {band}", "captions are never hidden: put the card above y=1270 (or make it BEHIND); a word-for-word notes.card may set replaces_captions")
                    if faces:
                        fm = layout["face_margin"]
                        for fb in faces:
                            if s <= fb["f"] < e:
                                fx, fy, fw, fh = fb["box"]; big = [fx - fm["side"], fy - fm["top"], fw + 2 * fm["side"], fh + fm["top"] + fm["bottom"]]
                                if rect_hit(box, big): rej(ev, f"box covers the face at frame {fb['f']}", "move the card or make it BEHIND"); break
                if x < 0 or y < 0 or x + w > layout["width"] or y + h > layout["height"]: rej(ev, f"box {box} outside the frame", "clamp to 1080x1920")
        if "motion" in props and props["motion"] not in MOTIONS: rej(ev, f"motion {props['motion']!r}", f"use one of {MOTIONS}")
        anc = ev.get("anchor") or {}
        if not isinstance(anc.get("words"), str) or not anc.get("words"): rej(ev, "anchor.words missing", "quote the spoken words the graphic answers")
        if not (isinstance(anc.get("src_t"), list) and len(anc["src_t"]) == 2): rej(ev, "anchor.src_t missing", "[start_s, end_s] on the SOURCE timeline")
        if not isinstance(ev.get("why"), str) or len(ev.get("why", "")) < 8: rej(ev, "why missing", "one sentence on why this graphic helps the viewer")
        ext = spec["external"]
        if ext and props.get(ext):
            if not isinstance(ev.get("source_url"), str) or not ev["source_url"]: rej(ev, "source_url missing for an external asset", "link where the file came from (Drive link, page URL)")
            if ev.get("licence") not in layout["licences"]: rej(ev, f"licence {ev.get('licence')!r}", f"one of {layout['licences']}")
            if not os.path.exists(props[ext]): rej(ev, f"file not found: {props[ext]}", "download it first (sourcing step)")
        if comp == "counter":
            nums = words_to_number_tokens(anc.get("words", ""))
            want = words_to_number_tokens(str(props.get("display", "")) + " " + str(props.get("to", "")))
            if not (nums & want): rej(ev, f"counter {props.get('display')!r} not in the anchor words {anc.get('words')!r}", "counters only for numbers actually spoken")
        if comp == "name.card":
            nm = str(props.get("name", "")).lower()
            if nm and nm not in [m.lower() for m in must_names] and (not transcript or nm.split()[-1] not in transcript):
                rej(ev, f"name {props.get('name')!r} neither in must_names nor spoken", "check the spelling or add it to must_names")
        if comp == "key.card":
            if props.get("reveal") not in REVEALS: rej(ev, f"reveal {props.get('reveal')!r}", f"one of {REVEALS}")
            if props.get("reveal", "none") != "none" and (e - s) < layout["key_card_reveal_min_s"] * fps: rej(ev, "key card with a reveal shorter than 1 s", "lengthen it")
        if comp == "card.highlight": W.append(f"{i}: highlight OCR match not checked (sourcing step, P6)")
    # ordering rules
    starts = sorted((ev["start_f"], ev.get("id")) for ev in evs if isinstance(ev, dict) and isinstance(ev.get("start_f"), int))
    bands = sorted((ev["start_f"], ev.get("id")) for ev in evs if isinstance(ev, dict) and ev.get("layout") and isinstance(ev.get("start_f"), int))
    if bands and bands[0][0] < layout["first_event_min_f"]:
        R.append(f"{bands[0][1]}: first footage-replacing band at frame {bands[0][0]} < {layout['first_event_min_f']} -> speaker first for 2.2 s (RULES §5); cards over the speaker may start at frame 0")
    gap = tones[tone]["min_gap_s"] * fps
    for (a, ia), (b, ib) in zip(starts, starts[1:]):
        if b - a < gap: R.append(f"{ib}: starts {(b - a) / fps:.1f} s after {ia}; minimum spacing is {tones[tone]['min_gap_s']} s -> drop one or merge them")
    cap = int(frames / fps / tones[tone]["max_rate_s"]) + 1
    if len(starts) > cap: R.append(f"{len(starts)} events in {frames / fps:.0f} s; tone {tone!r} allows one per {tones[tone]['max_rate_s']} s on average (max {cap}) -> drop {len(starts) - cap}")
    keys = sorted(ev["start_f"] for ev in evs if isinstance(ev, dict) and ev.get("component") == "key.card" and isinstance(ev.get("start_f"), int))
    for a, b in zip(keys, keys[1:]):
        if b - a < layout["key_card_min_gap_s"] * fps: R.append(f"key cards at {a} and {b} within {layout['key_card_min_gap_s']} s -> keep one")
    budget = sum(ev["end_f"] - ev["start_f"] for ev in evs if isinstance(ev, dict) and isinstance(ev.get("start_f"), int) and isinstance(ev.get("end_f"), int))
    if budget > layout["alpha_budget_frames"]:
        longest = sorted(evs, key=lambda ev: -(ev.get("end_f", 0) - ev.get("start_f", 0)))[:3]
        R.append(f"alpha budget {budget} > {layout['alpha_budget_frames']} frames -> shorten/drop: {[ev.get('id') for ev in longest]}")
    if not faces: W.append("face boxes not checked (no --faces file)")
    return R, W

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("timeline"); ap.add_argument("--layout", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "presets", "layout.json"))
    ap.add_argument("--words"); ap.add_argument("--faces"); ap.add_argument("--must-names", default=""); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    tl = json.load(open(a.timeline)); layout = json.load(open(a.layout))
    words = json.load(open(a.words)) if a.words else None
    if isinstance(words, dict): words = words.get("words", words.get("segments", []))
    faces = json.load(open(a.faces)) if a.faces else None
    R, W = validate(tl, layout, words, faces, [m for m in a.must_names.split(",") if m])
    if a.json: print(json.dumps({"rejections": R, "warnings": W}, indent=1))
    else:
        for w in W: print("WARN", w)
        for r in R: print("REJECT", r)
        print(f"{len(R)} rejection(s), {len(tl.get('events', []))} event(s)")
    sys.exit(1 if R else 0)

if __name__ == "__main__":
    main()
