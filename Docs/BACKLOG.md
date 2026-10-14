# VideoForge backlog

Shown in the dashboard tab. `- [ ]` open, `- [x]` done. Edit this file; the tab re-reads it on every load.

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
