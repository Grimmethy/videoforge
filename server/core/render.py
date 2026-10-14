"""Render queue: one clip at a time, through a Forge GPU session (see gpu.py)."""

import os
import queue
import random
import threading
import time
import uuid

from . import comfy, gpu, store, workflows

_jobs = {}
_q = queue.Queue()
_worker = None
_lock = threading.Lock()


class RenderError(ValueError):
    pass


def resolve(shot_id, overrides=None):
    """The exact parameters a render will use: the saved shot with the editor's unsaved values on top."""
    shot = store.get_shot(shot_id)
    if not shot:
        raise RenderError("unknown shot")
    p = store.clean_shot({k: v for k, v in (overrides or {}).items() if k in ("prompt", "negative", "backend", "seconds", "seed", "still")}, shot)
    if not p["still"]:
        raise RenderError("this shot has no still image yet")
    if not p["prompt"]:
        raise RenderError("write a prompt first")
    return p


def submit(shot_id, overrides=None):
    p = resolve(shot_id, overrides)
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "shot": shot_id, "status": "queued", "step": "waiting in the queue", "params": p, "error": None,
           "queued": int(time.time()), "started": None, "elapsed_s": 0, "clip": None}
    with _lock:
        _jobs[jid] = job
        _start_worker()
    _q.put(jid)
    return jid


def _start_worker():
    global _worker
    if _worker is None or not _worker.is_alive():
        _worker = threading.Thread(target=_loop, daemon=True, name="videoforge-render")
        _worker.start()


def _loop():
    while True:
        try:
            jid = _q.get(timeout=5)
        except queue.Empty:
            return
        try:
            _run(_jobs[jid])
        except Exception as e:   # noqa: BLE001 -- any failure is recorded on the job, the queue keeps going
            _jobs[jid].update(status="error", error=str(e) or e.__class__.__name__, step="failed")


def _run(job):
    p = job["params"]
    job.update(status="running", started=int(time.time()), step="taking the GPU (the pipeline's model is cleared first)…")
    t0 = time.time()
    seed = p["seed"] if p["seed"] is not None else random.randint(0, 2 ** 31 - 1)
    gpu.acquire()
    job["step"] = "uploading the still…"
    img = comfy.upload_image(p["still"])
    graph = workflows.build(p["backend"], img, p["prompt"], seconds=p["seconds"], seed=seed,
                            negative=p["negative"] or workflows.NEGATIVE, prefix="videoforge/%s" % job["shot"])
    pid = comfy.queue(graph)
    job["step"] = "rendering (%s)…" % workflows.BACKENDS[p["backend"]]["label"]
    last_beat = [0.0]

    def tick(t):
        job["elapsed_s"] = int(time.time() - t0)
        if t - last_beat[0] >= 30:
            last_beat[0] = t
            try:
                gpu.heartbeat()
            except gpu.GpuError:
                pass   # a lost session surfaces as a ComfyUI error below

    hist = comfy.wait(pid, timeout_s=3 * 3600, on_tick=tick)
    cid = "%s-s%d-%s" % (p["backend"], seed, time.strftime("%m%d-%H%M%S"))
    job["step"] = "saving…"
    os.makedirs(store.clips_dir(job["shot"]), exist_ok=True)
    comfy.fetch_output(hist, store.clip_path(job["shot"], cid))
    be = workflows.BACKENDS[p["backend"]]
    store.save_clip(job["shot"], cid, {"shot": job["shot"], "backend": p["backend"], "seed": seed, "seconds": p["seconds"],
                                       "prompt": p["prompt"], "negative": p["negative"] or workflows.NEGATIVE, "still": p["still"],
                                       "render_s": int(time.time() - t0), "width": be["width"], "height": be["height"], "fps": be["fps"]})
    job.update(status="done", step="done", clip=cid, elapsed_s=int(time.time() - t0))


def job(jid):
    return _jobs.get(jid)


def jobs_for(shot_id=None):
    with _lock:
        js = [dict(j) for j in _jobs.values() if shot_id is None or j["shot"] == shot_id]
    return sorted(js, key=lambda j: -j["queued"])
