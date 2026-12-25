import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
_tmp = tempfile.mkdtemp(prefix="vf-test-")
os.environ["VIDEOFORGE_DATA"] = os.path.join(_tmp, "data")
os.environ["VIDEOFORGE_OUT"] = os.path.join(_tmp, "output")

from PIL import Image  # noqa: E402

import app as forge  # noqa: E402
from core import render, store, workflows  # noqa: E402


def still(name="s.png"):
    p = os.path.join(_tmp, name)
    Image.new("RGB", (64, 36), (10, 20, 30)).save(p)
    return p


class FakeComfy:
    def __init__(self):
        self.graphs = []

    def upload_image(self, path):
        return "up_" + os.path.basename(path)

    def queue(self, graph):
        self.graphs.append(graph)
        return "p1"

    def wait(self, pid, timeout_s=0, on_tick=None):
        if on_tick:
            on_tick(31)
        return {"outputs": {}}

    def fetch_output(self, hist, dest):
        open(dest, "wb").write(b"mp4data")
        return dest


class FakeGpu:
    GpuError = RuntimeError

    def __init__(self):
        self.calls = []

    def acquire(self):
        self.calls.append("acquire")

    def heartbeat(self):
        self.calls.append("heartbeat")

    def release(self):
        self.calls.append("release")


