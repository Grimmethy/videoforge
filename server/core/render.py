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

POLL_S = 5   # how often the worker looks at an empty queue
# The card goes back to the pipeline once the queue has stayed empty this long. A grace period, not "after every clip": ComfyUI takes minutes to
# start, so clips queued one after another must not restart it between each.
RELEASE_AFTER_S = int(os.environ.get("VIDEOFORGE_RELEASE_AFTER_S", "120"))
_holding = False     # this process holds a Forge GPU session (set after a successful acquire, cleared by the release)
_last_done = 0.0     # when the last job finished


class RenderError(ValueError):
    pass


def resolve(shot_id, overrides=None):
    """The exact parameters a render will use: the saved shot with the editor's unsaved values on top."""
    if overrides is not None and not isinstance(overrides, dict):
        raise RenderError("overrides must be a JSON object")
    shot = store.get_shot(shot_id)
    if not shot:
        raise RenderError("unknown shot")
    p = store.clean_shot({k: v for k, v in (overrides or {}).items() if k in ("prompt", "negative", "backend", "orientation", "seconds", "seed", "still")}, shot)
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
    global _holding, _last_done
    while True:
        try:
            jid = _q.get(timeout=POLL_S)
        except queue.Empty:
            if _holding and time.time() - _last_done < RELEASE_AFTER_S:
                continue   # still inside the grace period: another clip may follow
            if _holding:
                try:
                    gpu.release()
                except gpu.GpuError:
                    pass   # the broker's idle timeout returns the card anyway
                _holding = False
            return
        try:
            _run(_jobs[jid])
        except Exception as e:   # noqa: BLE001 -- any failure is recorded on the job, the queue keeps going
            _jobs[jid].update(status="error", error=str(e) or e.__class__.__name__, step="failed")
        finally:
            _last_done = time.time()


def _run(job):
    global _holding
    p = job["params"]
    job.update(status="running", started=int(time.time()), step="taking the GPU (the pipeline's model is cleared first)…")
    t0 = time.time()
    seed = p["seed"] if p["seed"] is not None else random.randint(0, 2 ** 31 - 1)
    gpu.acquire()
    _holding = True
    job["step"] = "uploading the still…"
    img = comfy.upload_image(p["still"])
    graph = workflows.build(p["backend"], img, p["prompt"], seconds=p["seconds"], seed=seed, orientation=p["orientation"],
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
    width, height = workflows.size_for(p["backend"], p["orientation"])    # the size this render really used, not the backend's landscape default
    store.save_clip(job["shot"], cid, {"shot": job["shot"], "backend": p["backend"], "seed": seed, "seconds": p["seconds"],
                                       "prompt": p["prompt"], "negative": p["negative"] or workflows.NEGATIVE, "still": p["still"],
                                       "render_s": int(time.time() - t0), "width": width, "height": height, "fps": be["fps"],
                                       "orientation": p["orientation"]})
    job.update(status="done", step="done", clip=cid, elapsed_s=int(time.time() - t0))


def job(jid):
    return _jobs.get(jid)


def jobs_for(shot_id=None):
    with _lock:
        js = [dict(j) for j in _jobs.values() if shot_id is None or j["shot"] == shot_id]
    return sorted(js, key=lambda j: -j["queued"])
