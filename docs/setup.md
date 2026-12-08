# Account setup

## Requirements

Use your own valid Lossless.am account and a Music Assistant build that supports external providers and setup flows. This repository is not yet a Community Catalog entry. See the [README](../README.md) for running a separate development server.

## Choose a connection method

Add **Lossless.am** under **Settings → Music sources**. The first step offers:

### Email and password

Choose **Sign in with email and password**, then enter the email and password configured on your Lossless.am account. The provider sends one login request directly to the service, obtains a complete session-cookie pair, and activates the provider using that session. Email and password are not persisted in provider settings. The login request does not follow redirects, and a rejected or incomplete response cannot replace a working session. Rate-limit responses introduce a cooldown rather than automatic retries.

This alpha implementation follows the first-party website's current login request; it is not an official third-party authentication API. A successful live account login must be checked in your environment. Use HTTPS or a trusted protected channel when entering a password into Music Assistant. Do not send passwords in chat or issue reports.

### Manual session tokens

Choose **Enter session tokens manually** and enter:

- **Access token:** the `jwt_access` cookie value, without `Bearer` or `jwt_access=`.
- **Refresh token:** the `jwt_refresh` cookie from the same session; optional, but needed for renewal.
- **Session User-Agent:** the exact browser User-Agent belonging to these cookies.

The provider validates these fields and stores one session bundle in Music Assistant's encrypted setup data. It does not expose tokens as ordinary configurable options. Never mix cookies from different sessions.

### Telegram accounts

Automatic Telegram authorization is not available in this version. Opening the service login page does not transfer its cookies to Music Assistant. Sign in through Telegram at [Lossless.am](https://lossless.am/auth), then use manual tokens or the local HAR-to-JSON import below. This is explicitly a manual session transfer, not an OAuth callback flow.

For investigating a login protocol, the capture must start **before** login with **Network → Preserve log** enabled and include the redirect/popup chain and session-issuing response. An authenticated page-only HAR is sufficient for session import but does not describe the login protocol. Do not publish either type of capture.

### Existing configurations

During reconfiguration, **Keep the existing session** is the default. It preserves the saved session and native device identity without displaying credentials or making another password-login request. A replacement is saved only after activation succeeds.

## Capture a private HAR

1. Sign in at [lossless.am](https://lossless.am/auth) in your own browser.
2. Open the browser's developer tools and its Network panel. Capture a normal authenticated page request to Lossless.am, then save the network log locally as a HAR.
3. The export must include the session cookies and User-Agent. Browsers may redact sensitive headers by default; a sanitized HAR without those cookies cannot be imported. Use the browser's local export option for sensitive headers only when you understand that the file contains account credentials.
4. Store the file outside the repository. Do not upload it, paste it into Music Assistant, or attach it to a support request.

Only requests to the exact HTTPS Lossless.am origin are used. The importer does not read your browser profile or contact the service.

## Import the minimal bundle

From the cloned repository, with uv installed:

```sh
uv run --no-project --python 3.14 scripts/import_lossless_har.py /private/owner.har --output /private/session-import.json
```

Replace both paths with your own private locations outside this checkout. The importer requires Python 3.14; `--no-project` avoids installing the full Music Assistant development environment for this operation. It refuses to overwrite an existing output file and does not print cookies.

Open the resulting JSON locally. In Music Assistant, add **Lossless.am** under **Settings → Music sources**, choose **Import session JSON**, and paste the JSON into the protected session field. The optional User-Agent override must match the session you imported.

The bundle contains only the required session fields and browser identity. It is still a credential, not a harmless diagnostic file. Keep the HAR and bundle private and remove copies you no longer need.

## Session renewal

When the imported session includes a refresh cookie, the provider can renew it and persist the updated session in Music Assistant's private data directory. Without a refresh cookie, an expired access session must be replaced manually. Importing another session or changing the User-Agent is an explicit reconfiguration action.

## Troubleshooting

- **No supported cookies found:** confirm that the HAR contains an authenticated request to the exact Lossless.am HTTPS origin and that the browser did not sanitize its cookies. HttpOnly cookies are not available through `document.cookie`.
- **Output already exists:** choose a new private output path. Do not overwrite an existing working bundle without reviewing it.
- **Session rejected:** verify the same account works on the website, then capture a fresh session with its matching User-Agent. Do not repeatedly retry a rejected session.
- **A source returns fewer results:** catalogues differ; try both-source search. Source-qualified copies are intentionally separate.
- **New or Popular shows one source:** discovery follows the account's current source preference; it is not guaranteed to merge both catalogues.
- **Old list artwork is missing:** first reload the view and check a fresh provider list. Pre-existing Music Assistant library rows may still hold older metadata; do not delete the library to repair a thumbnail. Include the affected view and server version in a redacted bug report.

For help, [open an issue](https://github.com/Delliaf/ma-provider-lossless/issues). Never include the HAR, bundle, cookies, or audio URLs.
