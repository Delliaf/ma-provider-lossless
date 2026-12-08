"""Connect an owner account without persisting or rendering its login password."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from uuid import uuid4

from music_assistant_models.config_entries import ConfigEntry, ConfigValueOption, ConfigValueType
from music_assistant_models.enums import ConfigEntryType

from music_assistant.models.setup_flow import SetupFlowError

from .credentials import Credentials, parse_session_bundle
from .password_login import PasswordLoginError, login_with_password
from .provider import (
    CONF_CLIENT_FILE,
    CONF_DEVICE_ID,
    CONF_SESSION_FILE,
    CONF_SESSION_JSON,
    CONF_USER_AGENT,
)

if TYPE_CHECKING:
    from music_assistant.models.setup_flow import SetupSession

CONF_AUTH_METHOD = "auth_method"
CONF_EMAIL = "email"
CONF_PASSWORD = "password"  # noqa: S105 - form field identifier, not a credential
CONF_ACCESS_TOKEN = "jwt_access"  # noqa: S105 - form field identifier, not a credential
CONF_REFRESH_TOKEN = "jwt_refresh"  # noqa: S105 - form field identifier, not a credential
_PASSWORD = CONF_PASSWORD
_TOKENS = "tokens"
_JSON = "session_json"
_KEEP = "keep"
_SETUP_KEYS = {
    CONF_DEVICE_ID,
    CONF_SESSION_JSON,
    CONF_USER_AGENT,
    CONF_SESSION_FILE,
    CONF_CLIENT_FILE,
}
_LOGIN_ERRORS = {
    "lossless_login_invalid_input",
    "lossless_login_rejected",
    "lossless_login_throttled",
    "lossless_login_unavailable",
    "lossless_login_incomplete",
}


def _method_entries(*, can_keep: bool) -> list[ConfigEntry]:
    options = [
        ConfigValueOption(_PASSWORD, "Sign in with email and password"),
        ConfigValueOption(_TOKENS, "Enter session tokens manually"),
        ConfigValueOption(_JSON, "Import session JSON"),
    ]
    if can_keep:
        options.insert(0, ConfigValueOption(_KEEP, "Keep the existing session"))
    return [
        ConfigEntry(
            key=CONF_AUTH_METHOD,
            type=ConfigEntryType.STRING,
            required=True,
            default_value=_KEEP if can_keep else _PASSWORD,
            options=options,
            label="Connection method",
            description=(
                "Password login connects directly to Lossless.am without saving your password. "
                "For an account signed in through Telegram, import its session tokens or JSON. "
                "Opening the website does not automatically transfer its session to Music Assistant."
            ),
        )
    ]


def _credential_entries(method: str, *, can_keep: bool) -> list[ConfigEntry]:
    if method == _PASSWORD:
        return [
            ConfigEntry(
                key=CONF_EMAIL,
                type=ConfigEntryType.STRING,
                required=True,
                label="Lossless.am email",
                description="The email address configured on your own Lossless.am account.",
            ),
            ConfigEntry(
                key=CONF_PASSWORD,
                type=ConfigEntryType.SECURE_STRING,
                required=True,
                label="Lossless.am password",
                description=(
                    "Sent only to Lossless.am to create a session; never saved in provider settings. "
                    "Use HTTPS or a trusted protected connection to your Music Assistant server."
                ),
            ),
        ]
    if method == _TOKENS:
        return [
            ConfigEntry(
                key=CONF_ACCESS_TOKEN,
                type=ConfigEntryType.SECURE_STRING,
                required=True,
                label="Access token (jwt_access)",
                description="Paste the cookie value only, without its name or a Bearer prefix.",
            ),
            ConfigEntry(
                key=CONF_REFRESH_TOKEN,
                type=ConfigEntryType.SECURE_STRING,
                required=False,
                label="Refresh token (jwt_refresh)",
                description=(
                    "Optional, but required for automatic renewal. Use the token from the same "
                    "session as the access token; do not combine different sessions."
                ),
            ),
            ConfigEntry(
                key=CONF_USER_AGENT,
                type=ConfigEntryType.STRING,
                required=True,
                label="Session User-Agent",
                description="The exact User-Agent of the browser that created this session.",
            ),
        ]
    return [
        ConfigEntry(
            key=CONF_SESSION_JSON,
            type=ConfigEntryType.SECURE_STRING,
            required=not can_keep,
            label="Lossless.am session JSON",
            description=(
                "Sign in to your own account at https://lossless.am/auth in your browser. "
                "This is manual login, not an automatic transfer to Music Assistant. "
                "If you export a HAR, run scripts/import_lossless_har.py locally and paste "
                "only the minimal session JSON here, never the HAR itself. The browser console "
                "cannot read HttpOnly cookies. Leave blank to keep an existing session."
            ),
        ),
        ConfigEntry(
            key=CONF_USER_AGENT,
            type=ConfigEntryType.STRING,
            required=False,
            label="User-Agent override",
            description=(
                "Optional with a new session. Leave blank to use the User-Agent in the JSON; "
                "a User-Agent is required in one of these two places."
            ),
        ),
    ]


def _serialize_credentials(credentials: Credentials) -> str:
    data = {
        "jwt_access": credentials.access_token,
        "has_session": credentials.has_session,
        "user_agent": credentials.user_agent,
    }
    if credentials.refresh_token is not None:
        data["jwt_refresh"] = credentials.refresh_token
    return json.dumps(data)


async def _candidate(
    values: dict[str, ConfigValueType],
    submitted: dict[str, ConfigValueType],
    method: str,
    *,
    can_keep: bool,
) -> dict[str, ConfigValueType]:
    agent = submitted.get(CONF_USER_AGENT)
    bundle: ConfigValueType
    if method == _PASSWORD:
        credentials = await login_with_password(
            submitted.get(CONF_EMAIL), submitted.get(CONF_PASSWORD)
        )
        bundle = _serialize_credentials(credentials)
        agent = None
    elif method == _TOKENS:
        data: dict[str, ConfigValueType] = {
            "jwt_access": submitted.get(CONF_ACCESS_TOKEN),
            "user_agent": agent,
        }
        refresh = submitted.get(CONF_REFRESH_TOKEN)
        if refresh not in (None, ""):
            data["jwt_refresh"] = refresh
        bundle = json.dumps(data)
    else:
        bundle = submitted.get(CONF_SESSION_JSON)
        if bundle is None or (isinstance(bundle, str) and not bundle.strip()):
            if not can_keep or (
                agent is not None and (not isinstance(agent, str) or agent.strip())
            ):
                raise ValueError("lossless_session_required")
            return dict(values)
    parse_session_bundle(bundle, agent)
    assert isinstance(bundle, str)
    candidate = {
        key: value
        for key, value in values.items()
        if key not in {CONF_SESSION_FILE, CONF_CLIENT_FILE}
    }
    candidate[CONF_SESSION_JSON] = bundle
    candidate[CONF_USER_AGENT] = agent if isinstance(agent, str) else ""
    return candidate


def _method_allowed(value: object, *, can_keep: bool) -> bool:
    return isinstance(value, str) and (
        value in {_PASSWORD, _TOKENS, _JSON} or (value == _KEEP and can_keep)
    )


def _clear_secrets(submitted: dict[str, ConfigValueType]) -> None:
    for key in (
        CONF_EMAIL,
        CONF_PASSWORD,
        CONF_ACCESS_TOKEN,
        CONF_REFRESH_TOKEN,
        CONF_SESSION_JSON,
    ):
        submitted.pop(key, None)


async def run_setup(session: SetupSession) -> None:
    """Select a connection method and commit only an accepted session, never credentials."""
    values: dict[str, ConfigValueType] = (
        {CONF_DEVICE_ID: str(uuid4())}
        if session.context.kind == "setup"
        else {key: value for key, value in session.context.setup_data.items() if key in _SETUP_KEYS}
    )
    can_keep = bool(
        values.get(CONF_SESSION_JSON)
        or (values.get(CONF_SESSION_FILE) and values.get(CONF_CLIENT_FILE))
    )
    method_errors: dict[str, str | SetupFlowError] | None = None
    while True:
        selection = await session.form(
            _method_entries(can_keep=can_keep),
            step_id="auth_method",
            last_step=False,
            errors=method_errors,
        )
        method = selection.get(CONF_AUTH_METHOD)
        if not _method_allowed(method, can_keep=can_keep):
            method_errors = {CONF_AUTH_METHOD: "lossless_auth_method_invalid"}
            continue
        assert isinstance(method, str)
        if method == _KEEP:
            try:
                await session.finish(dict(values))
            except SetupFlowError:
                method_errors = {"base": "lossless_session_rejected"}
                continue
            return
        errors: dict[str, str | SetupFlowError] | None = None
        while True:
            submitted = await session.form(
                _credential_entries(method, can_keep=can_keep),
                step_id=method,
                last_step=True,
                errors=errors,
            )
            try:
                candidate = await _candidate(values, submitted, method, can_keep=can_keep)
            except PasswordLoginError as err:
                errors = {
                    "base": err.error_key
                    if err.error_key in _LOGIN_ERRORS
                    else "lossless_login_unavailable"
                }
                continue
            except ValueError, TypeError, RecursionError:
                errors = {
                    CONF_SESSION_JSON if method == _JSON else "base": (
                        "lossless_session_invalid" if method == _JSON else "lossless_tokens_invalid"
                    )
                }
                continue
            finally:
                _clear_secrets(submitted)
            try:
                await session.finish(candidate)
            except SetupFlowError:
                errors = {"base": "lossless_session_rejected"}
            else:
                return
