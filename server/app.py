"""VideoForge -- Flask backend (STUB).

Text/image-to-video with Wan 2.1: segment chaining, motion-overlap continuation, ffmpeg stitching.

This is a scaffold in the house style (compare adforge/scriptforge/characterforge): a thin Flask app that
serves the static web UI in web/, a health route, a config route describing the planned contract, and the
backlog from Docs/BACKLOG.md. The planned /api/* routes return 501 until they are built. Binds 127.0.0.1 only
and is embedded as an <iframe> in the agent-manager dashboard (Forges group).
"""

import os
import re

from flask import Flask, jsonify, send_from_directory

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
    return jsonify({"ok": True, "app": "videoforge", "stub": True})


@app.route("/api/videoforge/config")
def config():
    return jsonify({**INFO, "url": os.environ.get("VIDEOFORGE_URL", "http://localhost:%d" % PORT), "stub": True})


@app.route("/api/backlog")
def backlog():
    return jsonify(read_backlog())


def _not_built(*_a, **_k):
    return jsonify({"error": "not built yet", "app": "videoforge", "see": "Docs/PRODUCT_SPEC.md"}), 501


app.add_url_rule("/api/clip", endpoint="r0", view_func=_not_built, methods=["POST"])
app.add_url_rule("/api/sequence", endpoint="r1", view_func=_not_built, methods=["POST"])
app.add_url_rule("/api/job/<job_id>", endpoint="r2", view_func=_not_built, methods=["GET"])

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=PORT, threaded=True)
