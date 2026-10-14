import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
import app as forge


class StubTests(unittest.TestCase):
    def setUp(self):
        self.c = forge.app.test_client()

    def test_health(self):
        r = self.c.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["app"], "videoforge")

    def test_config_lists_planned_contract(self):
        j = self.c.get("/api/videoforge/config").get_json()
        self.assertFalse(j["stub"])
        self.assertGreaterEqual(len(j["routes"]), 1)

    def test_backlog_parsed(self):
        sections = {s["section"]: s["items"] for s in self.c.get("/api/backlog").get_json()}
        self.assertTrue(sections["Next build"])
        self.assertTrue(all(i["done"] for i in sections["Done"]))

    def test_planned_routes_return_501_not_html(self):
        for rule in forge.app.url_map.iter_rules():
            if rule.rule.startswith("/api/") and rule.endpoint.startswith("r"):
                path = rule.rule.replace("<job_id>", "x")
                method = "POST" if "POST" in rule.methods else "GET"
                r = self.c.open(path, method=method)
                self.assertEqual(r.status_code, 501, path)
                self.assertEqual(r.get_json()["error"], "not built yet")

    def test_unknown_api_is_404_json(self):
        r = self.c.get("/api/nope")
        self.assertEqual(r.status_code, 404)

    def test_index_served(self):
        self.assertEqual(self.c.get("/").status_code, 200)


if __name__ == "__main__":
    unittest.main()


class ClipsTests(unittest.TestCase):
    def test_clips_lists_takes_per_backend_and_streams_them(self):
        import tempfile
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "tests"))
        open(os.path.join(d, "tests", "fun13b_torch.mp4"), "wb").write(b"x" * 10)
        open(os.path.join(d, "tests", "ti2v5b_torch.mp4"), "wb").write(b"y" * 20)
        open(os.path.join(d, "tests", "bogus_torch.mp4"), "wb").write(b"z")
        forge.OUT = d
        c = forge.app.test_client()
        j = c.get("/api/clips").get_json()
        torch = [x for x in j["clips"] if x["name"] == "torch"][0]
        self.assertEqual(sorted(t["backend"] for t in torch["takes"]), ["fun13b", "ti2v5b"])
        self.assertEqual(c.get("/api/clips/fun13b_torch.mp4").status_code, 200)
        self.assertEqual(c.get("/api/clips/..%2Fx.mp4").status_code, 404)
        self.assertEqual(c.get("/api/clips/nope_torch.mp4").status_code, 404)


class DeleteTests(unittest.TestCase):
    def test_delete_removes_only_listed_clips(self):
        import tempfile
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "tests"))
        keep = os.path.join(d, "tests", "i2v14b_whip.mp4")
        gone = os.path.join(d, "tests", "ti2v5b_whip.mp4")
        other = os.path.join(d, "tests", "notes.txt")
        for p in (keep, gone, other):
            open(p, "wb").write(b"x")
        forge.OUT = d
        c = forge.app.test_client()
        self.assertEqual(c.delete("/api/clips/ti2v5b_whip.mp4").status_code, 200)
        self.assertFalse(os.path.exists(gone))
        self.assertTrue(os.path.exists(keep))
        self.assertEqual(c.delete("/api/clips/ti2v5b_whip.mp4").status_code, 404)      # already gone
        self.assertEqual(c.delete("/api/clips/notes.txt").status_code, 404)             # not a clip
        self.assertEqual(c.delete("/api/clips/bogus_whip.mp4").status_code, 404)        # unknown backend
        self.assertIn(c.delete("/api/clips/..%2Fa.mp4").status_code, (404, 405))   # never 200
        self.assertTrue(os.path.exists(other))
