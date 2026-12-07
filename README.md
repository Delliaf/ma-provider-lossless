# Lossless.am for Music Assistant

External Music Assistant music provider for searching and streaming items from Lossless.am. This standalone repository keeps the existing provider domain, `subscription_music_dev`, for compatibility with saved Music Assistant configurations.

## What the provider offers

- Search tracks, albums, and artists across Yandex Music and Zvuk by default, or select one source in provider settings. Search prefers the best available copy without requiring a quality filter to return a match.
- Resolve and stream the exact source-qualified item returned by search; separate `(source, id)` identities prevent same-title items from different catalogs being conflated.
- Expose the account's saved tracks, albums, artists, and playlists through Music Assistant's native library interfaces. Saved-library reads do not import editorial discovery results or edit the service account's collection.
- Show the service's current **New** and **Popular** discovery collections through Music Assistant's native recommendation/browse interfaces. These are discovery results, not saved library items.
- Use the service's supported quality selection; the provider does not locally transcode audio. The service determines the actual format and quality available for a selected copy.

This describes the adapter implementation, not a claim that every service account, region, device, or stream format has been independently validated. Music Assistant's own players and decoder handle playback.

## Setup and private session import

The provider uses a session supplied by the account owner. It does not automate a login or include a password/API-key login flow. Never commit a HAR, session JSON, cookie, token, signed audio URL, or other account secret.

1. Sign in to your own account at [Lossless.am](https://lossless.am/auth).
2. If you need to capture your own session, save a HAR locally. HAR files contain credentials and must remain private.
3. Convert the HAR locally to the minimal session JSON with the repository script, writing the result **outside the checkout**:

   ```sh
   python scripts/import_lossless_har.py /private/owner.har --output /private/session-import.json
   ```

4. In Music Assistant's Lossless.am provider setup, paste the generated minimal JSON into the protected session field. An optional User-Agent can be configured separately.

The importer works offline on the HAR you provide; it does not read a browser profile or contact Lossless.am. It does not print cookies or overwrite an existing output file. Supported session fields are `jwt_access`, optional `jwt_refresh`, and `has_session`; never share the HAR or generated JSON. Without a refresh cookie, an expired access session must be replaced by the owner.

Source selection is implemented through the service's account-level search preference. While searching a selected source the provider temporarily changes that preference and restores it before returning; this can briefly be visible on the account's website. The in-process operations are coordinated, but other browsers or servers are outside that coordination. The New and Popular collections reflect the account's current service source, not a guaranteed combination of sources.

## Development and checks

Use the pinned Music Assistant server revision and Linux runtime used by the template. Do not run these checks with a live account session:

```sh
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run codespell
uv run pytest
```

Tests use fixtures and local test servers; they must not require private session data. The GitHub workflow runs dependency synchronization, static checks, the complete test suite, and the catalog's reusable folder check. Workflow configuration is not evidence that CI or catalog admission has run or passed.

## Readiness and release drafts

See [catalog readiness](docs/catalog-readiness.md), [0.3.1 release notes draft](docs/releases/0.3.1.md), and the [submission draft](docs/submission-draft.md). They are preparation documents only: this repository has not thereby published a release or been accepted into the Community Catalog. Service-policy eligibility and maintainer admission are not asserted here; no legal or policy audit is claimed.

## Safety boundaries

The provider is intended to access the account owner's authorized session. It does not attempt to bypass account access, subscription, region, stream limits, or copy protection; it does not archive service audio; and it must not expose service audio addresses outside Music Assistant. Use only a session you are authorized to use and follow applicable service terms. This repository does not make a legal determination about the service or the user's rights.

## License

See [LICENSE](LICENSE).
