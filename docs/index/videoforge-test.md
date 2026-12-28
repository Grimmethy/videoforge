# videoforge: test/

<!-- wiki-index:start -->
Back to the [[doc/index/videoforge|repo map]].

## test

- `test/test_app.py` -- It contains Python unit tests for a video generation app's store, render, and API modules.
- `test/test_fast_backend.py` -- A Python unittest file verifying a fast Wan 2.2 14B backend graph construction and registration.
- `test/test_gpu_release.py` -- It contains Python unit tests for a GPU session client and render worker release logic using fakes.
- `test/test_input_validation.py` -- A Python unittest file testing input validation for VideoForge API endpoints, including shot creation, updates, and render requests with various invalid inputs.
- `test/test_orientation.py` -- A Python test file defining unit tests for video orientation handling with landscape and portrait modes.
- `test/test_run_by_path.py` -- It contains Python tests verifying that test files run by path, dotted name, and discovery from the repo root.
- `test/test_story_picker.py` -- It contains Python unit tests for a still picker API with mocked StoryForge responses.
- `test/test_workflows.py` -- It contains four unittest test methods for workflow frame counts, graph node links, 14b expert splitting, and backend still image inputs.

## other

- `test/__init__.py` -- an empty file
- `test/logic.test.js` -- It contains six node:test assertions for newlyDone, visibleJobs, and stillUrl functions.
<!-- wiki-index:end -->
