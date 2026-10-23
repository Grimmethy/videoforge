"""VideoForge's GPU session client (server/core/gpu.py) and the render worker's release of the card (server/core/render.py).
Fakes only: nothing here touches ComfyUI, the GPU or any running service.
Run: .venv/bin/python -m unittest discover -s test -v
"""
import importlib
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
_tmp = tempfile.mkdtemp(prefix="vf-test-")
os.environ.setdefault("VIDEOFORGE_DATA", os.path.join(_tmp, "data"))
os.environ.setdefault("VIDEOFORGE_OUT", os.path.join(_tmp, "output"))

from core import gpu, render  # noqa: E402


class FakeGpu:
    GpuError = gpu.GpuError

    def __init__(self, events=None, release_error=None, acquire_error=None):
        self.events = events if events is not None else []
        self.release_error, self.acquire_error = release_error, acquire_error

    def acquire(self):
        if self.acquire_error:
            raise self.acquire_error
        self.events.append("acquire")

    def heartbeat(self):
        self.events.append("heartbeat")

    def release(self):
        self.events.append("release")
        if self.release_error:
            raise self.release_error


class UrlTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(importlib.reload, gpu)          # registered first, so it runs after the environment is restored
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)

    def url_with(self, **env):
        for k in ("GPU_BROKER_URL", "PROMPTFORGE_URL"):
            os.environ.pop(k, None)
        os.environ.update(env)
        return importlib.reload(gpu).PF_URL

    def test_the_broker_variable_wins_then_the_old_one_then_the_default(self):
        self.assertEqual(self.url_with(GPU_BROKER_URL="http://broker:7449", PROMPTFORGE_URL="http://pf:7430"), "http://broker:7449")
        self.assertEqual(self.url_with(PROMPTFORGE_URL="http://pf:7430"), "http://pf:7430")
        self.assertEqual(self.url_with(), "http://localhost:7430")

    def test_a_trailing_slash_is_stripped_and_an_empty_broker_variable_counts_as_unset(self):
        self.assertEqual(self.url_with(GPU_BROKER_URL="http://broker:7449/"), "http://broker:7449")
        self.assertEqual(self.url_with(GPU_BROKER_URL="", PROMPTFORGE_URL="http://pf:7430"), "http://pf:7430")


class UnreachableTest(unittest.TestCase):
    def test_an_unreachable_service_is_reported_as_the_gpu_broker(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:%d" % s.getsockname()[1]
        s.close()
        with mock.patch.object(gpu, "PF_URL", url):
            with self.assertRaises(gpu.GpuError) as c:
                gpu.heartbeat()
        self.assertIn("the Forge GPU broker is not reachable at " + url, str(c.exception))


class LoopCase(unittest.TestCase):
    """Drives render._loop with a short poll, a short grace period and a fake GPU client."""

    def setUp(self):
        self.events = []
        self.fake = FakeGpu(self.events)
        saved = (render.gpu, render.POLL_S, render.RELEASE_AFTER_S, render._holding, render._last_done)
        self.addCleanup(lambda: (setattr(render, "gpu", saved[0]), setattr(render, "POLL_S", saved[1]), setattr(render, "RELEASE_AFTER_S", saved[2]),
                                 setattr(render, "_holding", saved[3]), setattr(render, "_last_done", saved[4])))
        render.gpu, render.POLL_S, render.RELEASE_AFTER_S = self.fake, 0.03, 0.3
        render._holding, render._last_done = False, 0.0
        while not render._q.empty():
            render._q.get_nowait()

    def start_loop(self):
        t = threading.Thread(target=render._loop, daemon=True)
        t.start()
        return t


class LoopTest(LoopCase):
    def test_holding_with_the_grace_period_over_releases_once_and_stops(self):
        render._holding, render._last_done = True, time.time() - 5
        t = self.start_loop()
        t.join(2)
        self.assertFalse(t.is_alive())
        self.assertEqual(self.events, ["release"])
        self.assertFalse(render._holding)

    def test_inside_the_grace_period_it_waits_and_then_releases(self):
        render._holding, render._last_done = True, time.time()
        t = self.start_loop()
        time.sleep(0.12)
        self.assertTrue(t.is_alive())
        self.assertEqual(self.events, [])
        t.join(2)
        self.assertEqual(self.events, ["release"])

    def test_never_holding_never_releases(self):
        t = self.start_loop()
        t.join(2)
        self.assertFalse(t.is_alive())
        self.assertEqual(self.events, [])

    def test_a_failed_release_is_ignored_and_the_hold_is_cleared(self):
        self.fake.release_error = gpu.GpuError("broker is away")
        render._holding, render._last_done = True, time.time() - 5
        t = self.start_loop()
        t.join(2)
        self.assertFalse(t.is_alive())
        self.assertFalse(render._holding)

    def test_a_clip_queued_inside_the_grace_period_runs_before_any_release(self):
        render._holding, render._last_done = True, time.time()

        def fake_run(job):
            self.events.append("run")

        render._jobs["j1"] = {}
        with mock.patch.object(render, "_run", fake_run):
            t = self.start_loop()
            time.sleep(0.1)
            render._q.put("j1")
            t.join(3)
        self.assertEqual(self.events, ["run", "release"])

    def test_finishing_a_clip_restarts_the_grace_period(self):
        """The grace is counted from the end of the LAST clip: with 0.25 of the 0.3 s already gone when the clip arrives, a worker that did not
        restart the count would release the moment the clip ended."""
        render._holding, render._last_done = True, time.time() - 0.25

        def fake_run(job):
            time.sleep(0.1)
            self.events.append("run")

        render._jobs["j2"] = {}
        with mock.patch.object(render, "_run", fake_run):
            t = self.start_loop()
            render._q.put("j2")
            time.sleep(0.2)                                  # the clip ended ~0.1 s ago
            self.assertEqual(self.events, ["run"])           # no release yet: the 0.3 s grace restarted when the clip ended
            t.join(3)
        self.assertEqual(self.events, ["run", "release"])


class RunFlagTest(LoopCase):
    JOB = {"shot": "s1", "params": {"seed": 5, "backend": "x", "still": "still.png", "prompt": "p", "seconds": 1, "negative": ""}}

    def test_a_failed_acquire_does_not_mark_the_gpu_as_held(self):
        render.gpu = FakeGpu(self.events, acquire_error=gpu.GpuError("reserved by kaggleforge"))
        with self.assertRaises(gpu.GpuError):
            render._run(dict(self.JOB))
        self.assertFalse(render._holding)

    def test_a_successful_acquire_marks_it_held_even_if_the_job_then_fails(self):
        class BrokenComfy:
            def upload_image(self, path):
                raise RuntimeError("ComfyUI went away")

        with mock.patch.object(render, "comfy", BrokenComfy()):
            with self.assertRaises(RuntimeError):
                render._run(dict(self.JOB))
        self.assertTrue(render._holding)
        self.assertEqual(self.events, ["acquire"])


if __name__ == "__main__":
    unittest.main()
