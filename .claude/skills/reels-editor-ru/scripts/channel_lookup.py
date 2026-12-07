#!/usr/bin/env python3
"""When the speaker names a person: did your own channel interview them? If yes, the interview is the B-roll.

Usage: channel_lookup.py "First Last"                   -> JSON list of matching channel videos (title, url, duration)
       channel_lookup.py --clip URL START END out.mp4   -> download only that section (seconds) for a cutaway
       channel_lookup.py --list                         -> refresh the cached channel listing (~1 min)
The channel comes from CHANNEL_URL in the environment, or "channel_url" in the project's preferences.json.
The listing (all video titles) is cached at ~/.cache/reels-editor/channel_videos.json for a day.
A podcast clip is horizontal: that is the one allowed case for a horizontal cutaway (there is no vertical version and
the person must be shown); render.py puts it over a blurred copy of itself ("fit": "blur").
"""
import sys, json, os, subprocess, time, re

def _pref_channel():
    for f in ("preferences.json", "../preferences.json", "../../preferences.json"):
        try: return (json.load(open(f)).get("channel_url") or "").strip()
        except Exception: pass
    return ""

CHANNEL = os.environ.get("CHANNEL_URL") or _pref_channel()
CACHE = os.path.expanduser("~/.cache/reels-editor/channel_videos.json")

def listing(force=False):
    if not CHANNEL:
        raise SystemExit("no channel set: put \"channel_url\" in preferences.json or set CHANNEL_URL")
    if not force and os.path.exists(CACHE) and time.time() - os.path.getmtime(CACHE) < 86400:
        return json.load(open(CACHE))
    r = subprocess.run(["yt-dlp", "--flat-playlist", "-J", CHANNEL], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("yt-dlp failed: " + r.stderr[-500:])
    data = json.loads(r.stdout)
    vids = [{"title": e.get("title"), "url": e.get("url") or f"https://www.youtube.com/watch?v={e.get('id')}", "duration": e.get("duration"), "id": e.get("id")} for e in data.get("entries", []) if e]
    os.makedirs(os.path.dirname(CACHE), exist_ok=True); json.dump(vids, open(CACHE, "w"), indent=0)
    return vids

def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__); return
    if a[0] == "--list":
        v = listing(True); print(f"{len(v)} videos cached"); return
    if a[0] == "--clip":
        url, start, end, out = a[1:5]
        r = subprocess.run(["yt-dlp", "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b", "--download-sections", f"*{start}-{end}", "--force-keyframes-at-cuts", "-o", out, url], capture_output=True, text=True)
        print(r.stdout[-300:] if not r.returncode else "FAILED " + r.stderr[-500:]); return
    name = " ".join(a); toks = [t for t in re.split(r"[\W_]+", name.lower()) if len(t) > 1]
    vids = listing()
    hits = [v for v in vids if v["title"] and all(t in v["title"].lower() for t in toks)]
    if not hits:   # fall back to the last name alone
        hits = [v for v in vids if v["title"] and toks and toks[-1] in v["title"].lower()]
    print(json.dumps({"query": name, "matches": hits[:10], "searched": len(vids)}, indent=1))

if __name__ == "__main__":
    main()
