"""The fast Wan 2.2 14B backend (LightX2V 4-step LoRAs on both experts). Pure graph tests, no ComfyUI, no GPU."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
_tmp = tempfile.mkdtemp(prefix="vf-test-")
os.environ.setdefault("VIDEOFORGE_DATA", os.path.join(_tmp, "data"))
os.environ.setdefault("VIDEOFORGE_OUT", os.path.join(_tmp, "output"))
from core import store, workflows as w  # noqa: E402

HI = "wan2.2_i2v_A14b_high_noise_lora_rank64_lightx2v_4step_1022.safetensors"
LO = "wan2.2_i2v_A14b_low_noise_lora_rank64_lightx2v_4step_1022.safetensors"


def links(g):
    for nid, node in g.items():
        for k, v in node["inputs"].items():
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str):
                yield nid, k, v[0]


class FastGraphTest(unittest.TestCase):
    def setUp(self):
        self.g = w.build("i2v14b_fast", "x.png", "p", 1.0, seed=5)

    def test_both_experts_get_their_lora_wired_loader_to_lora_to_sampling_shift(self):
        g = self.g
        self.assertEqual(g["16"], {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": HI, "strength_model": 1.0}})
        self.assertEqual(g["17"], {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["13", 0], "lora_name": LO, "strength_model": 1.0}})
        self.assertEqual(g["8"]["inputs"]["model"], ["16", 0])
        self.assertEqual(g["14"]["inputs"]["model"], ["17", 0])
        self.assertIn("high_noise", g["1"]["inputs"]["unet_name"])
        self.assertIn("low_noise", g["13"]["inputs"]["unet_name"])
        self.assertIn("high_noise", g["16"]["inputs"]["lora_name"])      # the right LoRA on the right expert
        self.assertIn("low_noise", g["17"]["inputs"]["lora_name"])

    def test_eight_steps_cfg_one_even_split_euler_simple_shift_eight(self):
        g = self.g
        hi, lo = g["9"]["inputs"], g["15"]["inputs"]
        for s in (hi, lo):
            self.assertEqual((s["steps"], s["cfg"], s["sampler_name"], s["scheduler"]), (8, 1.0, "euler", "simple"))
        self.assertEqual((hi["start_at_step"], hi["end_at_step"], hi["add_noise"], hi["return_with_leftover_noise"]), (0, 4, "enable", "enable"))
        self.assertEqual((lo["start_at_step"], lo["add_noise"], lo["return_with_leftover_noise"]), (4, "disable", "disable"))
        self.assertEqual(lo["latent_image"], ["9", 0])
        self.assertEqual((g["8"]["inputs"]["shift"], g["14"]["inputs"]["shift"]), (8.0, 8.0))
        self.assertEqual(hi["model"], ["8", 0])
        self.assertEqual(lo["model"], ["14", 0])

    def test_every_link_points_at_an_existing_node(self):
        for orient in w.ORIENTATIONS:
            g = w.build("i2v14b_fast", "x.png", "p", 2.0, orientation=orient)
            for nid, k, target in links(g):
                self.assertIn(target, g, (orient, nid, k))

    def test_portrait_size_and_frames(self):
        g = w.build("i2v14b_fast", "x.png", "p", 1.0, orientation="portrait")
        self.assertEqual((g["7"]["inputs"]["width"], g["7"]["inputs"]["height"]), (480, 832))
        self.assertEqual(g["7"]["inputs"]["length"], 13)       # 1 s at 16 fps, 4k+1 frames

    def test_the_plain_14b_graph_is_exactly_what_it_was_before(self):
        fx = json.load(open(os.path.join(HERE, "fixtures", "i2v14b_graph_before_fast.json")))
        self.assertEqual(w.build("i2v14b", "x.png", "a prompt", 3.0, seed=5), fx["landscape"])
        self.assertEqual(w.build("i2v14b", "x.png", "a prompt", 1.0, seed=9, orientation="portrait"), fx["portrait"])
        self.assertNotIn("16", fx["landscape"])

    def test_cfg_high_and_cfg_low_override_only_when_given(self):
        base = dict(w.BACKENDS["i2v14b"])
        w.BACKENDS["_t"] = dict(base, cfg=2.0, cfg_high=3.5)
        try:
            g = w.build("_t", "x.png", "p", 1.0)
        finally:
            del w.BACKENDS["_t"]
        self.assertEqual((g["9"]["inputs"]["cfg"], g["15"]["inputs"]["cfg"]), (3.5, 2.0))
        w.BACKENDS["_t"] = dict(base, cfg=2.0, cfg_low=1.0)
        try:
            g = w.build("_t", "x.png", "p", 1.0)
        finally:
            del w.BACKENDS["_t"]
        self.assertEqual((g["9"]["inputs"]["cfg"], g["15"]["inputs"]["cfg"]), (2.0, 1.0))

    def test_only_one_lora_key_wires_only_that_expert(self):
        w.BACKENDS["_t"] = dict(w.BACKENDS["i2v14b"], lora_low=LO)
        try:
            g = w.build("_t", "x.png", "p", 1.0)
        finally:
            del w.BACKENDS["_t"]
        self.assertNotIn("16", g)
        self.assertEqual(g["14"]["inputs"]["model"], ["17", 0])
        self.assertEqual(g["8"]["inputs"]["model"], ["1", 0])


class FastBackendListedTest(unittest.TestCase):
    def test_backend_is_registered_but_not_the_default(self):
        self.assertIn("i2v14b_fast", w.BACKENDS)
        self.assertNotEqual(store.DEFAULT_BACKEND, "i2v14b_fast")
        self.assertEqual(w.BACKENDS["i2v14b_fast"]["label"], "Wan 2.2 I2V 14B fast (LightX2V 4-step)")

    def test_shot_validation_accepts_it_and_still_refuses_unknown_backends(self):
        s = store.clean_shot({"id": "s1", "backend": "i2v14b_fast"}, {})
        self.assertEqual(s["backend"], "i2v14b_fast")
        with self.assertRaises(store.StoreError):
            store.clean_shot({"id": "s1", "backend": "nope"}, {})

    def test_options_route_lists_it_with_its_steps_and_cfg(self):
        import app as forge
        o = forge.app.test_client().get("/api/options").get_json()["backends"]["i2v14b_fast"]
        self.assertEqual((o["steps"], o["fps"], o["label"]), (8, 16, "Wan 2.2 I2V 14B fast (LightX2V 4-step)"))
        self.assertEqual(o["sizes"]["portrait"], [480, 832])


if __name__ == "__main__":
    unittest.main()
