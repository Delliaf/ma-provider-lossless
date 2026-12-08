# Compatibility and catalog checks

- **Version:** Lossless.am Music Assistant provider `0.3.1`
- **Provider domain:** `subscription_music_dev` (intentionally unchanged)
- **Repository:** `Delliaf/ma-provider-lossless`
- **Status:** standalone alpha provider. The provider stage describes maturity, not a Music Assistant server channel. No catalog submission or admission is represented here.

## What is prepared

- Standalone provider layout with one folder named for the manifest domain.
- Provider documentation, manifest documentation URL, icon, version metadata, and release notes.
- A CI workflow for locked dependency installation, lint, formatting, types, tests, and the Community Catalog reusable folder check on nightly and beta.
- Catalog submission is a separate manual action; CI and releases do not submit an application.

## Verified released baseline (v0.3.1)

- Pinned Linux runtime: **284 passed, 1 skipped, 3 subtests passed** in 31.29 seconds; no live account credentials were mounted.
- Ruff lint/format passed; mypy checked 34 source files. Codespell and offline frozen-lock consistency checks passed locally.
- The unchanged official Community Catalog `check-folder` code passed against this standalone tree in the compatible pinned Linux runtime.
- The pre-publication review's cache-invalidation race was reproduced by eight failing regression cases, then fixed with generation-separated cache fills. Ten added cases cover late results, overlapping refreshes, cancellation, and draining. The earlier wording implying cross-source best-copy selection was removed from the README; search preserves source identity and service ordering instead.
- A second API review found that catalogue-playlist completeness markers were not checked. Twelve regression cases reproduced silent truncation for both sources; all fourteen new negative/positive cases pass with the shared completeness validator. Paged responses are rejected until pagination is implemented. No additional HTTP/authentication defect was substantiated by that static review; the full Linux suite provides the executable validation.

## Account-setup development

The account-setup changes add email/password exchange, direct manual-token entry, and retention of an existing session alongside JSON import. Validation covers synthetic local HTTP responses and Music Assistant's real setup/encryption engine. Successful login against an actual account remains a separate acceptance check; the website's login request is not an official third-party API contract. Automated Telegram authorization is not implemented: an authenticated page capture is sufficient for session import but does not establish a callback/token-transfer protocol.

See the current pull request and CI results for validation of these changes rather than applying the released baseline's test counts to a newer tree.

## Remaining gates

- Channel-specific import/load results are reported by the [CI workflow](https://github.com/Delliaf/ma-provider-lossless/actions/workflows/ci.yml). The pinned-runtime folder check alone is not proof of channel compatibility. Stable server support is not assumed.
- Catalog admission requires a published semantic-version GitHub release. Check the [releases](https://github.com/Delliaf/ma-provider-lossless/releases) for available artifacts; project metadata alone is not a release.
- Domain availability must be checked against the live Community Catalog registry/reserved-domain data at submission time.
- Catalog maintainers have not reviewed or admitted this provider.

## Release and submission stop gates

Before a release or submission, rerun the current official requirements and folder checker, verify the release archive and domain availability, and obtain explicit approval for that action. Repository publication does not authorize creating a tag, release, catalog issue, or changing a live Music Assistant server.

## Layout and reference providers

The provider follows the [official template](https://github.com/music-assistant/community-provider-template): one domain-named provider folder, English manifest/setup texts, a drawing-only SVG icon, an open-source license, a pinned Linux development runtime, and independent tests. `provides` declares artist/album/track/playlist discovery capabilities; the Python provider declares actual runtime features.

Presentation, support links, and manifest structure were also compared with [hearthis.at](https://github.com/HearthisAt/hearthis-musicassistant), [Fabel](https://github.com/pissten/music-assistant-fabel), and the [QQ Music manifest](https://github.com/music-assistant/unmaintained-providers/blob/main/providers/qqmusic/manifest.json). These are examples, not a substitute for the current catalog requirements.

The historical domain `subscription_music_dev` is intentionally retained to preserve existing configurations and library mappings. It is an internal identifier, not the public provider name or project package name.

## References

- [Music Assistant Community Catalog](https://github.com/music-assistant/community-catalog)
- [Catalog requirements](https://github.com/music-assistant/community-catalog/blob/main/MAINTAINING.md#what-a-provider-needs)
- [Provider development guide](https://contributors.music-assistant.io/providers/building-a-provider/)
