"""Shots and clips on disk.

    data/shots/<id>.json                     a shot: the still, the prompt, and the render settings
    output/clips/<shot>/<clip>.mp4 + .json   a rendered take and the exact prompt/settings that made it

`data/` and `output/` are git-ignored. A *shot* is what you edit; a *clip* is one render of it (take).
"""

import json
import os
import re
import shutil
import threading
import time

from . import workflows

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.environ.get("VIDEOFORGE_DATA") or os.path.join(ROOT, "data")
OUT = os.environ.get("VIDEOFORGE_OUT") or os.path.join(ROOT, "output")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")
DEFAULT_BACKEND = "i2v14b"
_lock = threading.Lock()


class StoreError(ValueError):
    pass


def _dir(*p):
    d = os.path.join(*p)
    os.makedirs(d, exist_ok=True)
    return d


def check_id(i):
    if not ID_RE.match(str(i or "")):
        raise StoreError("bad id %r" % (i,))
    return i


def slug(text, fallback="shot"):
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:40] or fallback


def clean_shot(s, existing=None):
    """Validate/normalise a shot dict (partial updates merge over `existing`). Raises StoreError."""
    s = {**(existing or {}), **(s or {})}
    out = {"id": check_id(s.get("id")), "title": str(s.get("title") or s["id"])[:80]}
    still = str(s.get("still") or "")
    if still and (not still.lower().endswith(IMAGE_EXT) or not os.path.isfile(still)):
        raise StoreError("still image not found: %s" % still)
    out["still"] = still
    out["prompt"] = str(s.get("prompt") or "").strip()[:4000]
    out["negative"] = str(s.get("negative") or "").strip()[:4000]
    be = s.get("backend") or DEFAULT_BACKEND
    if be not in workflows.BACKENDS:
        raise StoreError("unknown backend %r (have: %s)" % (be, ", ".join(workflows.BACKENDS)))
    out["backend"] = be
    orientation = s.get("orientation") or "landscape"      # a shot saved before orientation existed reads as landscape
    if orientation not in workflows.ORIENTATIONS:
        raise StoreError("unknown orientation %r (have: %s)" % (orientation, ", ".join(workflows.ORIENTATIONS)))
    out["orientation"] = orientation
    try:
        out["seconds"] = max(1.0, min(8.0, float(s.get("seconds") or 3)))
        seed = s.get("seed")
        out["seed"] = None if seed in (None, "") else int(seed) % (2 ** 31)
    except (TypeError, ValueError):
        raise StoreError("seconds and seed must be numbers")
    out["notes"] = str(s.get("notes") or "")[:2000]
    try:
        out["created"] = int(s.get("created") or time.time())
    except (TypeError, ValueError):
        raise StoreError("created must be a number")
    return out


def _shot_path(sid):
    return os.path.join(_dir(DATA, "shots"), check_id(sid) + ".json")


def list_shots():
    d = _dir(DATA, "shots")
    out = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            try:
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    s = json.load(fh)
                s.setdefault("orientation", "landscape")      # a shot saved before orientation existed
                out.append(s)
            except (OSError, ValueError):
                continue
    return sorted(out, key=lambda s: s.get("created", 0))


def get_shot(sid):
    try:
        with open(_shot_path(sid), encoding="utf-8") as fh:
            s = json.load(fh)
    except OSError:
        return None
    s.setdefault("orientation", "landscape")      # a shot saved before orientation existed
    return s


def save_shot(s, create=False):
    if s is not None and not isinstance(s, dict):
        raise StoreError("shot must be a JSON object")
    sid = (s or {}).get("id")
    cur = None if create else get_shot(sid)
    if not create and cur is None:
        raise StoreError("unknown shot")
    out = clean_shot(s, cur)
    with _lock:
        tmp = _shot_path(out["id"]) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2)
        os.replace(tmp, _shot_path(out["id"]))
    return out


