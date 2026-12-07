#!/usr/bin/env python3
"""Build the cut plan from aligned words + editorial decisions + pause rules.

Usage: plan_cuts.py words.json runs.json decisions.json energy.json plan.json cut_table.md
Rules (field-tested numbers, see research/01):
  pad_in 0.12 s before first kept word, pad_out 0.18 s after last kept word of a span
  gap between kept spans with nothing dropped in between:
      gap <= 0.45 s            -> keep as is (merge)
      sentence boundary (.?!)  -> trim to breath 0.30 s
      mid-sentence             -> trim to 0.20 s (only if gap >= 0.45; mid-sentence pauses < 1.0 s are
                                  trimmed, not removed)
  min clip 0.10 s; edges rounded to the 30 fps frame grid
Punch-ins: alternate 1.00 / 1.10 / 1.00 / 1.16 / 1.00 / 1.08 across hard cuts (never on a merge).
"""
import sys, json, re, os
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import ui

FPS = 30
PAD_IN, PAD_OUT = 0.12, 0.18
MERGE_GAP = 0.45
BREATH_SENT, BREATH_MID = 0.28, 0.18
PUNCH_CYCLE = [1.0, 1.10, 1.0, 1.16, 1.0, 1.08]

def norm(s):
    return re.sub(r"[^\w']+", " ", s.lower()).strip()

def grid(t):
    return round(round(t * FPS) / FPS, 3)

def grid_quiet(t, edb, ehop):
    """Snap t to the 30 fps grid choosing the neighbouring grid point with the lower energy."""
    import math
    lo, hi = math.floor(t * FPS) / FPS, math.ceil(t * FPS) / FPS
    e = lambda x: edb[min(len(edb) - 1, int(x / ehop))]
    return round(lo if e(lo) <= e(hi) else hi, 3)

def find_span(words, run, from_text, to_text, occurrence=1):
    """Return (i0, i1) word indices in `run` for the span starting with from_text and ending with to_text.
    Matching is on letters/digits only, joined across words, so tokens such as "11:00", "4,000" or "0.1%" match whatever the
    aligner/transcript did with their punctuation (the old per-token compare split "11:00" into two tokens and never matched)."""
    rw = [w for w in words if run is None or w["run"] == run]
    k = lambda s: re.sub(r"[\W_]+", "", s.lower())
    fk, tk = k(from_text), k(to_text)
    def window_ends(start, want):
        """Index of the last word of a window starting at `start` whose joined key equals `want`, else None."""
        acc = ""
        for j in range(start, len(rw)):
            acc += k(rw[j]["text"])
            if acc == want: return j
            if len(acc) >= len(want) or not want.startswith(acc): return None
        return None
    hits = 0
    for a in range(len(rw)):
        if window_ends(a, fk) is None: continue
        hits += 1
        if hits == occurrence:
            for b in range(a, len(rw)):
                acc = ""
                for c in range(b, a - 1, -1):          # window ending at b, growing backwards
                    acc = k(rw[c]["text"]) + acc
                    if acc == tk: return rw[a]["i"], rw[b]["i"]
                    if len(acc) >= len(tk): break
    raise SystemExit(f"span not found in run {run}: {from_text!r} .. {to_text!r}")

