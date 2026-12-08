"""Exercise connection-method selection, manual tokens and password secrecy."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, Mock
from urllib.parse import urlsplit
from uuid import UUID

import aiohttp
import pytest
from aiohttp import web
from music_assistant_models.enums import ConfigEntryType, FlowStepType

from music_assistant.constants import CONF_PROVIDERS, ENCRYPT_SUFFIX
from subscription_music_dev import setup_flow
from subscription_music_dev.credentials import Credentials, parse_session_bundle
from subscription_music_dev.password_login import PasswordLoginError
from subscription_music_dev.provider import CONF_DEVICE_ID, CONF_SESSION_JSON, CONF_USER_AGENT
from subscription_music_dev.setup_flow import (
    CONF_ACCESS_TOKEN,
    CONF_AUTH_METHOD,
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_REFRESH_TOKEN,
    run_setup,
)
from tests import DOMAIN

if TYPE_CHECKING:
    from music_assistant_models.config_entries import ConfigValueType

    from music_assistant.mass import MusicAssistant

_ACCESS = "account-fixture.access.signature"
_REFRESH = "account-fixture.refresh.signature"
_AGENT = "Music Assistant account fixture"
_PASSWORD_VALUE = "synthetic-password-never-persist"  # noqa: S105 - synthetic fixture
_EMAIL_VALUE = "owner@example.invalid"
_DEVICE = "365623b6-f71d-4ed1-bb60-e4e108986119"
_SEED = json.dumps({"jwt_access": _ACCESS, "jwt_refresh": _REFRESH, "user_agent": _AGENT})


def _session(submissions: list[dict[str, Any]], previous: dict[str, Any] | None = None) -> Mock:
    return Mock(
        context=SimpleNamespace(
            kind="setup" if previous is None else "reconfigure", setup_data=previous or {}
        ),
        form=AsyncMock(side_effect=submissions),
        finish=AsyncMock(),
        external=AsyncMock(),
    )


async def test_manual_tokens_use_existing_validator_and_store_no_form_metadata() -> None:
    """Store one bounded bundle rather than separate secret options or an auth-method flag."""
    session = _session(
        [
            {CONF_AUTH_METHOD: "tokens"},
            {
                CONF_ACCESS_TOKEN: _ACCESS,
                CONF_REFRESH_TOKEN: _REFRESH,
                CONF_USER_AGENT: _AGENT,
                CONF_PASSWORD: "ignored",
                CONF_DEVICE_ID: _DEVICE,
            },
        ]
    )
    await run_setup(session)
    saved = session.finish.await_args.args[0]
    assert set(saved) == {CONF_DEVICE_ID, CONF_SESSION_JSON, CONF_USER_AGENT}
    credentials = parse_session_bundle(saved[CONF_SESSION_JSON], saved[CONF_USER_AGENT])
    assert credentials.access_token == _ACCESS
    assert credentials.refresh_token == _REFRESH
    assert credentials.user_agent == _AGENT
    assert UUID(saved[CONF_DEVICE_ID]).version == 4
    assert saved[CONF_DEVICE_ID] != _DEVICE
    fields = {entry.key: entry for entry in session.form.await_args.args[0]}
    for key in (CONF_ACCESS_TOKEN, CONF_REFRESH_TOKEN):
        assert fields[key].type == ConfigEntryType.SECURE_STRING
        assert fields[key].value is fields[key].default_value is None
    session.external.assert_not_awaited()


@pytest.mark.parametrize("refresh", [None, ""])
async def test_manual_access_without_refresh_is_explicitly_supported(refresh: object) -> None:
    """Access-only sessions remain supported without pretending renewal is available."""
    session = _session(
        [
            {CONF_AUTH_METHOD: "tokens"},
            {
                CONF_ACCESS_TOKEN: _ACCESS,
                CONF_REFRESH_TOKEN: refresh,
                CONF_USER_AGENT: _AGENT,
            },
        ]
    )
    await run_setup(session)
    saved = session.finish.await_args.args[0]
    assert parse_session_bundle(saved[CONF_SESSION_JSON]).refresh_token is None


@pytest.mark.parametrize("bad", ["Bearer invalid-token", "", "bad\r\nheader"])
async def test_invalid_manual_token_never_overwrites_previous_seed(bad: str) -> None:
    """A failed replacement is not saved or rendered into the next form."""
    previous = {CONF_SESSION_JSON: _SEED, CONF_DEVICE_ID: _DEVICE}
    session = _session(
        [
            {CONF_AUTH_METHOD: "tokens"},
            {CONF_ACCESS_TOKEN: bad, CONF_USER_AGENT: _AGENT},
            {CONF_ACCESS_TOKEN: _ACCESS, CONF_REFRESH_TOKEN: _REFRESH, CONF_USER_AGENT: _AGENT},
        ],
        previous,
    )
    await run_setup(session)
    session.finish.assert_awaited_once()
    assert session.finish.await_args.args[0][CONF_DEVICE_ID] == _DEVICE
    retry = session.form.await_args
    assert retry.kwargs["errors"] == {"base": "lossless_tokens_invalid"}
    assert all(entry.value is None for entry in retry.args[0])
    assert previous == {CONF_SESSION_JSON: _SEED, CONF_DEVICE_ID: _DEVICE}


async def test_password_exchange_never_saves_email_password_or_previous_extra_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only a validated cookie bundle reaches MA's persistence boundary."""
    login = AsyncMock(return_value=Credentials(_ACCESS, _AGENT, refresh_token=_REFRESH))
    monkeypatch.setattr(setup_flow, "login_with_password", login)
    previous = {
        CONF_SESSION_JSON: _SEED,
        CONF_DEVICE_ID: _DEVICE,
        CONF_PASSWORD: "obsolete",
        CONF_EMAIL: "obsolete@example.invalid",
    }
    session = _session(
        [
            {CONF_AUTH_METHOD: "password"},
            {CONF_EMAIL: _EMAIL_VALUE, CONF_PASSWORD: _PASSWORD_VALUE},
        ],
        previous,
    )
    await run_setup(session)
    login.assert_awaited_once_with(_EMAIL_VALUE, _PASSWORD_VALUE)
    saved = session.finish.await_args.args[0]
    assert set(saved) == {CONF_SESSION_JSON, CONF_DEVICE_ID, CONF_USER_AGENT}
    assert _PASSWORD_VALUE not in repr(saved)
    assert _EMAIL_VALUE not in repr(saved)
    assert saved[CONF_DEVICE_ID] == _DEVICE
    assert parse_session_bundle(saved[CONF_SESSION_JSON]).refresh_token == _REFRESH
    assert all(
        entry.value is None and entry.default_value is None
        for entry in session.form.await_args.args[0]
    )


