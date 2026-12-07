"""Component registry: one entry per graphic component the editor may place in timeline.json.
`props` are required (name -> type or tuple of types); `optional` may be given; `external` names the prop that points at an
outside asset (then source_url + licence are required). A component without an HTML template in v2/components/ validates but
does not build (build_events.py says which)."""
NUM = (int, float)
BOX = list  # [x, y, w, h] in pixels, checked separately
COMPONENTS = {
    "card.text":       {"props": {"text": str, "box": BOX}, "optional": {"opacity": NUM, "blur_px": NUM, "motion": str, "exit_ms": int, "font_px": int, "align": str}, "external": None},
    "card.screenshot": {"props": {"file": str, "box": BOX}, "optional": {"opacity": NUM, "blur_px": NUM, "motion": str, "exit_ms": int, "fit": str, "focus": list, "zoom": list, "annotations": list, "bg": str, "image_size": list, "inset": list, "clip_zoom": bool, "shadow": bool, "radius": int}, "external": "file"},
    "card.highlight":  {"props": {"file": str, "box": BOX, "phrase": str, "bbox": list}, "optional": {"opacity": NUM, "motion": str, "exit_ms": int, "sweep_ms": int}, "external": "file"},
    "name.card":       {"props": {"name": str, "role": str, "box": BOX}, "optional": {"photo": str, "motion": str, "exit_ms": int}, "external": "photo"},
    "chapter":         {"props": {"n": int, "text": str, "box": BOX}, "optional": {"motion": str, "exit_ms": int}, "external": None},
    "counter":         {"props": {"from": NUM, "to": NUM, "display": str, "box": BOX}, "optional": {"unit": str, "count_ms": int, "exit_ms": int, "font_px": int}, "external": None},
    "video.card":      {"props": {"file": str, "box": BOX}, "optional": {"in_s": NUM, "crop": list, "fit": str, "shadow": bool, "radius": int, "bg": str, "zoom": NUM, "exit_ms": int}, "external": "file"},
    "notes.card":      {"props": {"text": str, "box": BOX}, "optional": {"highlight": str, "font_px": int, "type_from_ms": int, "type_to_ms": int, "highlight_at_ms": int, "signature": str, "exit_ms": int}, "external": None},
    "key.card":        {"props": {"text": str, "reveal": str, "box": BOX}, "optional": {"exit_ms": int, "sub": str, "colors": list, "font_px": int, "step_ms": int, "letter_ms": int, "break": str, "align": str, "font": str}, "external": None},
    "stat.icons":      {"props": {"n": int, "of": int, "box": BOX}, "optional": {"color": str, "step_ms": int, "t_ms": int, "exit_ms": int}, "external": None},
}
DEPTHS = ("behind", "top", "front")
MOTIONS = ("slide-left", "slide-right", "slide-down", "fade", "pop", "none")
LAYOUTS = ("top-third",)  # event-level layout flag: a full-width band at the top, exempt from the safe-zone x/y_min rule
REVEALS = ("typewriter", "letter-spacing", "glitch", "none")
