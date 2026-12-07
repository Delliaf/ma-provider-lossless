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

## Gates not established by this draft

- A complete Linux run of the pinned project checks has not been performed as part of this local preparation. Windows is not the supported Music Assistant runtime; the parent task owner is to run the full suite in the intended Linux environment.
- The official `check-folder` result and channel-specific import/load validation remain to be run. A checked-in workflow is not a successful workflow run.
- No public Git remote, semantic release artifact, or release archive has been created or verified. The version in project metadata is not itself a published release.
- Domain availability must be checked against the live Community Catalog registry/reserved-domain data at submission time.
- Catalog maintainers have not reviewed or admitted this provider. Service-policy eligibility and authorization to offer the service's catalog have not been established here; no legal or policy investigation or conclusion is claimed.

## Release and submission stop gates

Before any external action, an authorized publisher should rerun the current official requirements and folder checker, verify the release archive and the domain's availability, complete required review, and obtain explicit publication authorization. Do not treat this draft as approval to push, tag, release, open an issue, or change a live Music Assistant server.

## References

- [Music Assistant Community Catalog](https://github.com/music-assistant/community-catalog)
- [Catalog requirements](https://github.com/music-assistant/community-catalog/blob/main/MAINTAINING.md#what-a-provider-needs)
- [Provider development guide](https://contributors.music-assistant.io/providers/building-a-provider/)
