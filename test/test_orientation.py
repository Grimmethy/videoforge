"""Portrait clips (2026-11-08, friction item 29): a shot has an `orientation` (landscape, the default, or portrait). In portrait every backend renders at its
size turned on its side (fun13b and i2v14b 480x832, ti2v5b 544x960) so a vertical Reel still is not center-cropped to a landscape slice; with the default
orientation nothing changes. The size the render really used is recorded in the clip, /api/options reports both sizes, and the UI carries the choice.
No ComfyUI, no GPU (python3 -m unittest discover -s test -p 'test_*.py')."""
import json
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
_tmp = tempfile.mkdtemp(prefix="vf-orient-")
os.environ.setdefault("VIDEOFORGE_DATA", os.path.join(_tmp, "data"))
os.environ.setdefault("VIDEOFORGE_OUT", os.path.join(_tmp, "output"))

from PIL import Image  # noqa: E402

from core import render, store, workflows  # noqa: E402

# Flask is only needed for the OptionsAndUiTest class; import it lazily so the
# core tests (size, graph, store, render) can run without Flask installed.
forge = None
_HAS_FLASK = False
try:
    import flask  # noqa: E402
    _HAS_FLASK = True
except ImportError:
    pass


def _ensure_flask():
    global forge, _HAS_FLASK
    if _HAS_FLASK and forge is None:
        import app as forge  # noqa: E402

SIZED_NODES = ("WanFunInpaintToVideo", "Wan22ImageToVideoLatent", "WanImageToVideo")
EXPECT = {"fun13b": ((832, 480), (480, 832)), "ti2v5b": ((960, 544), (544, 960)), "i2v14b": ((832, 480), (480, 832))}


def still(name="o.png"):
    p = os.path.join(_tmp, name)
    Image.new("RGB", (36, 64), (10, 20, 30)).save(p)
    return p


def sized(graph):
    return [(n["inputs"]["width"], n["inputs"]["height"]) for n in graph.values() if n["class_type"] in SIZED_NODES]


class FakeComfy:
    def __init__(self):
        self.graphs = []

    def upload_image(self, path):
        return "up_" + os.path.basename(path)

    def queue(self, graph):
        self.graphs.append(graph)
        return "p1"

    def wait(self, pid, timeout_s=0, on_tick=None):
        return {"outputs": {}}

    def fetch_output(self, hist, dest):
        open(dest, "wb").write(b"mp4data")
        return dest


class FakeGpu:
    GpuError = RuntimeError

    def acquire(self):
        pass

    def heartbeat(self):
        pass

    def release(self):
        pass


class SizeTest(unittest.TestCase):
    def test_every_backend_has_a_landscape_size_and_a_portrait_size_turned_on_its_side(self):
        for be, (land, port) in EXPECT.items():
            self.assertEqual(workflows.size_for(be), land, be)
            self.assertEqual(workflows.size_for(be, "landscape"), land, be)
            self.assertEqual(workflows.size_for(be, "portrait"), port, be)
            for w, h in (land, port):
                self.assertEqual((w % 16, h % 16), (0, 0), "Wan wants multiples of 16: %s" % be)

    def test_an_unknown_orientation_is_refused(self):
        with self.assertRaises(ValueError) as cm:
            workflows.size_for("i2v14b", "square")
        self.assertIn("landscape", str(cm.exception))

    def test_the_backends_table_itself_is_unchanged_landscape(self):
        for be, (land, _) in EXPECT.items():
            self.assertEqual((workflows.BACKENDS[be]["width"], workflows.BACKENDS[be]["height"]), land)


class GraphTest(unittest.TestCase):
    def test_portrait_graphs_use_the_swapped_size_on_the_node_that_takes_it(self):
        for be, (_, port) in EXPECT.items():
            g = workflows.build(be, "x.png", "p", 1.0, orientation="portrait")
            self.assertEqual(sized(g), [port], be)

    def test_the_default_orientation_gives_exactly_todays_graph(self):
        for be, (land, _) in EXPECT.items():
            default = workflows.build(be, "x.png", "p", 3.0, seed=9)
            explicit = workflows.build(be, "x.png", "p", 3.0, seed=9, orientation="landscape")
            todays = workflows.build(be, "x.png", "p", 3.0, seed=9, width=land[0], height=land[1])   # what the old code produced
            self.assertEqual(default, explicit, be)
            self.assertEqual(default, todays, be)
            self.assertEqual(sized(default), [land], be)

    def test_an_explicit_width_and_height_still_win_over_the_orientation(self):
        g = workflows.build("i2v14b", "x.png", "p", 1.0, orientation="portrait", width=320, height=576)
        self.assertEqual(sized(g), [(320, 576)])

    def test_portrait_changes_only_the_size_and_nothing_else_in_the_graph(self):
        for be in EXPECT:
            land = workflows.build(be, "x.png", "p", 2.0, seed=3)
            port = workflows.build(be, "x.png", "p", 2.0, seed=3, orientation="portrait")
            self.assertEqual(set(land), set(port), be)
            for nid in land:
                a, b = dict(land[nid]["inputs"]), dict(port[nid]["inputs"])
                if land[nid]["class_type"] in SIZED_NODES:
                    for k in ("width", "height"):
                        a.pop(k), b.pop(k)
                self.assertEqual(a, b, "%s node %s differs beyond the size" % (be, nid))


