"""Forge GPU session client (protocol: agent-manager-gpu-broker Docs/GPU_FAMILY_PROTOCOL.md).

VideoForge talks to ComfyUI directly, so it must hold a Forge GPU session first: the GPU broker (GPU_BROKER_URL, the standalone
agent-manager-gpu-broker service) or, while that variable is unset, PromptForge's in-process session (PROMPTFORGE_URL, HTTP only) evicts the
Agent Manager pipeline's model and brings ComfyUI up. Heartbeat while a clip renders; release when the queue has stayed empty for a while (that
stops ComfyUI and gives the card back to the pipeline; render.py decides when).
"""

import json
import os
import urllib.request

# The broker variable wins, then the old one, then PromptForge's own default, so nothing changes while GPU_BROKER_URL is unset.
PF_URL = (os.environ.get("GPU_BROKER_URL") or os.environ.get("PROMPTFORGE_URL") or "http://localhost:7430").rstrip("/")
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
        raise GpuError(msg or "the Forge GPU broker returned HTTP %d" % e.code)
    except Exception as e:
        raise GpuError("the Forge GPU broker is not reachable at %s: %s" % (PF_URL, e))


def acquire():
    """Take the GPU for the Forge family; blocks until the pipeline's model is gone and ComfyUI is up."""
    return _post("/api/gpu/acquire", {"owner": OWNER})


def heartbeat():
    return _post("/api/gpu/heartbeat", {"owner": OWNER}, timeout=15)


def release():
    return _post("/api/gpu/release", {}, timeout=60)