def main():
    words_p, runs_p, dec_p, energy_p, plan_out, table_out = sys.argv[1:7]
    words = json.load(open(words_p))["words"]
    runs = {r["i"]: r for r in json.load(open(runs_p))["runs"]}
    # the aligner strips punctuation: re-attach it from the run transcript when token counts match
    key = lambda s: re.sub(r"[\W_]+", "", s.lower())
    for rid, r in runs.items():
        toks = r["text"].split()
        rw = [w for w in words if w["run"] == rid]
        if len(toks) == len(rw):
            for tk, w in zip(toks, rw):
                if key(tk) == key(w["text"]):
                    w["text"] = tk
        else:
            print(f"  (run {rid}: {len(toks)} transcript tokens vs {len(rw)} aligned words; punctuation not attached)")
    # per-run transcripts capitalize every run start and end every run with a period; the whole-clip
    # transcript knows the real sentence boundaries, so borrow its casing/punctuation where tokens match
    full_p = os.path.join(os.path.dirname(words_p), "full_transcript.txt")
    if os.path.exists(full_p):
        import difflib
        ftoks = open(full_p).read().split()
        a = [key(t) for t in ftoks]; b = [key(w["text"]) for w in words]
        sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
        n = 0
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            # equal: borrow casing/punctuation. replace of equal length: the per-piece transcript misheard a
            # short piece out of context ("now" -> "No."); the whole-clip transcript had the context.
            if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                for i, j in zip(range(i1, i2), range(j1, j2)):
                    if tag == "replace":
                        print(f"    piece transcript {words[j]['text']!r} -> whole-clip {ftoks[i]!r} at {words[j]['start']:.2f}s")
                    words[j]["text"] = ftoks[i]; n += 1
        print(f"  punctuation/casing borrowed from whole-clip transcript for {n}/{len(words)} words")
    for w in words:  # sanitize snapped boundaries
        if w["end"] < w["start"] + 0.02:
            w["end"] = round(w["start"] + 0.02, 3)
    dec = json.load(open(dec_p))
    drop = {}  # word index -> reason
    def runs_by_text(match):
        """Runs whose transcript equals `match`, or starts with it when it is ≥ 3 words (punctuation-insensitive)."""
        m = norm(match); hits = []
        for r in runs.values():
            t = norm(r["text"])
            if t == m or (len(m.split()) >= 3 and t.startswith(m)):
                hits.append(r["i"])
        return hits
    def run_by_text(match):
        h = runs_by_text(match); return h[0] if h else None
    for d in dec["drop_runs"]:
        rids = [d["run"]] if "run" in d else runs_by_text(d["match"])
        if not rids:
            print(f"  (drop_runs: no run matches {d['match']!r}; skipped)"); continue
        for w in words:
            if w["run"] in rids:
                drop[w["i"]] = d["reason"]
    for d in dec["drop_word_spans"]:
        i0, i1 = find_span(words, d.get("run"), d["from"], d["to"], d.get("occurrence", 1))
        for i in range(i0, i1 + 1):
            drop[i] = d["reason"]
    for d in dec["drop_words"]:
        i0, i1 = find_span(words, d.get("run"), d["text"], d["text"].split()[-1], d.get("occurrence", 1))
        for i in range(i0, i1 + 1):
            drop[i] = d["reason"]

    kept = [w for w in words if w["i"] not in drop]
    # voiced sounds between two words that no word covers ("ah", "mm", breaths): diagnose.py writes
    # unaligned.json; each becomes a gap-drop between word i and i+1
    energy = json.load(open(energy_p)); edb = energy["rms_db"]; ehop = energy["hop"]
    quiet_db = energy["floor_db"] + 12.0   # "really quiet": 12 dB above the recording floor, not the run-split threshold
    def silence_after(t, limit):
        """First time ≥ t where the source is quiet for 40 ms (2 frames), searching up to `limit`; None if none."""
        f = int(t / ehop); fl = int(limit / ehop)
        while f + 4 < min(fl, len(edb)):
            if all(edb[f + k] < quiet_db for k in range(5) if f + k < len(edb)):
                return round(f * ehop, 3)
            f += 1
        return None
    def quietest(t0, t1):
        """Time of the quietest 20 ms frame in [t0, t1] (t0 if the window is empty)."""
        f0, f1 = int(t0 / ehop), int(t1 / ehop)
        if f1 <= f0:
            return round(t0, 3)
        return round(min(range(f0, f1), key=lambda f: edb[f]) * ehop, 3)
    def silence_before(t, limit):
        """Last time ≤ t where the source is quiet for 40 ms, searching back to `limit`; None if none."""
        f = int(t / ehop) - 1; fl = int(limit / ehop)
        while f - 4 >= max(fl, 0):
            if all(edb[f - k] < quiet_db for k in range(5) if f - k >= 0):
                return round((f + 1) * ehop, 3)
            f -= 1
        return None
    gapdrop = {}
    ua_p = os.path.join(os.path.dirname(words_p), "unaligned.json")
    if os.path.exists(ua_p):
        n_ext = 0
        regions = json.load(open(ua_p))
        for t_mark in [d["at"] for d in dec.get("drop_regions", [])]:
            for r in regions:
                if r["src_start"] - 0.05 <= t_mark <= r["src_end"] + 0.05:
                    r["label"] = "filler"   # the owner marked this sound as a filler in the cut table
        possible = []
        for r in regions:
            for a, b in zip(words, words[1:]):
                if a["end"] <= r["src_start"] + 0.02 and b["start"] >= r["src_end"] - 0.02:
                    gap_before, gap_after = r["src_start"] - a["end"], b["start"] - r["src_end"]
                    if r.get("label") != "filler" and 0.10 <= r["src_end"] - r["src_start"] <= 0.40:
                        possible.append((r["src_start"], r["src_end"], a["text"], b["text"]))
                    if r.get("label") == "filler":
                        # a real "uh": cut it out between the quietest points on either side; if it runs
                        # straight into the next word the cut lands on the word boundary (fade handles it)
                        r0 = quietest(a["end"], r["src_start"] + 0.03)
                        r1 = quietest(r["src_end"] - 0.03, b["start"]) if gap_after >= 0.06 else round(b["start"] - 0.01, 3)
                        if r1 - r0 >= 0.12:
                            gapdrop[a["i"]] = (round(r0, 3), round(r1, 3))
                    elif gap_before < 0.16:          # voice continues (almost) straight out of the word: it IS the word
                        a["end"] = max(a["end"], r["src_end"]); n_ext += 1
                    elif gap_after < 0.10:           # voice runs straight into the next word: part of it
                        b["start"] = min(b["start"], r["src_start"]); n_ext += 1
                    elif r["src_end"] - r["src_start"] >= 0.20:   # isolated sound ≥ a syllable: cut it, in the silence
                        r0 = r["src_start"] - 0.04; r1 = min(r["src_end"] + 0.04, b["start"] - 0.08)
                        if r1 - r0 >= 0.15:
                            gapdrop[a["i"]] = (round(r0, 3), round(r1, 3))
                    break
        print(f"  {n_ext} word boundaries extended over attached sounds; {len(gapdrop)} vocal sounds will be cut")
    else:
        possible = []
    hidden = set()   # dropped words that stay in the audio because no silence surrounds them
    # contiguous kept spans (contiguous in word index)
    spans = []
    for w in kept:
        prev = spans[-1][-1] if spans else None
        if prev and w["i"] == prev["i"] + 1 and w["start"] - prev["end"] <= MERGE_GAP and prev["i"] not in gapdrop:
            spans[-1].append(w)
        else:
            spans.append([w])

    # decide boundaries between consecutive spans
    segs = []
    for k, sp in enumerate(spans):
        s = sp[0]["start"] - PAD_IN
        e = sp[-1]["end"] + PAD_OUT
        prev_i = spans[k - 1][-1]["i"] if k > 0 else None
        hard_cut_before = k > 0 and (sp[0]["i"] - prev_i > 1 or prev_i in gapdrop)
        if hard_cut_before:
            dropped_between = words[prev_i + 1: sp[0]["i"]]
            prev_end = segs[-1]["words"][-1]["end"]
            if dropped_between:
                # cut OUT where the voice has actually stopped after the last kept word (not where the
                # aligner thinks the word ends), bounded by the first dropped word; cut IN in the silence
                # before the first kept word, bounded by the last dropped word
                lim_out = dropped_between[0]["start"] + 0.03
                so = silence_after(prev_end, lim_out)
                segs[-1]["src_out"] = min(segs[-1]["src_out"], quietest(so, min(so + 0.08, lim_out)) if so is not None else lim_out)
                lim_in = dropped_between[-1]["end"] - 0.03
                si = silence_before(sp[0]["start"], lim_in)
                s = max(s, quietest(max(si - 0.08, lim_in), si) if si is not None else lim_in)
                span = dropped_between[-1]["end"] - dropped_between[0]["start"]
                # a RETAKE (the dropped words are repeated by the words that follow, e.g. "that was, that was") is cut even when no
                # silence surrounds it: leaving it in the audio is a heard repeat (Gemini reel 0:30, 2026-11-21). Only fillers may stay.
                key = lambda ws: re.sub(r"[\W_]+", "", " ".join(w["text"] for w in ws).lower())
                dk = key(dropped_between); nk = key(sp[: len(dropped_between) + 2]); pk = key(segs[-1]["words"][-(len(dropped_between) + 2):])
                retake = len(dk) >= 4 and (nk.startswith(dk) or pk.endswith(dk))
                if retake and (so is None or si is None):
                    segs[-1]["src_out"] = quietest(prev_end - 0.03, prev_end + 0.03); segs[-1]["fade_out"] = 0.04
                    s = quietest(sp[0]["start"] - 0.03, sp[0]["start"] + 0.03); fade_in_long = True
                    print(f"  (retake '{' '.join(w['text'] for w in dropped_between)}' at {dropped_between[0]['start']:.2f}s cut without silence, 40 ms fades — listen)")
                elif (so is None or si is None) and span < 0.8:
                    # a short filler inside continuous voice cannot be cut cleanly: keep it
                    segs[-1]["src_out"] = e; segs[-1]["words"] += dropped_between + sp
                    for w in dropped_between:
                        drop.pop(w["i"], None); hidden.add(w["i"])   # spoken (cannot be cut) but not captioned
                    print(f"  (kept '{' '.join(w['text'] for w in dropped_between)}' at {dropped_between[0]['start']:.2f}s: no silence around it, cutting would clip a word)")
                    continue
                if so is None:   # long dropped span, voice runs straight into it: cut on the word boundary, longer fade
                    segs[-1]["src_out"] = quietest(prev_end - 0.03, prev_end + 0.03); segs[-1]["fade_out"] = 0.04
                    print(f"  (boundary cut after '{segs[-1]['words'][-1]['text']}' at {prev_end:.2f}s: no silence, 40 ms fade — listen)")
                if si is None:
                    s = quietest(sp[0]["start"] - 0.03, sp[0]["start"] + 0.03); fade_in_long = True
                    print(f"  (boundary cut before '{sp[0]['text']}' at {sp[0]['start']:.2f}s: no silence, 40 ms fade — listen)")
                else:
                    fade_in_long = False
            else:  # gap-drop of an unaligned sound between two kept words (r0/r1 already sit in quiet)
                r0, r1 = gapdrop[prev_i]
                segs[-1]["src_out"] = min(segs[-1]["src_out"], r0)
                s = max(s, r1)
            removed = s - segs[-1]["src_out"]
            if removed < 0.15 and dropped_between:
                # not worth a jump cut: keep the filler, merge spans
                segs[-1]["src_out"] = e; segs[-1]["words"] += sp
                print(f"  (kept '{' '.join(w['text'] for w in dropped_between)}' at {dropped_between[0]['start']:.2f}s: removing it would save only {removed*1000:.0f} ms)")
                continue
        segs.append({"src_in": s, "src_out": e, "words": sp, "hard_cut_before": hard_cut_before, "fade_in": 0.04 if (hard_cut_before and locals().get("fade_in_long")) else None})
        fade_in_long = False
    # merge / trim gaps where nothing was dropped
    merged = []
    for seg in segs:
        if merged and not seg["hard_cut_before"]:
            prev = merged[-1]
            gap = seg["words"][0]["start"] - prev["words"][-1]["end"]
            if gap <= MERGE_GAP:
                prev["src_out"] = seg["src_out"]; prev["words"] += seg["words"]
                continue
            sentence_end = prev["words"][-1]["text"].rstrip()[-1:] in ".?!"
            breath = BREATH_SENT if sentence_end else BREATH_MID
            # a trim may only land in measured silence: cut out once the voice has stopped after the last
            # word, cut in just before the voice starts for the next word; if the pause is fully voiced
            # (a breath that never drops below the floor) leave it alone
            a_t, b_t = prev["words"][-1]["end"], seg["words"][0]["start"]
            so = silence_after(a_t, b_t); si = silence_before(b_t, a_t)
            if so is None or si is None or si - so < 0.10:
                prev["src_out"] = seg["src_out"]; prev["words"] += seg["words"]
                continue
            out_t = quietest(so, min(so + 0.08, b_t))            # quietest frame right after the voice stops
            in_t = quietest(max(si - 0.08, out_t), si)             # quietest frame right before it starts again
            air = (out_t - a_t) + (b_t - in_t)
            if air < breath:                                        # keep `breath` seconds of air (it is silence)
                in_t = max(out_t + 0.02, in_t - (breath - air))
            prev["src_out"] = out_t
            seg["src_in"] = in_t
            if seg["src_in"] - prev["src_out"] < 0.10:              # nothing worth removing
                prev["src_out"] = seg["src_out"]; prev["words"] += seg["words"]
                continue
            seg["trim_only"] = True
        merged.append(seg)
    # frame grid, min clip, output timeline, punch-ins
    t = 0.0; punch_i = 0; plan = []; last_change = -99.0
    for k, seg in enumerate(merged):
        si, so = grid_quiet(max(0, seg["src_in"]), edb, ehop), grid_quiet(seg["src_out"], edb, ehop)
        if so - si < 0.10:
            continue
        # change framing at every hard cut and at every pause trim that removed ≥ 0.4 s (a visible jump)
        removed = si - merged[k - 1]["src_out"] if k > 0 else 0
        if k > 0 and (not seg.get("trim_only") or removed >= 0.4):
            punch_i = (punch_i + 1) % len(PUNCH_CYCLE); last_change = t
        plan.append({"k": len(plan), "src_in": si, "src_out": so, "out_in": grid(t), "out_out": grid(t + so - si),
                     "punch": PUNCH_CYCLE[punch_i], "cut_type": "hard" if (k > 0 and not seg.get("trim_only")) else ("pause-trim" if k > 0 else "start"),
                     "text": " ".join(w["text"] for w in seg["words"]),
                     "first_word": seg["words"][0]["i"], "last_word": seg["words"][-1]["i"],
                     "fade_in": seg.get("fade_in") or (0.03 if (k > 0 and not seg.get("trim_only")) else 0.012),
                     "fade_out": seg.get("fade_out") or 0.012})
        t += so - si
    total_src = words[-1]["end"]
    duration = t
    # word timing map for captions: each kept word -> output time
    wmap = {}
    for p in plan:
        off = p["out_in"] - p["src_in"]
        for w in words[p["first_word"]:p["last_word"] + 1]:
            if w["i"] not in drop:
                wmap[w["i"]] = {"start": round(max(p["out_in"], w["start"] + off), 3), "end": round(min(p["out_out"], w["end"] + off), 3), "text": w["text"]}
                if w["i"] in hidden:
                    wmap[w["i"]]["hide"] = True
    json.dump({"fps": FPS, "duration": round(duration, 3), "source_duration": round(total_src, 3),
               "segments": plan, "dropped": {str(i): r for i, r in drop.items()}, "word_out_times": wmap}, open(plan_out, "w"), indent=1)

    # cut table for approval
    lines = ["# " + ui.t("table_title"), "",
             ui.t("table_summary", src=total_src, dur=duration, n=len(plan),
                  hard=sum(1 for p in plan if p["cut_type"] == "hard"),
                  trims=sum(1 for p in plan if p["cut_type"] == "pause-trim")), ""]
    lines.append("## " + ui.t("kept")); lines.append("")
    for p in plan:
        tag = {"start": "", "hard": " ✂︎", "pause-trim": " ·"}[p["cut_type"]]
        lines.append(f"- `{p['out_in']:6.2f}`{tag} {p['text']}")
    lines.append(""); lines.append("## " + ui.t("dropped")); lines.append("")
    for d in dec["drop_runs"]:
        rid = d["run"] if "run" in d else run_by_text(d["match"])
        if rid is not None:
            lines.append(f"- {runs[rid]['start']:.1f}s: \"{runs[rid]['text']}\" — {d['reason']}")
    for d in dec["drop_word_spans"]:
        lines.append(f"- \"{d['from']} … {d['to']}\" — {d['reason']}")
    for d in dec["drop_words"]:
        lines.append(f"- \"{d['text']}\" — {d['reason']}")
    if possible:
        lines.append(""); lines.append("## " + ui.t("possible")); lines.append("")
        for s0, s1, wa, wb in possible:
            seg = next((q for q in plan if q["src_in"] <= s0 <= q["src_out"]), None)
            if seg:
                ot = seg["out_in"] + (s0 - seg["src_in"])
                lines.append(ui.t("possible_row", t=f"{int(ot//60)}:{ot%60:04.1f}", s=s0, a=wa, b=wb, d=s1 - s0))
    lines.append(""); lines.append("## " + ui.t("flagged")); lines.append("")
    for n in dec.get("keep_notes", []):
        lines.append(f"- {n.get('at', n.get('run'))}: {n['note']}")
    over = duration - 90
    lines.append(""); lines.append("## " + ui.t("length", dur=duration, target=90, sign="+" if over > 0 else "", over=over)); lines.append("")
    if over > 0:
        lines.append(ui.t("length_order", target=90)); lines.append("")
        acc = 0
        for o in dec["optional_cuts_to_reach_90s"]:
            acc += o["est_s"]
            lines.append(ui.t("loss_row", x=o["est_s"], y=duration - acc, text=o["text"], loss=o["loss"]))
    open(table_out, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