class ShotTest(unittest.TestCase):
    def test_a_new_shot_is_landscape_and_a_saved_portrait_choice_round_trips(self):
        s = store.new_shot("orient-shot", still(), "p")
        self.assertEqual(s["orientation"], "landscape")
        self.assertEqual(store.save_shot({"id": s["id"], "orientation": "portrait"})["orientation"], "portrait")
        self.assertEqual(store.get_shot(s["id"])["orientation"], "portrait")

    def test_a_shot_saved_before_orientation_existed_reads_as_landscape(self):
        s = store.new_shot("old-shot", still(), "p")
        path = store._shot_path(s["id"])
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        data.pop("orientation", None)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        self.assertEqual(store.get_shot(s["id"])["orientation"], "landscape")

    def test_an_unknown_orientation_is_a_store_error_that_lists_the_choices(self):
        s = store.new_shot("bad-orient", still(), "p")
        with self.assertRaises(store.StoreError) as cm:
            store.save_shot({"id": s["id"], "orientation": "diagonal"})
        self.assertIn("portrait", str(cm.exception))


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.fc = FakeComfy()
        render.comfy, render.gpu = self.fc, FakeGpu()
        self.shot = store.new_shot("render-orient", still(), "saved prompt")

    def run_job(self, **over):
        jid = render.submit(self.shot["id"], over)
        for _ in range(100):
            j = render.job(jid)
            if j["status"] in ("done", "error"):
                return j
            time.sleep(0.05)
        self.fail("job did not finish")

    def test_a_portrait_render_builds_a_portrait_graph_and_records_the_size_it_used(self):
        j = self.run_job(orientation="portrait")        # the default backend is the 14B
        self.assertEqual(j["status"], "done", j["error"])
        self.assertEqual(sized(self.fc.graphs[-1]), [(480, 832)])
        clip = store.list_clips(self.shot["id"])[0]
        self.assertEqual((clip["width"], clip["height"], clip["orientation"]), (480, 832, "portrait"))

    def test_the_default_render_is_unchanged_landscape(self):
        j = self.run_job()
        self.assertEqual(j["status"], "done", j["error"])
        self.assertEqual(sized(self.fc.graphs[-1]), [(832, 480)])
        clip = store.list_clips(self.shot["id"])[-1]
        self.assertEqual((clip["width"], clip["height"], clip["orientation"]), (832, 480, "landscape"))

    def test_the_size_in_the_clip_follows_the_backend_too(self):
        self.run_job(orientation="portrait", backend="ti2v5b")
        clip = [c for c in store.list_clips(self.shot["id"]) if c["backend"] == "ti2v5b"][0]
        self.assertEqual((clip["width"], clip["height"]), (544, 960))

    def test_the_orientation_used_for_one_render_is_not_saved_into_the_shot(self):
        self.run_job(orientation="portrait")
        self.assertEqual(store.get_shot(self.shot["id"])["orientation"], "landscape")

    def test_a_saved_portrait_shot_renders_portrait_without_an_override(self):
        store.save_shot({"id": self.shot["id"], "orientation": "portrait"})
        self.run_job()
        self.assertEqual(sized(self.fc.graphs[-1]), [(480, 832)])


@unittest.skipUnless(_HAS_FLASK, "Flask not installed (run with .venv/bin/python)")
class OptionsAndUiTest(unittest.TestCase):
    def setUp(self):
        _ensure_flask()

    def test_options_report_both_sizes_and_keep_the_old_fields(self):
        o = forge.app.test_client().get("/api/options").get_json()
        self.assertEqual(o["orientations"], ["landscape", "portrait"])
        self.assertEqual(o["default_orientation"], "landscape")
        for be, (land, port) in EXPECT.items():
            entry = o["backends"][be]
            self.assertEqual((entry["width"], entry["height"]), land)          # existing clients keep reading the landscape size
            self.assertEqual(entry["sizes"], {"landscape": list(land), "portrait": list(port)})
            for k in ("label", "fps", "steps"):
                self.assertIn(k, entry)

    def test_the_render_route_accepts_an_orientation_and_refuses_an_unknown_one(self):
        c = forge.app.test_client()
        sid = c.post("/api/shots", json={"title": "route-orient", "still": still("r.png"), "prompt": "p"}).get_json()["id"]
        self.assertEqual(c.put("/api/shots/" + sid, json={"orientation": "diagonal"}).status_code, 400)
        self.assertEqual(c.put("/api/shots/" + sid, json={"orientation": "portrait"}).get_json()["orientation"], "portrait")

    def test_the_editor_has_an_orientation_box_that_is_saved_rendered_and_restored(self):
        with open(os.path.join(HERE, "..", "web", "app.js"), encoding="utf-8") as fh:
            js = fh.read()
        self.assertIn('id="fOrientation"', js)
        self.assertIn("orientation: $('fOrientation').value", js)                 # in form(): saved and sent with a render
        self.assertIn("$('fOrientation').value = c.orientation", js)              # 'Use this prompt' restores a take's orientation
        self.assertIn("fOrientation: keep.orientation", js)                       # the still picker keeps it
        self.assertIn("sizes", js)                                                # the pixel size of the choice is shown


if __name__ == "__main__":
    unittest.main()
