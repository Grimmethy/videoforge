"""The still picker is not hard-wired to one story (2026-11-09, friction item 30): /api/stills used to fetch StoryForge's story 'enough' with cast 'goat'
from a literal URL, so the Lucky and Hooble stills (story 'tea-and-tome', casts 'lucky_video' and 'hooble_video') could never be picked. Now
/api/stills takes ?story=<id>&cast=<cast> (default: the first story StoryForge lists and its first cast), /api/story-sources lists the stories and
casts for the picker's selects, bad values are a 400 that never reaches StoryForge, and StoryForge being down still leaves SceneForge's stills.
The network is faked (urlopen is replaced by a recorder): no StoryForge, no ComfyUI, no GPU (python3 -m unittest discover -s test -p 'test_*.py')."""
import io
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
_tmp = tempfile.mkdtemp(prefix="vf-picker-")
os.environ.setdefault("VIDEOFORGE_DATA", os.path.join(_tmp, "data"))
os.environ.setdefault("VIDEOFORGE_OUT", os.path.join(_tmp, "output"))

import app as forge  # noqa: E402

STORIES = [
    {"id": "enough", "title": "Enough", "casts": ["goat", "human"], "roles": 8},
    {"id": "tea-and-tome", "title": "Tea and Tome (Lucky and Hooble)", "casts": ["lucky_video", "hooble_video"], "roles": 2},
]
TIMELINES = {
    "/api/stories/enough/timeline?cast=goat": {"shots": [{"id": "g1", "image": "/x/g1.png"}, {"id": "g2", "image": "/x/g2.png"}]},
    "/api/stories/tea-and-tome/timeline?cast=lucky_video": {"shots": [{"id": "l1", "image": "/x/l1.png"}], "skipped": []},
    "/api/stories/tea-and-tome/timeline?cast=hooble_video": {"shots": []},
}


class FakeResponse:
    def __init__(self, data):
        self.buf = io.BytesIO(json.dumps(data).encode())

    def read(self):
        return self.buf.read()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeStoryForge:
    """Records every URL asked for and serves canned JSON; an unknown path is a 404 like StoryForge's."""

    def __init__(self, stories=STORIES):
        self.stories, self.asked = stories, []

    def __call__(self, url, timeout=None):
        path = url.replace(forge.STORYFORGE_URL, "")
        self.asked.append(path)
        if path == "/api/stories":
            return FakeResponse(self.stories)
        if path in TIMELINES:
            return FakeResponse(TIMELINES[path])
        raise urllib.error.HTTPError(url, 404, "not found", {}, None)


class PickerRouteTest(unittest.TestCase):
    def setUp(self):
        self.c = forge.app.test_client()
        self.exports = tempfile.mkdtemp(prefix="vf-exports-", dir=_tmp)
        open(os.path.join(self.exports, "scene1.png"), "wb").write(b"x")
        p = mock.patch.object(forge, "SCENEFORGE_EXPORTS", self.exports)
        p.start()
        self.addCleanup(p.stop)

    def serve(self, **kw):
        fake = FakeStoryForge(**kw)
        p = mock.patch.object(forge.urllib.request, "urlopen", fake)
        p.start()
        self.addCleanup(p.stop)
        return fake

    def stills(self, query=""):
        r = self.c.get("/api/stills" + query)
        return r, r.get_json()

    def test_no_parameters_uses_the_first_story_storyforge_lists_and_its_first_cast(self):
        fake = self.serve()
        r, out = self.stills()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(fake.asked, ["/api/stories", "/api/stories/enough/timeline?cast=goat"])
        sf = [x for x in out if x["source"] == "StoryForge"]
        self.assertEqual([(x["name"], x["path"], x["story"], x["cast"]) for x in sf], [("g1", "/x/g1.png", "enough", "goat"), ("g2", "/x/g2.png", "enough", "goat")])

    def test_the_default_is_whatever_story_comes_first_not_a_fixed_name(self):
        fake = self.serve(stories=list(reversed(STORIES)))                      # tea-and-tome is first now, and its first cast is lucky_video
        _, out = self.stills()
        self.assertEqual(fake.asked, ["/api/stories", "/api/stories/tea-and-tome/timeline?cast=lucky_video"])
        self.assertEqual([x["name"] for x in out if x["source"] == "StoryForge"], ["l1"])

    def test_an_explicit_story_and_cast_are_asked_for_exactly_and_the_story_list_is_not_needed(self):
        fake = self.serve()
        r, out = self.stills("?story=tea-and-tome&cast=lucky_video")
        self.assertEqual(fake.asked, ["/api/stories/tea-and-tome/timeline?cast=lucky_video"])
        sf = [x for x in out if x["source"] == "StoryForge"]
        self.assertEqual([(x["name"], x["story"], x["cast"]) for x in sf], [("l1", "tea-and-tome", "lucky_video")])

    def test_a_story_without_a_cast_gets_that_storys_first_cast(self):
        fake = self.serve()
        self.stills("?story=tea-and-tome")
        self.assertEqual(fake.asked, ["/api/stories", "/api/stories/tea-and-tome/timeline?cast=lucky_video"])

    def test_a_story_that_storyforge_does_not_have_gives_only_sceneforge_stills_and_no_error(self):
        fake = self.serve()
        r, out = self.stills("?story=nope")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(fake.asked, ["/api/stories"])                       # no timeline request for a story with no cast to ask for
        self.assertEqual({x["source"] for x in out}, {"SceneForge"})

    def test_an_empty_story_list_gives_only_sceneforge_stills(self):
        fake = self.serve(stories=[])
        r, out = self.stills()
        self.assertEqual((r.status_code, fake.asked), (200, ["/api/stories"]))
        self.assertEqual([x["name"] for x in out], ["scene1"])

    def test_bad_story_or_cast_values_are_a_400_and_never_reach_storyforge(self):
        fake = self.serve()
        for bad in ("../x", "a b", "a/b", "x" * 65, "a?b=c", "a%2fb", "..", "a.b"):
            for q in ("?story=%s" % bad, "?story=enough&cast=%s" % bad):
                r, out = self.stills(q.replace(" ", "%20"))
                self.assertEqual(r.status_code, 400, (bad, q))
                self.assertIn("error", out)
        self.assertEqual(fake.asked, [], "a rejected value must not cause any request to StoryForge")

    def test_values_are_url_quoted_when_they_are_put_into_the_storyforge_url(self):
        fake = self.serve()
        with mock.patch.object(forge, "ID_SHAPE", re.compile(r".*")):          # defense in depth: skip the shape check to see what the URL would carry
            self.stills("?story=a%20b&cast=c%2Fd%3Fx%3D1")
        self.assertEqual(fake.asked, ["/api/stories/a%20b/timeline?cast=c%2Fd%3Fx%3D1"])      # a crafted value cannot add a path part or a query

    def test_the_id_shape_allows_what_storyforge_uses(self):
        for ok in ("enough", "tea-and-tome", "lucky_video", "A1", "x" * 64):
            self.assertTrue(forge.ID_SHAPE.match(ok), ok)
        for bad in ("", "x" * 65, "a b", "a/b", "a.b", "a?b", "a&b", "a%b"):
            self.assertFalse(forge.ID_SHAPE.match(bad), bad)

    def test_sceneforge_stills_are_unchanged_and_carry_no_story(self):
        self.serve()
        _, out = self.stills("?story=enough&cast=goat")
        sc = [x for x in out if x["source"] == "SceneForge"]
        self.assertEqual(sc, [{"source": "SceneForge", "name": "scene1", "path": os.path.join(self.exports, "scene1.png")}])

    def test_storyforge_down_still_answers_with_sceneforge_stills_and_a_warning(self):
        def down(url, timeout=None):
            raise urllib.error.URLError("connection refused")
        with mock.patch.object(forge.urllib.request, "urlopen", down):
            with self.assertLogs(forge.app.logger, "WARNING") as cm:
                r, out = self.stills()
        self.assertEqual(r.status_code, 200)
        self.assertEqual([x["source"] for x in out], ["SceneForge"])
        self.assertTrue(any("StoryForge" in line for line in cm.output))


