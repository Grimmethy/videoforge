"""Run the three Wan test clips: python scripts/test_clips.py [fun13b|ti2v5b ...]  (ComfyUI must be up)."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
from core import comfy, gpu, workflows  # noqa: E402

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
    args = sys.argv[1:]
    only = [a[len("--only="):] for a in args if a.startswith("--only=")]          # e.g. --only=whip
    backends = [a for a in args if not a.startswith("--")] or ["fun13b"]
    r = gpu.acquire()   # Forge family takes the whole GPU: pipeline model evicted, ComfyUI started
    print("GPU session:", "started" if r["started_session"] else "already held", "evicted", r["evicted"], flush=True)
    for be in backends:
        for name, (still, prompt) in CLIPS.items():
            if only and name not in only:
                continue
            t = time.time()
            img = comfy.upload_image(STILLS + still + ".png")
            pid = comfy.queue(workflows.build(be, img, prompt, seconds=3, seed=7, prefix="videoforge/%s_%s" % (be, name)))
            hist = comfy.wait(pid, on_tick=lambda t: gpu.heartbeat() if int(t) % 30 < 3 else None)
            dest = os.path.join(OUT, "%s_%s.mp4" % (be, name))
            comfy.fetch_output(hist, dest)
            print("%-8s %-8s %5.0fs -> %s" % (be, name, time.time() - t, dest), flush=True)
    gpu.release()   # stops ComfyUI and hands the card back to the pipeline
