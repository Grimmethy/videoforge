"""VideoForge -- Flask backend.

Text/image-to-video with Wan 2.1: segment chaining, motion-overlap continuation, ffmpeg stitching.

This is a scaffold in the house style (compare adforge/scriptforge/characterforge): a thin Flask app that
serves the static web UI in web/, a health route, a config route describing the planned contract, and the
backlog from Docs/BACKLOG.md. The planned /api/* routes return 501 until they are built. Binds 127.0.0.1 only
and is embedded as an <iframe> in the agent-manager dashboard (Forges group).
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, send_file, send_from_directory  # noqa: E402

from core import comfy, workflows  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
WEB_DIR = os.path.join(ROOT, "web")
BACKLOG = os.path.join(ROOT, "Docs", "BACKLOG.md")
PORT = int(os.environ.get("VIDEOFORGE_PORT", "7438"))
OUT = os.environ.get("VIDEOFORGE_OUT") or os.path.join(ROOT, "output")
FINDINGS = os.path.join(ROOT, "Docs", "TEST_CLIPS.md")
STORYFORGE_STILLS = (os.environ.get("STORYFORGE_URL") or "http://localhost:7437").rstrip("/") + "/api/stories/enough/shots/goat/%s/image"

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
        {
            "method": "POST",
            "path": "/api/clip",
            "desc": "still or prompt -> short video clip (returns {job_id})"
        },
        {
            "method": "POST",
            "path": "/api/sequence",
            "desc": "chain segments with motion-overlap continuation"
        },
        {
            "method": "GET",
            "path": "/api/job/<id>",
            "desc": "poll a render job"
        }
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


CLIP_RE = re.compile(r"^([a-z0-9]+)_([a-z0-9_]+)\.mp4$")
STILL_OF = {"torch": "break_torch", "whip": "d02_blow", "doorway": "d01_bell"}


@app.route("/api/clips")
def clips():
    """Test clips under output/tests as {name, still_url, takes:[{backend, label, url, bytes}]}, plus the findings text."""
    d = os.path.join(OUT, "tests")
    by_name = {}
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        m = CLIP_RE.match(f)
        if m and m.group(1) in workflows.BACKENDS:
            be, name = m.groups()
            by_name.setdefault(name, []).append({"backend": be, "label": workflows.BACKENDS[be]["label"], "file": f,
                                                 "url": "/api/clips/" + f, "bytes": os.path.getsize(os.path.join(d, f)),
                                                 "mtime": int(os.path.getmtime(os.path.join(d, f)))})
    findings = ""
    if os.path.isfile(FINDINGS):
        with open(FINDINGS, encoding="utf-8") as fh:
            findings = fh.read()
    newest = lambda t: max(x["mtime"] for x in t)   # noqa: E731  clips with the most recent render come first
    return jsonify({"clips": [{"name": n, "still": STORYFORGE_STILLS % STILL_OF[n] if n in STILL_OF else "", "takes": t, "newest": newest(t)}
                              for n, t in sorted(by_name.items(), key=lambda kv: -newest(kv[1]))],
                    "backends": {k: v["label"] for k, v in workflows.BACKENDS.items()},
                    "comfy_up": comfy.up(), "findings": findings})


@app.route("/api/clips/<name>", methods=["DELETE"])
def clip_delete(name):
    """Delete one test clip (only files this page lists: output/tests/<backend>_<name>.mp4)."""
    m = CLIP_RE.match(name)
    p = os.path.join(OUT, "tests", name)
    if not m or m.group(1) not in workflows.BACKENDS or not os.path.isfile(p):
        return jsonify({"error": "not found"}), 404
    os.remove(p)
    return jsonify({"deleted": name})


@app.route("/api/clips/<name>")
def clip_file(name):
    p = os.path.join(OUT, "tests", name)
    if not CLIP_RE.match(name) or not os.path.isfile(p):
        return jsonify({"error": "not found"}), 404
    return send_file(p, mimetype="video/mp4", conditional=True)


def _not_built(*_a, **_k):
    return jsonify({"error": "not built yet", "app": "videoforge", "see": "Docs/PRODUCT_SPEC.md"}), 501


app.add_url_rule("/api/clip", endpoint="r0", view_func=_not_built, methods=["POST"])
app.add_url_rule("/api/sequence", endpoint="r1", view_func=_not_built, methods=["POST"])
app.add_url_rule("/api/job/<job_id>", endpoint="r2", view_func=_not_built, methods=["GET"])

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=PORT, threaded=True)
