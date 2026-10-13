import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
from core import workflows as w  # noqa: E402


class WorkflowTests(unittest.TestCase):
    def test_frames_are_4k_plus_1(self):
        for sec, fps in ((3, 16), (3, 24), (2.5, 16), (0.1, 16)):
            n = w.frames_for(sec, fps)
            self.assertEqual((n - 1) % 4, 0, (sec, fps, n))

    def test_every_graph_link_points_at_an_existing_node(self):
        for be in w.BACKENDS:
            g = w.build(be, "x.png", "p", 3.0)
            for nid, node in g.items():
                for k, v in node["inputs"].items():
                    if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str):
                        self.assertIn(v[0], g, "%s node %s input %s -> missing %s" % (be, nid, k, v[0]))

    def test_14b_uses_two_experts_split_at_half_the_steps_and_hands_over_noise(self):
        g = w.build("i2v14b", "x.png", "p", 3.0, seed=5)
        hi, lo = g["9"]["inputs"], g["15"]["inputs"]
        self.assertIn("high_noise", g["1"]["inputs"]["unet_name"])
        self.assertIn("low_noise", g["13"]["inputs"]["unet_name"])
        self.assertEqual((hi["start_at_step"], hi["end_at_step"], hi["return_with_leftover_noise"], hi["add_noise"]), (0, 10, "enable", "enable"))
        self.assertEqual((lo["start_at_step"], lo["add_noise"]), (10, "disable"))
        self.assertEqual(lo["latent_image"], ["9", 0])      # second expert continues the first's latent
        self.assertEqual(hi["noise_seed"], 5)
        self.assertEqual(g["12"]["class_type"], "SaveVideo")

    def test_backends_start_from_the_still(self):
        for be in w.BACKENDS:
            g = w.build(be, "still.png", "prompt", 3.0)
            self.assertEqual(g["4"]["inputs"]["image"], "still.png")
            self.assertEqual(g["5"]["inputs"]["text"], "prompt")


if __name__ == "__main__":
    unittest.main()