class StoreTests(unittest.TestCase):
    def test_new_shot_roundtrip_validation_and_unique_ids(self):
        s = store.new_shot("My Shot!", still(), "p")
        self.assertEqual(s["id"], "my-shot")
        self.assertEqual(store.new_shot("My Shot!")["id"], "my-shot-2")
        self.assertEqual(store.get_shot("my-shot")["prompt"], "p")
        with self.assertRaises(store.StoreError):
            store.save_shot({"id": "my-shot", "backend": "nope"})
        with self.assertRaises(store.StoreError):
            store.save_shot({"id": "my-shot", "still": "/nope/x.png"})
        with self.assertRaises(store.StoreError):
            store.get_shot("../etc")
        self.assertEqual(store.save_shot({"id": "my-shot", "seed": ""})["seed"], None)

    def test_clips_listing_and_delete(self):
        store.new_shot("clipshot")
        os.makedirs(store.clips_dir("clipshot"), exist_ok=True)
        open(store.clip_path("clipshot", "a1"), "wb").write(b"x")
        store.save_clip("clipshot", "a1", {"prompt": "hello", "seed": 3})
        c = store.list_clips("clipshot")
        self.assertEqual((c[0]["id"], c[0]["prompt"]), ("a1", "hello"))
        self.assertTrue(store.delete_clip("clipshot", "a1"))
        self.assertFalse(store.delete_clip("clipshot", "a1"))
        self.assertEqual(store.list_clips("clipshot"), [])


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.fc, self.fg = FakeComfy(), FakeGpu()
        render.comfy, render.gpu = self.fc, self.fg
        self.shot = store.new_shot("render-me", still(), "saved prompt")

    def run_job(self, **over):
        jid = render.submit(self.shot["id"], over)
        for _ in range(100):
            j = render.job(jid)
            if j["status"] in ("done", "error"):
                return j
            time.sleep(0.05)
        self.fail("job did not finish")

    def test_render_uses_unsaved_editor_values_takes_gpu_and_records_the_prompt_used(self):
        j = self.run_job(prompt="edited but unsaved", seed=42, backend="ti2v5b", seconds=2)
        self.assertEqual(j["status"], "done", j["error"])
        self.assertEqual(self.fg.calls[0], "acquire")
        self.assertIn("heartbeat", self.fg.calls)
        g = self.fc.graphs[-1]
        self.assertEqual(g["5"]["inputs"]["text"], "edited but unsaved")
        self.assertEqual(g["9"]["inputs"]["seed"], 42)
        clip = store.list_clips(self.shot["id"])[0]
        self.assertEqual((clip["prompt"], clip["seed"], clip["backend"]), ("edited but unsaved", 42, "ti2v5b"))
        self.assertEqual(store.get_shot(self.shot["id"])["prompt"], "saved prompt")    # unsaved edit was not saved

    def test_blank_seed_is_random_and_recorded(self):
        j = self.run_job(seed="")
        self.assertEqual(j["status"], "done")
        self.assertIsInstance(store.list_clips(self.shot["id"])[0]["seed"], int)

    def test_cannot_render_without_still_or_prompt(self):
        empty = store.new_shot("empty")
        with self.assertRaises(render.RenderError):
            render.submit(empty["id"])
        store.save_shot({"id": empty["id"], "still": still("e.png")})
        with self.assertRaises(render.RenderError):
            render.submit(empty["id"])

    def test_gpu_failure_is_reported_on_the_job_and_the_queue_survives(self):
        def boom():
            raise RuntimeError("PromptForge is down")
        self.fg.acquire = boom
        j = self.run_job()
        self.assertEqual(j["status"], "error")
        self.assertIn("PromptForge is down", j["error"])
        self.fg.acquire = lambda: None
        self.assertEqual(self.run_job()["status"], "done")


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.c = forge.app.test_client()
        render.comfy, render.gpu = FakeComfy(), FakeGpu()

    def test_health_options_and_seeded_shots(self):
        self.assertEqual(self.c.get("/api/health").get_json()["app"], "videoforge")
        self.assertIn("i2v14b", self.c.get("/api/options").get_json()["backends"])
        self.assertFalse(self.c.get("/api/videoforge/config").get_json()["stub"])
        self.assertEqual(self.c.get("/").status_code, 200)

    def test_shot_crud_render_and_clip_endpoints(self):
        s = self.c.post("/api/shots", json={"title": "api shot", "still": still("a.png"), "prompt": "p"}).get_json()
        sid = s["id"]
        self.assertEqual(self.c.put("/api/shots/" + sid, json={"prompt": "new prompt", "seconds": 4}).get_json()["prompt"], "new prompt")
        self.assertEqual(self.c.put("/api/shots/" + sid, json={"backend": "bad"}).status_code, 400)
        self.assertEqual(self.c.get("/api/shots/%s/still" % sid).status_code, 200)
        jid = self.c.post("/api/shots/%s/render" % sid, json={}).get_json()["job_id"]
        for _ in range(100):
            if self.c.get("/api/jobs/" + jid).get_json()["status"] != "queued" and self.c.get("/api/jobs/" + jid).get_json()["status"] != "running":
                break
            time.sleep(0.05)
        j = self.c.get("/api/jobs/" + jid).get_json()
        self.assertEqual(j["status"], "done", j.get("error"))
        clips = self.c.get("/api/shots/" + sid).get_json()["clips"]
        self.assertEqual(len(clips), 1)
        cid = clips[0]["id"]
        self.assertEqual(self.c.get("/api/shots/%s/clips/%s" % (sid, cid)).status_code, 200)
        self.assertEqual(self.c.delete("/api/shots/%s/clips/%s" % (sid, cid)).status_code, 200)
        self.assertEqual(self.c.delete("/api/shots/%s/clips/%s" % (sid, cid)).status_code, 404)
        self.assertEqual(self.c.delete("/api/shots/%s?clips=1" % sid).status_code, 200)
        self.assertEqual(self.c.get("/api/shots/" + sid).status_code, 404)

    def test_render_errors_are_json_400s(self):
        r = self.c.post("/api/shots/nope/render", json={})
        self.assertEqual(r.status_code, 400)
        self.assertIn("unknown shot", r.get_json()["error"])

    def test_still_file_only_serves_images_under_the_allowed_roots(self):
        self.assertEqual(self.c.get("/api/stills/file?path=/etc/passwd").status_code, 404)
        self.assertEqual(self.c.get("/api/stills/file?path=" + still("outside.png")).status_code, 404)   # tmp is not a root
        self.assertEqual(self.c.get("/api/stills/file").status_code, 404)

    def test_symlinks_inside_a_root_are_served_and_escaping_symlinks_are_refused(self):
        """Regression guard: _under_roots realpaths the candidate before the containment check, so a symlink
        whose target stays inside an allowed root is served, and one whose target lies outside every root is
        refused with its bytes never returned."""
        root = os.path.join(_tmp, "stillroot")
        os.makedirs(root, exist_ok=True)
        inside = os.path.join(root, "inside.png")
        Image.new("RGB", (8, 8), (1, 2, 3)).save(inside)
        outside = still("escape-target.png")
        link_in = os.path.join(root, "link_in.png")
        link_out = os.path.join(root, "link_out.png")
        for link, target in ((link_in, inside), (link_out, outside)):
            if os.path.lexists(link):
                os.remove(link)
            os.symlink(target, link)
        old = forge.STILL_ROOTS
        forge.STILL_ROOTS = [os.path.realpath(root)]
        try:
            ok = self.c.get("/api/stills/file?path=" + link_in)
            self.assertEqual(ok.status_code, 200)
            with open(inside, "rb") as f:
                self.assertEqual(ok.get_data(), f.read())
            bad = self.c.get("/api/stills/file?path=" + link_out)
            self.assertEqual(bad.status_code, 404)
            with open(outside, "rb") as f:
                self.assertNotIn(f.read(), bad.get_data())
        finally:
            forge.STILL_ROOTS = old

    def test_stills_logs_a_warning_when_storyforge_is_down_and_still_answers(self):
        old = forge.STORYFORGE_URL
        forge.STORYFORGE_URL = "http://127.0.0.1:9"      # nothing listens on the discard port
        try:
            with self.assertLogs(forge.app.logger, "WARNING") as cm:
                r = self.c.get("/api/stills")
        finally:
            forge.STORYFORGE_URL = old
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(r.get_json(), list)
        self.assertTrue(any("StoryForge" in line for line in cm.output))


class WorkflowStillWorks(unittest.TestCase):
    def test_backends_present(self):
        self.assertEqual(set(workflows.BACKENDS), {"fun13b", "ti2v5b", "i2v14b", "i2v14b_fast"})


if __name__ == "__main__":
    unittest.main()
