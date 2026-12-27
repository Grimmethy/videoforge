"""VideoForge -- Flask backend.

Text/image-to-video with Wan 2.1: segment chaining, motion-overlap continuation, ffmpeg stitching.

This is a scaffold in the house style (compare adforge/scriptforge/characterforge): a thin Flask app that
serves the static web UI in web/, a health route, a config route describing the planned contract, and the
backlog from Docs/BACKLOG.md. The planned /api/* routes return 501 until they are built. Binds 127.0.0.1 only
and is embedded as an <iframe> in the agent-manager dashboard (Forges group).
"""

import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, request, send_file, send_from_directory  # noqa: E402

from core import comfy, gpu, render, store, workflows  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
WEB_DIR = os.path.join(ROOT, "web")
BACKLOG = os.path.join(ROOT, "Docs", "BACKLOG.md")
PORT = int(os.environ.get("VIDEOFORGE_PORT", "7438"))

INFO = {
    "tagline": "Text/image-to-video with Wan 2.1: segment chaining, motion-overlap continuation, ffmpeg stitching",
    "role": "Text-to-video and image-to-video (Wan 2.1 1.3B / VACE family, like vincent-van-goat): segment chaining, motion-overlap continuation, ffmpeg stitching. Animates stills or generates clips for hero shots, spliced into CutForge timelines. Separate from PromptForge because the video path shares almost nothing with the still path and has very different render-time and VRAM behaviour.",
    "phase": "Phase 5 (AdForge roadmap)",
    "port": 7438,
    "consumes": "ComfyUI with video nodes on :8188 (via the GPU lease); PromptForge stills; vincent-van-goat workflows as the template",
    "consumed_by": "CutForge (hero shots), StoryForge (animate a shot or sequence)",
    "deps": [
        "ComfyUI with Wan video nodes installed",
        "About 14 GB of Wan 2.1 weights downloaded",
        "GPU lease + an 'ad render mode' that pauses the Agent Manager pipeline"
    ],
    "risks": [
        "GPU contention: a video render stacks on ComfyUI plus the resident 27B and the pipeline on one RTX 3090.",
        "Weights licensing must be verified before commercial use.",
        "Long render times make this the last phase; the CutForge motion montage ships first with zero new models."
    ],
    "routes": [
        {"method": "GET|POST", "path": "/api/shots", "desc": "list / create shots (still + prompt + settings)"},
        {"method": "GET|PUT|DELETE", "path": "/api/shots/<id>", "desc": "read (with takes) / edit / delete a shot (?clips=1 also deletes its takes)"},
        {"method": "POST", "path": "/api/shots/<id>/render", "desc": "queue a clip with the editor's current values -> {job_id}; takes the Forge GPU session"},
        {"method": "GET", "path": "/api/jobs?shot=", "desc": "render jobs and their progress"},
        {"method": "GET|DELETE", "path": "/api/shots/<id>/clips/<clip>", "desc": "stream / delete one take (its sidecar keeps the prompt used)"},
        {"method": "GET", "path": "/api/stills", "desc": "pictures to start from: StoryForge shots + SceneForge exports"},
        {"method": "GET", "path": "/api/gpu", "desc": "who holds the GPU (via PromptForge's GPU broker)"}
    ]
}

app = Flask(__name__, static_folder=None)


