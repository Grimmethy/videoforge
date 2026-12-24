# VideoForge backlog

Shown in the dashboard tab. `- [ ]` open, `- [x]` done. Edit this file; the tab re-reads it on every load.

## Spec backlog (spec 761587edf1ae, v0.1 stub)

Phase 5 of the AdForge roadmap. Port 7438, bound to 127.0.0.1 only. Until built, every route returns `501 {"error": "not built yet"}`.

### Prerequisites
- [ ] Install ComfyUI with Wan video nodes, reachable on :8188
- [ ] Download about 14 GB of Wan 2.1 weights
- [ ] Verify the Wan weights licensing before any commercial use
- [ ] Add the GPU lease with an 'ad render mode' that pauses the Agent Manager pipeline (the lease is the single owner of the shared GPU)

### Routes
- [ ] `GET /api/job/<id>`: poll a render job (build first; the POST routes return a job_id)
- [ ] `POST /api/clip`: still or prompt in, short clip out, returns `{job_id}`; uses PromptForge images as input and the vincent-van-goat workflow as the template
- [ ] `POST /api/sequence`: chain segments with motion-overlap continuation and ffmpeg stitching; depends on `POST /api/clip`

### Later (not buildable in this stage)
- [ ] CutForge consumes hero shots over HTTP
- [ ] StoryForge consumes single shots or sequences over HTTP
- [ ] External dependency: the CutForge motion montage ships first and needs no new models

### Risks
- [ ] GPU contention on the single RTX 3090 (ComfyUI, resident 27B model, pipeline)
- [ ] Long render times make this the last phase

### Publishing
Nothing in VideoForge posts to the business account. PostForge owns publishing and its approve gate; a person approves every publish. No item here adds a publish path.

### Out of scope
- stills (PromptForge)
- story sequencing (StoryForge)
- audio
- posting

## Needs you
- [ ] Approve the ~14 GB weight download and the pipeline pause during renders (single 3090 shared with ComfyUI and the resident 27B)

## Next build
- [ ] Port the vincent-van-goat Wan workflows into a ComfyUI API client
- [ ] GPU lease integration so renders never collide with the pipeline or image generation
- [ ] 'Ad render mode': pause/resume the Agent Manager pipeline around a render
- [ ] `/api/clip` i2v on a single still
- [ ] Segment chaining with motion overlap (VACE) and ffmpeg stitching
- [ ] Licence check on Wan weights before any output is used commercially

## Done
- [x] Stub repo, tab and ports reserved


## Shot editor (2026-10-13)
- [x] Shots with still + editable prompt/negative/model/seconds/seed, render from the page (queue, GPU session, progress), takes keep the exact prompt used, "Use this prompt" to iterate, delete takes/shots
- [ ] Prompt library / reusable motion phrases ("static locked-off camera", ...) and a camera-move picker
- [ ] Batch render: N seeds of one shot in one click; compare takes side by side
- [ ] Chain clips (last frame -> next first frame) for shots longer than 5 s
- [ ] Send a take to CutForge's timeline (replace the still on that shot)
- [ ] Upload a still from the page (today: StoryForge shots and SceneForge exports)
