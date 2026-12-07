#!/usr/bin/env python3
"""Decide the geometry of every top-third band window from the face: band height `top_h` and footage offset `src_y` such that
the hairline stays under the band and the chin stays above the caption band. Writes both into shots.json and sets the matching
event's box to [0, 0, 1080, top_h] in timeline.json (run BEFORE build_events).

Usage: plan_bands.py shots.json timeline.json plan.json source_cfr.mp4 [--band-top 1270] [--th-max 770 --th-min 600]
"""
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compose import face_box, CASCADE

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("shots"); ap.add_argument("timeline"); ap.add_argument("plan"); ap.add_argument("source")
    ap.add_argument("--band-top", type=int, default=1270); ap.add_argument("--th-max", type=int, default=770); ap.add_argument("--th-min", type=int, default=600)
    ap.add_argument("--cascade", default=CASCADE); ap.add_argument("--chin", type=int, default=20); ap.add_argument("--hair", type=int, default=40); ap.add_argument("--margin", type=int, default=40)
    a = ap.parse_args()
    sh = json.load(open(a.shots)); tl = json.load(open(a.timeline)); plan = json.load(open(a.plan)); fps = tl["fps"]
    by_window = {(e["start_f"], e["end_f"]): e for e in tl["events"] if e.get("layout") == "top-third"}
    for ly in sh.get("layouts", []):
        if ly["type"] != "top-third": continue
        a0, a1 = ly["out_f"]; boxes = []
        for n in (a0 + 5, (a0 + a1) // 2, a1 - 5):
            t_out = n / fps; seg = next((q for q in plan["segments"] if q["out_in"] <= t_out <= q["out_out"]), None)
            if not seg: continue
            b = face_box(a.source, seg["src_in"] + (t_out - seg["out_in"]), a.cascade)
            if b: boxes.append((b[1], b[1] + b[3]))
        if not boxes: print(f"{ly['id']}: no face; keeping top_h {ly.get('top_h', a.th_max)}, src_y {ly.get('src_y', 260)}"); continue
        boxes.sort(); top, bot = boxes[len(boxes) // 2]
        head = (bot + a.chin) - (top - a.hair)                      # hairline .. chin
        th = min(a.th_max, a.band_top - a.margin - head)            # band height that leaves room for the head
        th = max(a.th_min, th - th % 10)
        sy = max(0, (bot + a.chin) + a.margin - (a.band_top - th))  # chin at band_top - margin
        fits = sy <= top - a.hair
        if not fits: sy = max(0, top - a.hair)                      # band at its minimum and still no room: hairline wins
        ly["top_h"] = int(th); ly["src_y"] = int(min(sy, 1920 - (1920 - th)))
        ev = by_window.get((a0, a1))
        if ev: ev["props"]["box"] = [0, 0, 1080, int(th)]
        print(f"{ly['id']}: face y {top}..{bot} -> top_h {th}, src_y {ly['src_y']}, chin at {th + bot + a.chin - ly['src_y']}" + ("" if fits else "  (head taller than the room: chin touches the band)"))
    # BEHIND cards with a footage shift: the head top lands `overlap` px inside the card's bottom edge, chin above the caption band
    sh["layouts"] = [l for l in sh["layouts"] if l["type"] != "shift"]
    for e in tl["events"]:
        if e["depth"] != "behind" or not e.get("shift_overlap"): continue
        a0, a1 = e["start_f"], e["end_f"]; tops = []; bots = []
        for n in (a0 + 5, (a0 + a1) // 2, a1 - 5):
            t_out = n / fps; seg = next((q for q in plan["segments"] if q["out_in"] <= t_out <= q["out_out"]), None)
            if not seg: continue
            b = face_box(a.source, seg["src_in"] + (t_out - seg["out_in"]), a.cascade)
            if not b: continue
            pz = seg["punch"]; hcrop = int(round(1920 / pz / 2) * 2); y0 = int((1920 - hcrop) * 0.18)
            tops.append((b[1] - y0) * pz - 150); bots.append((b[1] + b[3] - y0) * pz + 20)
        if not tops: print(f"{e['id']}: no face; no shift"); continue
        hair = int(min(tops)); chin = int(max(bots)); box_bottom = e["props"]["box"][1] + e["props"]["box"][3]
        dy = min(box_bottom - e["shift_overlap"] - hair, (a.band_top - a.margin) - chin); dy = max(0, int(dy))
        if dy > 0: sh["layouts"].append({"id": "sh_" + e["id"], "type": "shift", "out_f": [a0, a1], "dy": dy})
        print(f"{e['id']}: hair {hair}, chin {chin} (punched) -> shift {dy}: head top at {hair + dy}, chin at {chin + dy}, card bottom {box_bottom}")
    # FRONT cards over the speaker (no band): keep the box above the head top, inside the safe zone; shrink the box if it must
    for e in tl["events"]:
        if e["depth"] != "front" or e.get("layout") or e.get("fixed_box"): continue
        a0, a1 = e["start_f"], e["end_f"]; tops = []; bots = []
        for n in (a0 + 5, (a0 + a1) // 2, a1 - 5):
            t_out = n / fps; seg = next((q for q in plan["segments"] if q["out_in"] <= t_out <= q["out_out"]), None)
            if not seg: continue
            b = face_box(a.source, seg["src_in"] + (t_out - seg["out_in"]), a.cascade)
            if not b: continue
            pz = seg["punch"]; hcrop = int(round(1920 / pz / 2) * 2); y0 = int((1920 - hcrop) * 0.18)
            tops.append((b[1] - y0) * pz - 150)                      # hair top in the punched frame
            bots.append((b[1] + b[3] - y0) * pz + 30)                # chin + neck
        if not tops: print(f"{e['id']}: no face; box kept {e['props']['box']}"); continue
        head = int(min(tops)); chin = int(max(bots)); x, y, w, h = e["props"]["box"]; safe_min = 288; band_top = a.band_top
        if e.get("zone") == "top-edge": safe_min = 100                      # top-edge placement, logged by the validator
        above = head - 30 - safe_min; below = (band_top - 20) - (chin + 30)
        if h <= above: y_new, note = min(y, head - 30 - h), "above the head"
        elif h <= below: y_new, note = chin + 30, "below the chin (no room above)"          # a CTA card can sit below the chin
        else: h, y_new, note = max(90, max(above, below)), (safe_min if above >= below else chin + 30), "shrunk: no room above or below"
        e["props"]["box"] = [x, int(y_new), w, int(h)]
        print(f"{e['id']}: head top {head}, chin {chin} (punched) -> box {e['props']['box']} ({note})")
    json.dump(sh, open(a.shots, "w"), indent=1); json.dump(tl, open(a.timeline, "w"), indent=1)

if __name__ == "__main__":
    main()
