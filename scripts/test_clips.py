"""Run the three Wan test clips: python scripts/test_clips.py [fun13b|ti2v5b ...]  (ComfyUI must be up)."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
from core import comfy, workflows  # noqa: E402

STILLS = "/media/model-cache/github/storyforge/StoryImages/enough/goat/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "output", "tests")
STYLE = "painterly watercolor storybook illustration, soft brush texture, gentle camera, smooth natural motion"
CLIPS = {
    "torch": ("break_torch", "the peasant goat lifts a torch and it catches fire, the flame flickers and firelight dances across the face, "
              "determined expression, slight head movement, embers drift upward. " + STYLE),
    "whip": ("d02_blow", "the pig overseer cracks a long whip overhead, the whip lashes through the air, the goat flinches and cowers, "
             "dust kicks up from the quarry. " + STYLE),
    "doorway": ("d01_bell", "the peasant goat stands in the doorway as a bell rings, looks up toward the bell tower, soft breeze moves "
                "the clothing, dust motes float in the morning light, subtle movement. " + STYLE),
}

if __name__ == "__main__":
    backends = sys.argv[1:] or ["fun13b"]
    if not comfy.up():
        sys.exit("ComfyUI is not running on %s" % comfy.COMFY_URL)
    for be in backends:
        for name, (still, prompt) in CLIPS.items():
            t = time.time()
            img = comfy.upload_image(STILLS + still + ".png")
            pid = comfy.queue(workflows.build(be, img, prompt, seconds=3, seed=7, prefix="videoforge/%s_%s" % (be, name)))
            hist = comfy.wait(pid)
            dest = os.path.join(OUT, "%s_%s.mp4" % (be, name))
            comfy.fetch_output(hist, dest)
            print("%-8s %-8s %5.0fs -> %s" % (be, name, time.time() - t, dest), flush=True)