async def test_password_error_is_static_and_does_not_replace_old_seed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A retry exposes neither a password nor a lower-level error body."""
    login = AsyncMock(
        side_effect=[
            PasswordLoginError("lossless_login_rejected"),
            Credentials(_ACCESS, _AGENT, refresh_token=_REFRESH),
        ]
    )
    monkeypatch.setattr(setup_flow, "login_with_password", login)
    previous = {CONF_SESSION_JSON: _SEED, CONF_DEVICE_ID: _DEVICE}
    session = _session(
        [
            {CONF_AUTH_METHOD: "password"},
            {CONF_EMAIL: _EMAIL_VALUE, CONF_PASSWORD: _PASSWORD_VALUE},
            {CONF_EMAIL: _EMAIL_VALUE, CONF_PASSWORD: "second-synthetic-password"},
        ],
        previous,
    )
    await run_setup(session)
    session.finish.assert_awaited_once()
    retry = session.form.await_args
    assert retry.kwargs["errors"] == {"base": "lossless_login_rejected"}
    assert _PASSWORD_VALUE not in repr(retry)
    assert all(entry.value is None for entry in retry.args[0])
    assert previous[CONF_SESSION_JSON] == _SEED


async def test_keep_existing_never_opens_a_secret_form_or_login(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The safe reconfigure default preserves identity and the selected seed."""
    login = AsyncMock()
    monkeypatch.setattr(setup_flow, "login_with_password", login)
    previous = {CONF_SESSION_JSON: _SEED, CONF_DEVICE_ID: _DEVICE}
    session = _session([{CONF_AUTH_METHOD: "keep"}], previous)
    await run_setup(session)
    session.finish.assert_awaited_once_with(previous)
    session.form.assert_awaited_once()
    login.assert_not_awaited()
    selector = session.form.await_args.args[0][0]
    assert selector.default_value == "keep"
    assert {option.value for option in selector.options} == {
        "keep",
        "password",
        "tokens",
        "session_json",
    }


