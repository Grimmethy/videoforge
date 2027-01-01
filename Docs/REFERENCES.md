# Reference projects for VideoForge

Scouted on GitHub (2026-10-13) as prior art for this project (image-to-video with Wan). Read them for ideas, data models, pitfalls and
code worth adapting; check each licence before copying anything.

These are also the leads Agent Manager's **Scouted Repos** pipeline works on **when this repo is the active project**: it
only picks up leads whose "Relevant to" tag is exactly `videoforge` (this repo's directory name) in the shared index
`UsefulProjectIndex/INDEX.md`. To add one, add a table row and a matching `### org/repo` note there, tagged with that name:

    | [org/repo](https://github.com/org/repo) | github | what it is | videoforge -- why it matters here | lead |

## References

### [Wan-Video/Wan2.2](https://github.com/Wan-Video/Wan2.2)

Official Wan 2.2 video generation models and code.

**Why it matters here:** The models we run; the reference for prompt style, step/shift settings and the two-expert 14B design.

### [kijai/ComfyUI-WanVideoWrapper](https://github.com/kijai/ComfyUI-WanVideoWrapper)

ComfyUI wrapper nodes for Wan with many extra features.

**Why it matters here:** Lower-VRAM loading, block offload and extra conditioning that could make the 14B practical on our shared GPU.

### [deepbeepmeep/WanGP](https://github.com/deepbeepmeep/WanGP)

Fast AI video generator for the GPU poor.

License unresolved: the finding names both Tencent HY-WORLD 2.0 Community License and WanGP's license as possibly applying; compatibility is undetermined, and no code may be reused from this source until a person resolves it. See [LICENSE-REVIEW-wangp.md](LICENSE-REVIEW-wangp.md).

**Why it matters here:** Memory-saving tricks and presets for running Wan on consumer cards: relevant to our 24 GB shared GPU.

### [Lightricks/ComfyUI-LTXVideo](https://github.com/Lightricks/ComfyUI-LTXVideo)

LTX-Video support for ComfyUI.

**Why it matters here:** A much faster video model family to compare against Wan for quick previews and iteration.

### [ATH-MaaS/Pixelle-Video](https://github.com/ATH-MaaS/Pixelle-Video)

Fully automated short-video engine.

**Why it matters here:** Orchestration of script, image, video, voice and assembly stages in one engine. Also relevant to: cutforge, adforge.

### [Tencent-Hunyuan/HunyuanVideo-1.5](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5)

Lightweight HunyuanVideo 1.5.

**Why it matters here:** Alternative open video model to benchmark against Wan 2.2 14B.
