# Contributing

Thank you for helping improve Lossless.am for Music Assistant.

## Report an issue

Use the issue templates and include the exact Music Assistant version, selected source mode, reproduction steps, and redacted logs. Check existing issues first. Never upload a HAR, session bundle, cookie, token, or signed audio URL. Security reports belong in the private channel described in [SECURITY.md](SECURITY.md).

## Development environment

Use Linux, uv, Python 3.14 or newer, and ffmpeg 8 or newer. The exact server revision and tooling are locked in `pyproject.toml` and `uv.lock`:

```sh
uv sync --frozen
./scripts/run.sh
```

The development server stores its configuration and library in `.data/`. Keep it separate from an existing Music Assistant installation. No account is needed for the automated tests. The test HTTP transport rejects non-loopback targets before DNS, so a missed service mock cannot send fixture credentials to the real login endpoint. Keep this guard enabled and use local HTTP servers or synthetic transport responses for new tests; it is not a general socket firewall.

## Before opening a pull request

```sh
uv run ruff check --no-fix .
uv run ruff format --check .
uv run mypy
uv run codespell
uv run pytest
```

Add a regression test for behavior changes. Follow the server's async patterns and Sphinx docstrings; never block the event loop. Explain non-obvious decisions rather than narrating straightforward code.

Preserve source-qualified item identities and the provider domain `subscription_music_dev`. Saved-library generators must return saved items only, not discovery collections. Keep service requests throttled and cached; respect Retry-After, cancellation, and shutdown. Store runtime state in the server's data directory, never in the provider folder. Do not expose service audio addresses in media metadata or add audio export/download functionality.

Do not change the pinned server or regenerate unrelated dependencies without explaining why. The manifest's `provides` field describes unconditional discovery capabilities; runtime features remain declared by the provider code.

The GitHub workflow includes the Community Catalog's reusable checks. A successful load check is not a real-account playback test or catalog admission.

## Scope and releases

Keep pull requests focused and update the documentation when behavior changes. Provider publication, GitHub releases, catalog submissions, and live-server deployment are separate actions. Do not trigger them as part of an unrelated change.