@pytest.fixture
async def account_transport(
    aiohttp_server: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> list[dict[str, Any]]:
    """Route every provider HTTP request to a real local service, never the Internet."""
    device: dict[str, Any] = {}
    logins: list[dict[str, Any]] = []

    async def handler(request: web.Request) -> web.Response:
        path = request.path
        if path == "/api/auth/login":
            assert request.method == "POST"
            payload = await request.json()
            assert payload == {CONF_EMAIL: _EMAIL_VALUE, CONF_PASSWORD: _PASSWORD_VALUE}
            assert "Cookie" not in request.headers
            logins.append(payload)
            response = web.json_response({"success": True})
            response.set_cookie("jwt_access", _ACCESS, path="/", secure=True, httponly=True)
            response.set_cookie("jwt_refresh", _REFRESH, path="/", secure=True, httponly=True)
            response.set_cookie("has_session", "1", path="/")
            return response
        if path == "/api/me":
            assert request.cookies.get("jwt_access") == _ACCESS
            assert "jwt_refresh" not in request.cookies
            return web.json_response({"user": {"id": 7, "alternative_search": False}})
        if path == "/api/me/library":
            return web.json_response(
                {"artists": [], "albums": [], "playlists": [], "user_playlists": []}
            )
        if path == "/api/me/playlists/liked":
            return web.json_response({"tracks": []})
        if path.startswith("/api/devices/"):
            if request.method == "PUT":
                device.update(await request.json())
            if not device:
                return web.Response(status=404)
            return web.json_response({"device": {**device, "device_id": path.rsplit("/", 1)[-1]}})
        raise AssertionError("Unexpected HTTP in native account-setup fixture")

    app = web.Application()
    app.router.add_route("*", "/{tail:.*}", handler)
    server = await aiohttp_server(app)
    original_request = aiohttp.ClientSession._request  # noqa: SLF001 - intercept the real HTTP transport

    async def local_request(
        client: aiohttp.ClientSession, http_method: str, url: Any, **kwargs: Any
    ) -> Any:
        parts = urlsplit(str(url))
        assert parts.hostname == "lossless.am", "Unexpected network target in setup fixture"
        return await original_request(client, http_method, server.make_url(parts.path), **kwargs)

    monkeypatch.setattr(aiohttp.ClientSession, "_request", local_request)
    return logins


@pytest.mark.parametrize("method", ["password", "tokens"])
async def test_native_engine_stores_only_encrypted_session_and_keeps_reconfiguration(
    account_transport: list[dict[str, Any]],
    mass: MusicAssistant,
    method: str,
) -> None:
    """Exercise the full password HTTP exchange and MA engine against a local service."""
    logins = account_transport
    start = await mass.config.setup_provider(DOMAIN)
    await mass.config.submit_setup_flow(start.flow_id, {CONF_AUTH_METHOD: method})
    form_values: dict[str, ConfigValueType]
    if method == "password":
        form_values = {CONF_EMAIL: _EMAIL_VALUE, CONF_PASSWORD: _PASSWORD_VALUE}
    else:
        form_values = {
            CONF_ACCESS_TOKEN: _ACCESS,
            CONF_REFRESH_TOKEN: _REFRESH,
            CONF_USER_AGENT: _AGENT,
        }
    finish = await mass.config.submit_setup_flow(start.flow_id, form_values)
    assert finish.type == FlowStepType.FINISH, finish.errors
    assert finish.result is not None
    instance_id = finish.result["instance_id"]
    raw = mass.config.get(f"{CONF_PROVIDERS}/{instance_id}")
    saved = raw["setup_data"]
    assert set(saved) == {CONF_DEVICE_ID, CONF_SESSION_JSON, CONF_USER_AGENT}
    assert saved[CONF_SESSION_JSON].startswith(ENCRYPT_SUFFIX)
    seed = mass.config.decrypt_string(saved[CONF_SESSION_JSON])
    assert parse_session_bundle(seed).refresh_token == _REFRESH
    assert _PASSWORD_VALUE not in repr(raw)
    assert _EMAIL_VALUE not in repr(raw)
    public = (await mass.config.get_provider_configs(provider_domain=DOMAIN))[0].to_dict()
    assert "setup_data" not in public
    assert _ACCESS not in repr(public)
    assert len(logins) == (1 if method == "password" else 0)
    reconfigure = await mass.config.reconfigure_provider(instance_id)
    keep = await mass.config.submit_setup_flow(reconfigure.flow_id, {CONF_AUTH_METHOD: "keep"})
    assert keep.type == FlowStepType.FINISH
    kept = mass.config.get(f"{CONF_PROVIDERS}/{instance_id}")["setup_data"]
    assert mass.config.decrypt_string(kept[CONF_SESSION_JSON]) == seed
    assert mass.config.decrypt_string(kept[CONF_DEVICE_ID]) == mass.config.decrypt_string(
        saved[CONF_DEVICE_ID]
    )
    assert len(logins) == (1 if method == "password" else 0)
