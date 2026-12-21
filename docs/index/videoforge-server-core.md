# videoforge: server/core/

<!-- wiki-index:start -->
Back to the [[doc/index/videoforge|repo map]].

## files

- `server/core/__init__.py` -- an empty file
- `server/core/comfy.py` -- It defines a ComfyUI HTTP client with functions to upload images, queue graphs, wait for completion, and fetch outputs.
- `server/core/gpu.py` -- It defines a Python client that acquires, heartbeats, and releases a GPU session via a broker or PromptForge.
- `server/core/render.py` -- A render queue processing clips one at a time through a Forge GPU session.
- `server/core/store.py` -- It defines a Python module managing shot and clip JSON/MP4 files on disk with validation, listing, saving, and deletion functions.
- `server/core/workflows.py` -- The file defines ComfyUI API graph functions and backend configurations for image-to-video generation using Wan models.
<!-- wiki-index:end -->
