"""Forge GPU session client (protocol: promptforge Docs/GPU_FAMILY_PROTOCOL.md).

VideoForge talks to ComfyUI directly, so it must hold a Forge GPU session first: PromptForge (the family's
GPU broker, HTTP only) evicts the Agent Manager pipeline's model and brings ComfyUI up. Heartbeat while a
clip renders; release when the batch is done (that stops ComfyUI and gives the card back to the pipeline).
"""

import json
import os
import urllib.request

PF_URL = (os.environ.get("PROMPTFORGE_URL") or "http://localhost:7430").rstrip("/")
OWNER = "videoforge"


class GpuError(RuntimeError):
    pass


def _post(path, body=None, timeout=300):
    req = urllib.request.Request(PF_URL + path, data=json.dumps(body or {}).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error")
        except Exception:
            msg = None
        raise GpuError(msg or "PromptForge returned HTTP %d" % e.code)
    except Exception as e:
        raise GpuError("PromptForge (the Forge GPU broker) is not reachable at %s: %s" % (PF_URL, e))


def acquire():
    """Take the GPU for the Forge family; blocks until the pipeline's model is gone and ComfyUI is up."""
    return _post("/api/gpu/acquire", {"owner": OWNER})


def heartbeat():
    return _post("/api/gpu/heartbeat", {"owner": OWNER}, timeout=15)


def release():
    return _post("/api/gpu/release", {}, timeout=60)
