# Provider catalog readiness (local draft)

**Candidate:** Lossless.am Music Assistant provider, version `0.3.1`  
**Provider domain:** `subscription_music_dev` (intentionally unchanged)  
**Repository:** `Delliaf/ma-provider-lossless`  
**Status:** local preparation only; no publication, release, catalog submission, or maintainer decision is represented here.

## What is prepared

- Standalone provider layout with one folder named for the manifest domain.
- Provider documentation, manifest documentation URL, icon, version metadata, and a release-note draft.
- A CI workflow for frozen dependency installation, lint, formatting, types, tests, and the Community Catalog reusable folder check.
- A submission text draft that is not sent.

## Verified local candidate

- Pinned Linux runtime: **260 passed, 1 skipped, 3 subtests passed** in 32.32 seconds; no live account credentials were mounted.
- Ruff lint/format passed; mypy checked 34 source files. Codespell and offline frozen-lock consistency checks passed locally.
- The unchanged official Community Catalog `check-folder` code passed against this standalone tree in the compatible pinned Linux runtime.

## Remaining gates

- Channel-specific import/load validation still needs the actual selected channel image. The pinned-runtime folder check is not proof of beta-channel compatibility, and a checked-in workflow is not a successful GitHub Actions run.
- No public Git remote, published semantic release, or GitHub release archive has been created or verified. The version in project metadata is not itself a published release.
- Domain availability must be checked against the live Community Catalog registry/reserved-domain data at submission time.
- Catalog maintainers have not reviewed or admitted this provider.

## Release and submission stop gates

Before any external action, an authorized publisher should rerun the current official requirements and folder checker, verify the release archive and the domain's availability, complete required review, and obtain explicit publication authorization. Do not treat this draft as approval to push, tag, release, open an issue, or change a live Music Assistant server.

## References

- [Music Assistant Community Catalog](https://github.com/music-assistant/community-catalog)
- [Catalog requirements](https://github.com/music-assistant/community-catalog/blob/main/MAINTAINING.md#what-a-provider-needs)
- [Provider development guide](https://contributors.music-assistant.io/providers/building-a-provider/)
