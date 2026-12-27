# VideoForge

Turns a still picture into a short moving clip with the Wan video models, running locally through ComfyUI.

**Status: works, early.** Pick a still, write what should move, choose a model, render takes and compare them. Joining clips
into longer shots is not built yet.

## Run
```
./run.sh            # http://127.0.0.1:7438 (creates .venv on first run)
```
Needs a running ComfyUI (0.33 or newer, no extra nodes) with the Wan model files listed in `server/core/workflows.py`.
Renders ask a GPU broker for the card first (`server/core/gpu.py`); it was built beside Agent Manager and has not been tried without it.
StoryForge and SceneForge pictures are found when those repos sit beside this one, or through `STORYFORGE_OUT` and `SCENEFORGE_EXPORTS`.

## What we measured (one RTX 3090, 24 GB, October 2026)
| Model | Clip | Time for about 3 s | What we saw |
|---|---|---|---|
| Wan 2.1 Fun-InP 1.3B | 832x480, 16 fps | about 2.5 min | Backgrounds hold, characters melt |
| Wan 2.2 TI2V 5B | 960x544, 24 fps | about 10 min | Good for one calm character, breaks with two |
| Wan 2.2 I2V 14B | 832x480, 16 fps | about 14 min | Best faces and bodies, still ignores some directions |

A handful of test clips on a shared card, not a benchmark. Details: `Docs/TEST_CLIPS.md`.

Tests: `.venv/bin/python -m unittest discover -s test`

## Part of a family
Each tool is its own small Flask app with a browser page, and also opens as a tab in Agent Manager's dashboard.
PromptForge (stills) -> SceneForge (layered scenes) -> VideoForge (moving clips) -> CutForge (the finished film).
StageForge (3D staging) and VoiceForge (voice, music, sound) are planned pieces.

MIT licence. The models and their weights have their own licences: check those before you use the output commercially.
