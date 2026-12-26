# videoforge: server/core/

<!-- wiki-index:start -->
Back to the [[doc/index/videoforge|repo map]].

## files

- `server/core/__init__.py` -- an empty file
- `server/core/comfy.py` -- It defines a ComfyUI HTTP client with functions to upload images, queue graphs, wait for completion, and fetch outputs.
- `server/core/gpu.py` -- It defines a Python client that acquires, heartbeats, and releases a GPU session via a broker or PromptForge.
- `server/core/render.py` -- Implements a threaded render queue that acquires a GPU, runs ComfyUI, and saves video clips.
- `server/core/store.py` -- It defines functions to manage shot and clip files on disk, including validation, listing, saving, and deletion.
- `server/core/workflows.py` -- The file defines ComfyUI API graph functions and backend configurations for image-to-video generation using Wan models.
<!-- wiki-index:end -->