def new_shot(title, still="", prompt=""):
    base = slug(title)
    sid, n = base, 2
    while get_shot(sid):
        sid, n = "%s-%d" % (base, n), n + 1
    return save_shot({"id": sid, "title": title or sid, "still": still, "prompt": prompt}, create=True)


def delete_shot(sid, with_clips=False):
    with _lock:
        p = _shot_path(sid)
        if os.path.isfile(p):
            os.remove(p)
    if with_clips:
        shutil.rmtree(os.path.join(OUT, "clips", check_id(sid)), ignore_errors=True)


# clips ------------------------------------------------------------------------------------------

def clips_dir(sid):
    return os.path.join(OUT, "clips", check_id(sid))


def clip_path(sid, cid):
    return os.path.join(clips_dir(sid), check_id(cid) + ".mp4")


def list_clips(sid):
    d = clips_dir(sid)
    out = []
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.endswith(".mp4"):
            continue
        cid = f[:-4]
        meta = {}
        try:
            with open(os.path.join(d, cid + ".json"), encoding="utf-8") as fh:
                meta = json.load(fh)
        except (OSError, ValueError):
            pass
        out.append({**meta, "id": cid, "bytes": os.path.getsize(os.path.join(d, f)), "mtime": int(os.path.getmtime(os.path.join(d, f)))})
    return sorted(out, key=lambda c: -c["mtime"])


def save_clip(sid, cid, meta):
    with open(os.path.join(_dir(clips_dir(sid)), check_id(cid) + ".json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)


def delete_clip(sid, cid):
    n = 0
    for p in (clip_path(sid, cid), os.path.join(clips_dir(sid), check_id(cid) + ".json")):
        if os.path.isfile(p):
            os.remove(p)
            n += 1
    return n > 0


# first run -----------------------------------------------------------------------------------------

# The other Forge repos are looked for beside this one; STORYFORGE_OUT and SCENEFORGE_EXPORTS (server/app.py) override that.
SIBLINGS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
STILLS = os.path.join(SIBLINGS, "storyforge", "StoryImages", "enough", "goat", "")
STYLE = "painterly watercolor storybook illustration, soft brush texture, gentle camera, smooth natural motion"
SEED_SHOTS = [
    ("torch", "Torch lighting", "break_torch", "the peasant goat lifts a torch and it catches fire, the flame flickers and firelight dances across the face, "
     "determined expression, slight head movement, embers drift upward. " + STYLE),
    ("whip", "Whip crack", "d02_blow", "the pig overseer cracks a long whip overhead, the whip lashes through the air, the goat flinches and cowers, "
     "dust kicks up from the quarry. " + STYLE),
    ("doorway", "Doorway, bell rings", "d01_bell", "the peasant goat stands in the doorway as a bell rings, looks up toward the bell tower, soft breeze moves "
     "the clothing, dust motes float in the morning light, subtle movement. " + STYLE),
]


def seed_first_run():
    """On an empty install: the three BD-01 test shots, and the 14B whip take already rendered (with its real prompt)."""
    if list_shots():
        return
    for sid, title, still, prompt in SEED_SHOTS:
        path = STILLS + still + ".png"
        save_shot({"id": sid, "title": title, "still": path if os.path.isfile(path) else "", "prompt": prompt,
                   "seed": 7, "seconds": 3, "backend": DEFAULT_BACKEND}, create=True)
    legacy = os.path.join(OUT, "tests", "i2v14b_whip.mp4")
    shot = get_shot("whip")
    if os.path.isfile(legacy) and shot:
        cid = "i2v14b-s7-legacy"
        os.makedirs(clips_dir("whip"), exist_ok=True)
        shutil.copy2(legacy, clip_path("whip", cid))
        save_clip("whip", cid, {"shot": "whip", "backend": "i2v14b", "seed": 7, "seconds": 3, "prompt": shot["prompt"],
                                "negative": workflows.NEGATIVE, "still": shot["still"], "render_s": 841, "note": "first 14B test"})
