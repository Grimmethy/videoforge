import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
_tmp = tempfile.mkdtemp(prefix="vf-test-")
os.environ["VIDEOFORGE_DATA"] = os.path.join(_tmp, "data")
os.environ["VIDEOFORGE_OUT"] = os.path.join(_tmp, "output")

from PIL import Image  # noqa: E402

import app as forge  # noqa: E402
from core import render, store  # noqa: E402


def still(name="s.png"):
    p = os.path.join(_tmp, name)
    Image.new("RGB", (64, 36), (10, 20, 30)).save(p)
    return p


class InputValidationTest(unittest.TestCase):
    def setUp(self):
        self.c = forge.app.test_client()

    def post_json(self, url, body):
        return self.c.post(url, data=json.dumps(body), content_type="application/json")

    def put_json(self, url, body):
        return self.c.put(url, data=json.dumps(body), content_type="application/json")

    def test_shot_create_rejects_non_object_body(self):
        for body in ([1, 2], "text"):
            r = self.post_json("/api/shots", body)
            self.assertEqual(r.status_code, 400, body)
            self.assertIn("JSON object", r.get_json()["error"])

    def test_shot_create_reports_exact_json_object_error(self):
        r = self.post_json("/api/shots", [1, 2])
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json(), {"error": "request body must be a JSON object"})

    def test_shot_update_rejects_non_object_body(self):
        made = self.post_json("/api/shots", {"title": "Put target"})
        self.assertEqual(made.status_code, 200)
        sid = made.get_json()["id"]
        r = self.put_json("/api/shots/" + sid, [1, 2])
        self.assertEqual(r.status_code, 400)

    def test_shot_update_rejects_non_numeric_created(self):
        sid = self.post_json("/api/shots", {"title": "Created target"}).get_json()["id"]
        r = self.put_json("/api/shots/" + sid, {"created": "abc"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("created", r.get_json()["error"])

    def test_render_rejects_invalid_overrides(self):
        sid = self.post_json("/api/shots", {"title": "Render target"}).get_json()["id"]
        # give the shot a real still and prompt so only the bad override can fail the render
        self.put_json("/api/shots/" + sid, {"still": still(), "prompt": "a goat"})
        with mock.patch.object(render, "_start_worker") as start:
            r = self.post_json("/api/shots/%s/render" % sid, {"seconds": "abc"})
            self.assertEqual(r.status_code, 400)
            self.assertIn("seconds", r.get_json()["error"])
            r = self.post_json("/api/shots/%s/render" % sid, [1])
            self.assertEqual(r.status_code, 400)
            start.assert_not_called()

    def test_store_save_shot_rejects_non_object(self):
        with self.assertRaises(store.StoreError) as ctx:
            store.save_shot([1, 2])
        self.assertIn("JSON object", str(ctx.exception))

    def test_store_clean_shot_rejects_non_numeric_created(self):
        with self.assertRaises(store.StoreError) as ctx:
            store.clean_shot({"id": "clean-target", "created": "abc"})
        self.assertIn("created", str(ctx.exception))

    def test_render_resolve_rejects_non_object_overrides(self):
        with self.assertRaises(render.RenderError) as ctx:
            render.resolve("any-shot", [1])
        self.assertIn("overrides must be a JSON object", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
