<p align="center">
  <img src="docs/assets/logo.png" width="96" height="96" alt="Lossless.am sound-wave logo">
</p>

<h1 align="center">Lossless.am for Music Assistant</h1>

<p align="center">Search your music. Keep your library. Play through Music Assistant.</p>

<p align="center">
  <a href="https://github.com/Delliaf/ma-provider-lossless/actions/workflows/ci.yml"><img src="https://github.com/Delliaf/ma-provider-lossless/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="Apache-2.0 license"></a>
  <img src="https://img.shields.io/badge/status-alpha-orange" alt="Alpha provider">
  <img src="https://img.shields.io/badge/python-3.14%2B-blue" alt="Python 3.14 or newer">
</p>

An unofficial, standalone [Music Assistant](https://music-assistant.io) music provider for [Lossless.am](https://lossless.am). Search its Yandex Music and Zvuk catalogues, browse your saved music, and listen through your Music Assistant players.

**Status:** alpha. This provider is experimental and its service API may change. It is not yet listed in the Community Catalog, and no catalog submission has been sent. This is a music-source provider, not a Home Assistant integration or add-on.

## Features

- **Two-source search:** search both catalogues or choose one in provider settings. Tracks, albums, and artists keep their original source-qualified identities.
- **Native library:** synchronize saved tracks, albums, artists, and playlists with Music Assistant.
- **Discovery:** browse New, Popular, and available playlist collections without adding them to your saved library.
- **Playback quality:** select the service's maximum, lossless, or MP3 quality mode. The service determines the format available for each track; this provider does not transcode audio itself.
- **Artwork:** expose thumbnails directly in track lists as well as album metadata.
- **Account connection:** sign in with email/password, enter session tokens manually, or import your own session JSON. Renew the session automatically when a refresh cookie is available.


Saved-library support is read-only: it does not add, remove, or edit your collections on the service.

## Installation and setup

### Before you start

You need your own valid Lossless.am account and a Music Assistant build with external-provider and setup-flow support. Do not copy this provider into an unrelated stable server installation. See the [compatibility notes](docs/catalog-readiness.md).

### Try it in a separate development server

On Linux, install [uv](https://docs.astral.sh/uv/) and ffmpeg 8 or newer, then:

```sh
git clone https://github.com/Delliaf/ma-provider-lossless.git
cd ma-provider-lossless
uv sync --frozen
./scripts/run.sh
```

Open `http://localhost:8095`, finish Music Assistant onboarding, and add **Lossless.am** under **Settings → Music sources**. The development server keeps its data in `.data/`; do not share that directory with an existing server. On a remote host, use a private SSH tunnel rather than exposing onboarding publicly.

If your Music Assistant DEV image offers **Provider repository**, you can use `Delliaf/ma-provider-lossless@main` there instead. That option is specific to supporting DEV builds; it is not Community Catalog installation. See the [official provider guide](https://contributors.music-assistant.io/providers/building-a-provider/).

### Connect your account

Choose a connection method in the provider's setup wizard:

- **Sign in with email and password:** connects directly to Lossless.am using the website's current login endpoint. Only the resulting session is stored; the password and email are not saved. This is an experimental alpha integration, not an official service API contract. Use HTTPS or a trusted protected connection to your Music Assistant server.
- **Enter session tokens manually:** paste `jwt_access`, optionally `jwt_refresh`, and the exact User-Agent of the browser that created that session. Without a refresh token, renewal is unavailable.
- **Import session JSON:** use the offline HAR importer below. Existing configurations can keep their current session without re-entering secrets.

**Telegram:** automated Telegram authorization is not implemented. Sign in through Telegram on the service's website, then use manual tokens or session JSON. Merely opening the website cannot transfer its HttpOnly cookies to Music Assistant.

Never commit a HAR, session JSON, cookie, token, signed audio URL, or other account secret. To import an existing session:

1. Sign in to your own account at [Lossless.am](https://lossless.am/auth).
2. If you need to capture your own session, save a HAR locally. HAR files contain credentials and must remain private.
3. Convert the HAR locally to the minimal session JSON with the repository script, writing the result **outside the checkout**:

   ```sh
   uv run --no-project --python 3.14 scripts/import_lossless_har.py /private/owner.har --output /private/session-import.json
   ```

4. In Music Assistant's Lossless.am provider setup, choose **Import session JSON** and paste the generated minimal JSON into the protected session field. An optional User-Agent can be configured separately.

The importer needs Python 3.14 and works offline on the HAR you provide; it does not read a browser profile or contact Lossless.am. It does not print cookies or overwrite an existing output file. Keep both files outside this checkout and never attach them to an issue. See the [setup guide](docs/setup.md) for capture requirements, renewal, and troubleshooting.

## Source selection and limitations

- Source-specific search temporarily changes the service's account-wide search preference, then restores it. Operations inside this provider are coordinated; another browser or server using the same account is not part of that lock.
- New and Popular reflect the account's current service source, not a guaranteed combination of both catalogues. Additional sections are supported only when they use an understood response format.
- Without a refresh cookie, an expired access session must be replaced manually. Changing the session's User-Agent requires importing a compatible bundle.
- Catalogue-playlist pagination is not implemented. Responses advertising partial or paged data are rejected rather than presented as a complete playlist.
- Availability, quality, and seek support depend on the exact service response and stream format. Matching titles from different sources are not treated as the same item.

## Development

The project follows the [official community provider template](https://github.com/music-assistant/community-provider-template). The exact Music Assistant revision is pinned in `pyproject.toml` and `uv.lock`.

```sh
uv sync --frozen
uv run ruff check --no-fix .
uv run ruff format --check .
uv run mypy
uv run codespell
uv run pytest
```

Tests use synthetic fixtures and local HTTP servers; no account secrets are required. CI runs the same suite and the catalog's own manifest/dependency/load checker in the selected server images. See [Contributing](CONTRIBUTING.md) and [compatibility and catalog checks](docs/catalog-readiness.md).

## Support

- [Report a bug](https://github.com/Delliaf/ma-provider-lossless/issues/new?template=bug_report.yml)
- [Request a feature](https://github.com/Delliaf/ma-provider-lossless/issues/new?template=feature_request.yml)
- [Report a security issue privately](SECURITY.md)

Include the Music Assistant version, selected source mode, and a minimal reproduction. Redact logs; never share session JSON, HAR files, cookies, or signed audio URLs.

## License

[Apache-2.0](LICENSE). Based on the Music Assistant community provider template. This project is not affiliated with or endorsed by Lossless.am, Yandex Music, Zvuk, or Music Assistant.
