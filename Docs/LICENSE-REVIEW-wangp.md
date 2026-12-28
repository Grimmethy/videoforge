# WanGP license review

Status: open
Review date: 2026-12-26

## Open question

The finding reads (verbatim): "license ambiguity in deepbeepmeep/WanGP, with the Tencent HY-WORLD 2.0 Community License and WanGP's license both possibly applying."

It is not yet known which license governs any code, model or asset taken from WanGP, or whether the two licenses are compatible with each other.

## Candidates

- (a) **Tencent HY-WORLD 2.0 Community License.** The text of this license is NOT in this repo. It has not been fetched or reviewed here.
- (b) **WanGP's license.** This lives upstream in deepbeepmeep/WanGP, not in this repo. The upstream license file must be checked when the human reviews this question.

## Compatibility

Compatibility between candidate (a) and candidate (b) is undetermined. No analysis has been done.

## WanGP entry

- **deepbeepmeep/WanGP** (https://github.com/deepbeepmeep/WanGP): license status is unresolved. Candidates (a) and (b) above both may apply. Referenced in `Docs/REFERENCES.md` under the WanGP heading.

## Repo facts

- No WanGP source and no HY-WORLD source is present in this repo.
- No root `LICENSE` file exists in this repo.
- `package.json` declares `"license": "MIT"`. This covers only this repo's own code and does not settle the WanGP or HY-WORLD question.
- `Docs/REFERENCES.md:26` is the WanGP reference entry.
- `Docs/REFERENCES.md:44` is the HunyuanVideo-1.5 entry (Tencent-Hunyuan/HunyuanVideo-1.5). It is NOT HY-WORLD.
- A repo-wide search for `HY-WORLD` returns no hits.

## Human decisions

1. Which license governs WanGP code, if any is reused.
2. Whether the HY-WORLD 2.0 Community License and WanGP's license are compatible.
3. Whether to obtain the upstream license texts (WanGP and HY-WORLD 2.0) and record them in a linked file.

## Gate

No WanGP or HY-WORLD code reuse may happen until:
- a linked file records the decisions above, and
- a human approves those decisions in writing.

License text must not be pasted into this document.
