# VideoForge -- PRODUCT_SPEC (v0.1, stub)

Text/image-to-video with Wan 2.1: segment chaining, motion-overlap continuation, ffmpeg stitching.

**Status:** STUB. The repo, Flask server, dashboard tab and ports exist so the plugin is visible and its backlog is tracked in Agent Manager. None of the routes below are built.
**Roadmap position:** Phase 5 (AdForge roadmap) -- see `SecondBrain/Projects/promptforge-ecosystem.md` (section 4) and `SecondBrain/Projects/adforge-project-status-and-backlog.md`.
**Port:** 7438 (127.0.0.1 only).

## Purpose
Text-to-video and image-to-video (Wan 2.1 1.3B / VACE family, like vincent-van-goat): segment chaining, motion-overlap continuation, ffmpeg stitching. Animates stills or generates clips for hero shots, spliced into CutForge timelines. Separate from PromptForge because the video path shares almost nothing with the still path and has very different render-time and VRAM behaviour.

## Planned contract
| Route | What it will do |
|---|---|
| `POST /api/clip` | still or prompt -> short video clip (returns {job_id}) |
| `POST /api/sequence` | chain segments with motion-overlap continuation |
| `GET /api/job/<id>` | poll a render job |

Until built, each returns `501 {"error": "not built yet"}`.

## Connections
- **Consumes:** ComfyUI with video nodes on :8188 (via the GPU lease); PromptForge stills; vincent-van-goat workflows as the template
- **Consumed by:** CutForge (hero shots), StoryForge (animate a shot or sequence)
- Connects to siblings **only over HTTP**; no shared code.

## Needs before it works
- ComfyUI with Wan video nodes installed
- About 14 GB of Wan 2.1 weights downloaded
- GPU lease + an 'ad render mode' that pauses the Agent Manager pipeline

## Risks and standing constraints
- GPU contention: a video render stacks on ComfyUI plus the resident 27B and the pipeline on one RTX 3090.
- Weights licensing must be verified before commercial use.
- Long render times make this the last phase; the CutForge motion montage ships first with zero new models.
- Human-in-the-loop on publish, always: nothing here posts to the business account; PostForge owns publishing and its approve gate.

## Out of scope
Stills (PromptForge). Story sequencing (StoryForge). Audio. Posting.

## Agent Manager integration
- `plugins.json` entry (key `videoforge`, group `Forges`, lazy-started process `./.venv/bin/python server/app.py`, health `/api/health`).
- `register.js` is a documented no-op; the dashboard tab is `ui/videoforge-tab.js`.
- The tab's "What to work on" panel reads `Docs/BACKLOG.md`.