@app.after_request
def _no_frame_block(resp):
    # embedded as an <iframe> in the agent-manager dashboard
    resp.headers.pop("X-Frame-Options", None)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def read_backlog():
    out, section = [], None
    if not os.path.exists(BACKLOG):
        return out
    with open(BACKLOG, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("## "):
                section = {"section": line[3:].strip(), "items": []}
                out.append(section)
            m = re.match(r"\s*- \[( |x)\] (.*)", line)
            if m and section is not None:
                section["items"].append({"done": m.group(1) == "x", "text": m.group(2).strip()})
    return out


@app.route("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.route("/<path:path>")
def static_files(path):
    if path.startswith("api/"):
        return jsonify({"error": "not found"}), 404
    if os.path.isfile(os.path.join(WEB_DIR, path)):
        return send_from_directory(WEB_DIR, path)
    return send_from_directory(WEB_DIR, "index.html")


@app.route("/api/health")
def health():
    return jsonify({"ok": True, "app": "videoforge", "stub": False})


@app.route("/api/videoforge/config")
def config():
    return jsonify({**INFO, "url": os.environ.get("VIDEOFORGE_URL", "http://localhost:%d" % PORT), "stub": False})


@app.route("/api/backlog")
def backlog():
    return jsonify(read_backlog())


# shots, clips, renders -------------------------------------------------------------------------------

STORYFORGE_URL = (os.environ.get("STORYFORGE_URL") or "http://localhost:7437").rstrip("/")
SCENEFORGE_EXPORTS = os.environ.get("SCENEFORGE_EXPORTS") or os.path.join(store.SIBLINGS, "sceneforge", "data", "exports")
STILL_ROOTS = [os.path.realpath(p) for p in (
    os.environ.get("STORYFORGE_OUT") or os.path.join(store.SIBLINGS, "storyforge", "StoryImages"), SCENEFORGE_EXPORTS,
    os.path.join(store.DATA, "stills"))]
store.seed_first_run()


@app.errorhandler(store.StoreError)
def _store_error(e):
    return jsonify({"error": str(e)}), 400


@app.errorhandler(render.RenderError)
def _render_error(e):
    return jsonify({"error": str(e)}), 400


def _json_object():
    """The request body as a dict. An empty or unparseable body reads as {}; a JSON value that is not an object is a 400."""
    b = request.get_json(silent=True)
    if b is None:
        return {}
    if not isinstance(b, dict):
        raise store.StoreError("request body must be a JSON object")
    return b


def _under_roots(path):
    rp = os.path.realpath(path)
    return any(rp == r or rp.startswith(r + os.sep) for r in STILL_ROOTS)


@app.route("/api/gpu")
def gpu_state():
    """Who holds the GPU right now (PromptForge is the Forge family's GPU broker)."""
    try:
        import json
        import urllib.request
        with urllib.request.urlopen(gpu.PF_URL + "/api/gpu/status", timeout=5) as r:
            st = json.loads(r.read())
        return jsonify({"reachable": True, "forge_session": st["active"], "comfy_up": st["comfy_up"],
                        "pipeline_model": [m["name"] for m in st["ollama_resident"]], "gpu_free_mb": (st.get("gpu") or {}).get("free_mb")})
    except Exception as e:
        return jsonify({"reachable": False, "error": str(e)})


@app.route("/api/options")
def options():
    return jsonify({"backends": {k: {"label": v["label"], "width": v["width"], "height": v["height"], "fps": v["fps"], "steps": v["steps"],
                                     "sizes": {o: list(workflows.size_for(k, o)) for o in workflows.ORIENTATIONS}}
                                 for k, v in workflows.BACKENDS.items()},
                    "default_backend": store.DEFAULT_BACKEND, "orientations": list(workflows.ORIENTATIONS), "default_orientation": "landscape",
                    "negative": workflows.NEGATIVE})


@app.route("/api/shots", methods=["GET", "POST"])
def shots():
    if request.method == "GET":
        return jsonify([{**s, "clips": len(store.list_clips(s["id"]))} for s in store.list_shots()])
    b = _json_object()
    return jsonify(store.new_shot(str(b.get("title") or "New shot"), str(b.get("still") or ""), str(b.get("prompt") or "")))


@app.route("/api/shots/<sid>", methods=["GET", "PUT", "DELETE"])
def shot(sid):
    if request.method == "DELETE":
        store.delete_shot(sid, with_clips=request.args.get("clips") == "1")
        return jsonify({"ok": True})
    if request.method == "PUT":
        return jsonify(store.save_shot({**_json_object(), "id": sid}))
    s = store.get_shot(sid)
    return (jsonify({**s, "clips": store.list_clips(sid)}), 200) if s else (jsonify({"error": "not found"}), 404)


@app.route("/api/shots/<sid>/still")
def shot_still(sid):
    s = store.get_shot(sid)
    if not s or not s["still"] or not os.path.isfile(s["still"]):
        return jsonify({"error": "no still"}), 404
    return send_file(s["still"])


@app.route("/api/shots/<sid>/render", methods=["POST"])
def shot_render(sid):
    return jsonify({"job_id": render.submit(sid, _json_object())})


@app.route("/api/jobs")
def jobs():
    return jsonify(render.jobs_for(request.args.get("shot")))


@app.route("/api/jobs/<jid>")
def job_get(jid):
    j = render.job(jid)
    return (jsonify(j), 200) if j else (jsonify({"error": "unknown job"}), 404)


@app.route("/api/shots/<sid>/clips/<cid>", methods=["GET", "DELETE"])
def clip(sid, cid):
    if not (store.ID_RE.match(sid) and store.ID_RE.match(cid)):
        return jsonify({"error": "not found"}), 404
    if request.method == "DELETE":
        return (jsonify({"deleted": cid}), 200) if store.delete_clip(sid, cid) else (jsonify({"error": "not found"}), 404)
    p = store.clip_path(sid, cid)
    if not os.path.isfile(p):
        return jsonify({"error": "not found"}), 404
    return send_file(p, mimetype="video/mp4", conditional=True)


ID_SHAPE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")     # the shape of a StoryForge story id and cast name


def _storyforge_json(path):
    """GET a StoryForge API path and parse the JSON: the one place VideoForge talks to StoryForge."""
    with urllib.request.urlopen(STORYFORGE_URL + path, timeout=10) as r:
        return json.loads(r.read())


@app.route("/api/story-sources")
def story_sources():
    """StoryForge's stories as [{id, title, casts}] for the still picker; [] when StoryForge cannot be reached."""
    try:
        return jsonify([{"id": s["id"], "title": s.get("title") or s["id"], "casts": list(s.get("casts") or [])}
                        for s in _storyforge_json("/api/stories")])
    except Exception as e:
        app.logger.warning("StoryForge stories unavailable (%s): %s", e.__class__.__name__, e)
        return jsonify([])


@app.route("/api/stills")
def stills():
    """Pictures a shot can start from: a StoryForge story's rendered shots (?story=<id>&cast=<cast>; by default the first story StoryForge
    lists and that story's first cast) and SceneForge's exported scenes."""
    story, cast = request.args.get("story") or "", request.args.get("cast") or ""
    for what, val in (("story", story), ("cast", cast)):
        if val and not ID_SHAPE.match(val):
            return jsonify({"error": "%s must be 1 to 64 letters, digits, - or _" % what}), 400
    out = []
    try:
        if not story or not cast:
            stories = _storyforge_json("/api/stories")
            story = story or (stories[0]["id"] if stories else "")
            cast = cast or next(((s.get("casts") or [""])[0] for s in stories if s.get("id") == story), "")
            if story and not cast:
                app.logger.warning("StoryForge has no story %r with a cast", story)
        if story and cast:
            tl = _storyforge_json("/api/stories/%s/timeline?cast=%s" % (urllib.parse.quote(story, safe=""), urllib.parse.quote(cast, safe="")))
            out += [{"source": "StoryForge", "name": x["id"], "path": x["image"], "story": story, "cast": cast} for x in tl.get("shots", [])]
    except Exception as e:
        app.logger.warning("StoryForge stills unavailable (%s): %s", e.__class__.__name__, e)   # still answer with SceneForge's
    if os.path.isdir(SCENEFORGE_EXPORTS):
        out += [{"source": "SceneForge", "name": f[:-4], "path": os.path.join(SCENEFORGE_EXPORTS, f)}
                for f in sorted(os.listdir(SCENEFORGE_EXPORTS)) if f.lower().endswith(".png")]
    return jsonify(out)


@app.route("/api/stills/file")
def still_file():
    p = request.args.get("path") or ""
    if not p.lower().endswith(store.IMAGE_EXT) or not os.path.isfile(p) or not _under_roots(p):
        return jsonify({"error": "not found"}), 404
    return send_file(p)


def _not_built(*_a, **_k):
    return jsonify({"error": "not built yet", "app": "videoforge", "see": "Docs/PRODUCT_SPEC.md"}), 501


app.add_url_rule("/api/clip", endpoint="r0", view_func=_not_built, methods=["POST"])
app.add_url_rule("/api/sequence", endpoint="r1", view_func=_not_built, methods=["POST"])

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=PORT, threaded=True)
