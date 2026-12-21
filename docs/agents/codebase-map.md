# Codebase Map

Where each file of videoforge is, and what it is for. Written once by the wiki index from git's file list; add or correct
rows by hand. The last column of each table, Context, holds wiki links only.

## Section 1 — root folder

| File | What it is for | Context |
|---|---|---|
| `.gitignore` | Lists directories and file patterns to exclude from version control including virtual environments and cache folders. | [[doc/index/videoforge-root]] |
| `README.md` | It describes VideoForge as a stub with server and tab existing but real functionality not built. | [[doc/index/videoforge-root]] |
| `package.json` | It defines a private Node package named videoforge with a test script, MIT license, and Node engine requirement of 22.5.0 or higher. | [[doc/index/videoforge-root]] |
| `register.js` | The file exports an empty object and contains comments explaining it is a no-op. | [[doc/index/videoforge-root]] |
| `requirements.txt` | The file lists flask>=3.0 as a dependency. | [[doc/index/videoforge-root]] |
| `run.sh` | It creates a Python virtual environment, installs dependencies from requirements.txt, and runs server/app.py on port 7438. | [[doc/index/videoforge-root]] |

## Section 2 — `Docs/`

| File | What it is for | Context |
|---|---|---|
| `Docs/ARCH_REVIEW_CANDIDATES.md` | It lists two architecture review candidates with problems, solutions, and benefits. | [[doc/index/videoforge-docs]] |
| `Docs/BACKLOG.md` | The file lists video generation tasks with checkboxes, including pending items and completed features. | [[doc/index/videoforge-docs]] |
| `Docs/OBSERVABILITY_FIX_CANDIDATES.md` | The file lists two observability fixes for silent exception handling in server/app.py and web/app.js. | [[doc/index/videoforge-docs]] |
| `Docs/PRODUCT_SPEC.md` | A stub product spec for VideoForge, a text and image to video plugin using Wan 2.1 with a planned Flask API on port 7438. | [[doc/index/videoforge-docs]] |
| `Docs/REFERENCES.md` | Lists six GitHub repositories as reference projects for VideoForge, explaining each one's relevance. | [[doc/index/videoforge-docs]] |
| `Docs/TEST_CLIPS.md` | It describes test clips from three Wan models, evaluating character identity retention and motion quality across various scenarios. | [[doc/index/videoforge-docs]] |

## Section 3 — `data/shots/`

| File | What it is for | Context |
|---|---|---|
| `data/shots/doorway.json` | A JSON object defining a video generation shot with a prompt, backend, duration, seed, and media file path. | [[doc/index/videoforge-data-shots]] |
| `data/shots/torch.json` | A JSON object describing a 3-second video generation with a torch lighting prompt using the i2v14b backend. | [[doc/index/videoforge-data-shots]] |
| `data/shots/whip.json` | A JSON object defining a whip crack video shot with a pig overseer prompt, i2v14b backend, 3 seconds duration, and seed 7. | [[doc/index/videoforge-data-shots]] |

## Section 4 — `scripts/`

| File | What it is for | Context |
|---|---|---|
| `scripts/test_clips.py` | The file defines three video prompts and runs them through ComfyUI using GPU-accelerated workflows. | [[doc/index/videoforge-scripts]] |

## Section 5 — `server/`

| File | What it is for | Context |
|---|---|---|
| `server/app.py` | A Flask app defining routes, config, and GPU state for a video generation backend. | [[doc/index/videoforge-server]] |

## Section 6 — `server/core/`

| File | What it is for | Context |
|---|---|---|
| `server/core/__init__.py` | an empty file | [[doc/index/videoforge-server-core]] |
| `server/core/comfy.py` | It defines a ComfyUI HTTP client with functions to upload images, queue graphs, wait for completion, and fetch outputs. | [[doc/index/videoforge-server-core]] |
| `server/core/gpu.py` | It defines a Python client that acquires, heartbeats, and releases a GPU session via a broker or PromptForge. | [[doc/index/videoforge-server-core]] |
| `server/core/render.py` | A render queue processing clips one at a time through a Forge GPU session. | [[doc/index/videoforge-server-core]] |
| `server/core/store.py` | It defines a Python module managing shot and clip JSON/MP4 files on disk with validation, listing, saving, and deletion functions. | [[doc/index/videoforge-server-core]] |
| `server/core/workflows.py` | The file defines ComfyUI API graph functions and backend configurations for image-to-video generation using Wan models. | [[doc/index/videoforge-server-core]] |

## Section 7 — `test/`

| File | What it is for | Context |
|---|---|---|
| `test/test_app.py` | A Python test file containing unit tests for store, render, and API functionality using fake Comfy and GPU objects. | [[doc/index/videoforge-test]] |
| `test/test_fast_backend.py` | A Python unittest file verifying a fast Wan 2.2 14B backend graph construction and registration. | [[doc/index/videoforge-test]] |
| `test/test_gpu_release.py` | It contains Python unit tests for a GPU session client and render worker release logic using fakes. | [[doc/index/videoforge-test]] |
| `test/test_orientation.py` | A Python test file defining unit tests for video orientation handling with landscape and portrait modes. | [[doc/index/videoforge-test]] |
| `test/test_run_by_path.py` | It contains Python tests verifying that test files run by path, dotted name, and discovery from the repo root. | [[doc/index/videoforge-test]] |
| `test/test_story_picker.py` | It contains Python unit tests for a still picker API with mocked StoryForge responses. | [[doc/index/videoforge-test]] |
| `test/test_workflows.py` | It contains four unittest test methods for workflow frame counts, graph node links, 14b expert splitting, and backend still image inputs. | [[doc/index/videoforge-test]] |
| `test/__init__.py` | an empty file | [[doc/index/videoforge-test]] |
| `test/logic.test.js` | It contains six node:test assertions for newlyDone, visibleJobs, and stillUrl functions. | [[doc/index/videoforge-test]] |

## Section 8 — `test/fixtures/`

| File | What it is for | Context |
|---|---|---|
| `test/fixtures/i2v14b_graph_before_fast.json` | It defines landscape and portrait video generation workflows using Wan image-to-video nodes with high and low noise UNETs. | [[doc/index/videoforge-test-fixtures]] |

## Section 9 — `ui/`

| File | What it is for | Context |
|---|---|---|
| `ui/videoforge-tab.js` | It registers a plugin tab renderer that starts a VideoForge server and embeds it as an iframe. | [[doc/index/videoforge-ui]] |

## Section 10 — `web/`

| File | What it is for | Context |
|---|---|---|
| `web/app.js` | A JavaScript file defining a video generation web app with shot management, rendering, and API integration. | [[doc/index/videoforge-web]] |
| `web/index.html` | The file defines a VideoForge web interface with a shot editor, a still picker modal, and a backlog details section. | [[doc/index/videoforge-web]] |
| `web/logic.js` | It defines three pure functions for a shot editor and exports them to a global or module. | [[doc/index/videoforge-web]] |
| `web/style.css` | A CSS stylesheet defining dark and light themes, layout grids, and styles for headers, buttons, modals, and media elements. | [[doc/index/videoforge-web]] |