class StorySourcesTest(unittest.TestCase):
    def setUp(self):
        self.c = forge.app.test_client()

    def test_story_sources_lists_id_title_and_casts_only(self):
        fake = FakeStoryForge()
        with mock.patch.object(forge.urllib.request, "urlopen", fake):
            out = self.c.get("/api/story-sources").get_json()
        self.assertEqual(out, [{"id": "enough", "title": "Enough", "casts": ["goat", "human"]},
                               {"id": "tea-and-tome", "title": "Tea and Tome (Lucky and Hooble)", "casts": ["lucky_video", "hooble_video"]}])
        self.assertEqual(fake.asked, ["/api/stories"])

    def test_a_story_without_a_title_or_casts_still_lists(self):
        with mock.patch.object(forge.urllib.request, "urlopen", FakeStoryForge(stories=[{"id": "bare"}])):
            self.assertEqual(self.c.get("/api/story-sources").get_json(), [{"id": "bare", "title": "bare", "casts": []}])

    def test_storyforge_down_gives_an_empty_list_and_a_warning(self):
        def down(url, timeout=None):
            raise urllib.error.URLError("connection refused")
        with mock.patch.object(forge.urllib.request, "urlopen", down):
            with self.assertLogs(forge.app.logger, "WARNING") as cm:
                r = self.c.get("/api/story-sources")
        self.assertEqual((r.status_code, r.get_json()), (200, []))
        self.assertTrue(any("StoryForge" in line for line in cm.output))


class PickerPageTest(unittest.TestCase):
    """The picker modal has the two selects and the script wires them to the two routes (the real-browser check is recorded on the task)."""

    @staticmethod
    def read(name):
        with open(os.path.join(HERE, "..", "web", name), encoding="utf-8") as fh:
            return fh.read()

    def test_the_modal_has_a_story_and_a_cast_select_hidden_until_there_are_stories(self):
        html = self.read("index.html")
        self.assertIn('id="pickStory"', html)
        self.assertIn('id="pickCast"', html)
        self.assertRegex(html, r'id="pickSel"[^>]*hidden')

    def test_the_script_fills_them_from_story_sources_and_asks_for_the_chosen_story_and_cast(self):
        js = self.read("app.js")
        self.assertIn("/api/story-sources", js)
        self.assertRegex(js, r"/api/stills' \+ \(chosen \? `\?story=\$\{encodeURIComponent\(pickSel\.story\)\}&cast=\$\{encodeURIComponent\(pickSel\.cast\)\}`")
        self.assertIn("$('pickStory').onchange = () => { fillCasts(''); loadStills(); };", js)    # a new story refills the casts and reloads the grid
        self.assertIn("$('pickCast').onchange = () => loadStills();", js)                          # a new cast reloads the grid
        self.assertIn("render or approve its shots in StoryForge first", js)       # the empty-story message

    def test_the_old_hard_wired_story_is_gone_from_the_server(self):
        src = self.read("../server/app.py")
        self.assertNotIn("stories/enough/timeline", src)


if __name__ == "__main__":
    unittest.main()
