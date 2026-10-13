"""Minimal ComfyUI HTTP client: upload a still, queue an API-format graph, wait, fetch the video."""

import json
import mimetypes
import os
import time
import urllib.parse
import urllib.request
import uuid

COMFY_URL = (os.environ.get("COMFY_URL") or "http://127.0.0.1:8188").rstrip("/")


class ComfyError(RuntimeError):
    pass


def _req(path, data=None, headers=None, timeout=60):
    req = urllib.request.Request(COMFY_URL + path, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def up():
    try:
        _req("/system_stats", timeout=3)
        return True
    except Exception:
        return False


def upload_image(path):
    """Copy `path` into ComfyUI's input folder; returns the name LoadImage should use."""
    name = "vf_%s_%s" % (uuid.uuid4().hex[:6], os.path.basename(path))
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as fh:
        body = fh.read()
    head = ('--%s\r\nContent-Disposition: form-data; name="image"; filename="%s"\r\nContent-Type: %s\r\n\r\n'
            % (boundary, name, ctype)).encode()
    tail = ('\r\n--%s\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n--%s--\r\n' % (boundary, boundary)).encode()
    out = json.loads(_req("/upload/image", head + body + tail, {"Content-Type": "multipart/form-data; boundary=" + boundary}))
    return out["name"]


def queue(graph):
    try:
        out = json.loads(_req("/prompt", json.dumps({"prompt": graph, "client_id": "videoforge"}).encode(),
                              {"Content-Type": "application/json"}))
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:800]
        raise ComfyError("ComfyUI rejected the graph: " + detail)
    return out["prompt_id"]


def wait(pid, timeout_s=3600, on_tick=None):
    """History entry for `pid` once it finishes; raises ComfyError on failure or timeout."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        h = json.loads(_req("/history/" + pid)).get(pid)
        if h:
            st = h.get("status") or {}
            if st.get("status_str") == "error":
                msgs = [m for m in st.get("messages", []) if m and m[0] == "execution_error"]
                raise ComfyError((msgs[-1][1].get("exception_message") if msgs else "execution error") or "execution error")
            if st.get("completed") or h.get("outputs"):
                return h
        if on_tick:
            on_tick(time.time() - t0)
        time.sleep(3)
    raise ComfyError("timed out waiting for ComfyUI")


def fetch_output(history, dest):
    """Save the first video/animated output of a finished job to `dest`; returns dest."""
    for node in history.get("outputs", {}).values():
        for key in ("videos", "images", "gifs"):
            for f in node.get(key) or []:
                q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
                os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
                with open(dest, "wb") as out:
                    out.write(_req("/view?" + q, timeout=300))
                return dest
    raise ComfyError("the job produced no video")
