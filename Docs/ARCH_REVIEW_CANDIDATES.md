# Architecture Review Candidates

### AC-1 · Render worker and job registry are bound to a single process
Strength: Strong
Files: server/core/render.py, server/app.py

Problem:
The render subsystem keeps all job state in a module-level `_jobs` dictionary inside `server/core/render.py`, and `server/app.py` reads that state directly through `job()` and `jobs_for()`. Because the Flask app is launched with `threaded=True`, the system currently works under a single-process development server. However, the moment the app is deployed behind a multi-worker process manager (Gunicorn, uWSGI, etc.), each worker gets its own copy of `_jobs` and its own worker thread. A job submitted to worker A is invisible to worker B's `/api/jobs` endpoint, and the background worker thread only exists in whichever process happened to import the module first. This makes the architecture silently incompatible with any standard production deployment pattern.

Solution:
Move job state out of the in-memory dictionary and into a shared backend that all worker processes can read and write—either the disk-based JSON store already used by `server/core/store.py`, a lightweight database (SQLite, Redis), or a message queue with a persistent results table. The `render` module would then submit work to that shared backend and poll or subscribe for completion, while `server/app.py` queries the same backend for job status. Alternatively, if the project intentionally targets single-process deployment only, that constraint should be made explicit in the deployment configuration (e.g., a Gunicorn config pinning `--workers 1`) and documented so operators do not accidentally scale horizontally.

Benefits:
The system becomes deployable behind standard multi-worker process managers without silent data loss or inconsistent job visibility. Operators can scale CPU-bound rendering across cores or machines without rewriting the state layer. A single, inspectable source of truth for job state also simplifies debugging, monitoring, and future migration to a task-queue framework (Celery, RQ) if throughput demands grow.

### AC-2 · Still-image path validation is split across two modules
Strength: Strong
Files: server/app.py, server/core/store.py

Problem:
`server/app.py` defines a `_under_roots` helper together with a `STILL_ROOTS` list to guard the `/api/stills/file` endpoint, ensuring a requested path stays inside an allowed directory before the file is served. Independently, `server/core/store.py`'s `clean_shot` function also inspects the `still` field when persisting a shot, checking `os.path.isfile` and validating the extension against `IMAGE_EXT`. The two code paths encode overlapping but not identical rules for what constitutes a valid, safe still-image path: the allowed roots live in `app.py`, the allowed extensions live in `store.py`, and the combination of those two checks is only enforced end-to-end by convention. If a new image format is added, or a new root directory is permitted, a developer must remember to update both modules; a missed update in either one leaves a gap—either a legitimate file is rejected, or (worse) a path that passes one check but not the other slips through.

Solution:
Introduce a single `validate_still_path(path)` function in `server/core/store.py` that encapsulates the full policy: the path must reside under one of the allowed roots, the extension must be in `IMAGE_EXT`, and the file must exist. `server/app.py`'s `/api/stills/file` handler would then delegate to this function instead of maintaining its own `_under_roots` / `STILL_ROOTS` logic, and `clean_shot` would call the same function when persisting. The allowed-roots list moves into `store.py` (or a shared config module) so that both the read and write paths consult one definition.

Benefits:
There is exactly one place to change when the set of allowed directories or image formats evolves, eliminating the risk of the two validation paths drifting apart. The `/api/stills/file` endpoint becomes a thin passthrough, reducing the surface area in `app.py` that a reviewer must audit for path-traversal issues. New contributors see a single, named function that documents the full policy, rather than reconstructing it from two separate helpers.

### AC-7 · In-memory job state is process-local and lost on restart
Strength: Strong
Files: server/core/render.py, server/app.py

Problem:
The render module tracks active jobs in a module-level `_jobs` dictionary and queues them in a module-level `_q` queue, with a single daemon worker thread polling the queue. This state lives entirely in process memory. If the Flask process restarts (which happens during deployment, crashes, or manual restarts), all in-flight jobs are lost without notification to the client. The GPU session acquired by `gpu.acquire()` is also process-local, so a restart mid-render leaves the GPU in an unknown state.

Solution:
Persist job state to a lightweight local file so that jobs survive process restarts. On startup, the render module should reload any in-progress jobs and re-acquire GPU sessions where possible. The worker thread should periodically checkpoint job state to disk.

Benefits:
Jobs are no longer silently lost on restart. Operators can restart the server for updates without dropping render work. The GPU session management becomes more robust.
