"""Synthetic local-server tests for the Lossless.am password exchange."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
import pytest
from aiohttp import web

from subscription_music_dev import password_login as login_module
from subscription_music_dev.password_login import PasswordLoginError, login_with_password

ACCESS = "access.header.signature"
REFRESH = "refresh.header.signature"
SECRET_EMAIL = "user@example.invalid"  # noqa: S105 - synthetic fixture
SECRET_PASSWORD = "synthetic-password  "  # noqa: S105 - synthetic fixture


def _valid_headers() -> list[tuple[str, str]]:
    return [
        ("Set-Cookie", f"jwt_access={ACCESS}; Path=/; Secure; HttpOnly"),
        ("Set-Cookie", f"jwt_refresh={REFRESH}; Path=/; Secure; HttpOnly"),
        ("Set-Cookie", "has_session=1; Path=/"),
    ]


@pytest.fixture(autouse=True)
def _no_pacing_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(login_module, "_REQUEST_INTERVAL", 0.0)


@pytest.fixture
async def login_server(aiohttp_server: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Use a real aiohttp server and redirect the fixed endpoint only in this test."""
    app = web.Application()
    state: dict[str, Any] = {}
    state["requests"] = []
    state["headers_to_set"] = _valid_headers()
    state["status"] = 200
    state["handler_started"] = asyncio.Event()
    state["slow"] = False

    async def login(request: web.Request) -> web.Response:
        state["requests"].append(
            {
                "method": request.method,
                "path": request.path,
                "headers": dict(request.headers),
                "body": await request.json(),
            }
        )
        state["handler_started"].set()
        if state["slow"]:
            await asyncio.sleep(2)
        response = web.Response(status=state["status"], text="synthetic sensitive response")
        for name, value in state["headers_to_set"]:
            response.headers.add(name, value)
        return response

    async def redirect_target(_request: web.Request) -> web.Response:
        state["redirect_followed"] = True
        return web.Response(status=200, headers=_valid_headers())

    async def json_login(request: web.Request) -> web.Response:
        state["requests"].append({"headers": dict(request.headers), "body": await request.json()})
        return web.json_response({"jwt_access": ACCESS, "jwt_refresh": REFRESH})

    app.router.add_post("/api/auth/login", login)
    app.router.add_post("/redirect-target", redirect_target)
    app.router.add_post("/json-login", json_login)
    server = await aiohttp_server(app)
    state["base_url"] = str(server.make_url("/"))
    monkeypatch.setattr(login_module, "_LOGIN_URL", str(server.make_url("/api/auth/login")))
    return state


async def test_exact_payload_user_agent_and_clean_cookie_jar(login_server: Any) -> None:
    """Send the exact inputs once without ambient cookies and return only response cookies."""
    agent = "Music Assistant test client/1"
    credentials = await login_with_password(SECRET_EMAIL, SECRET_PASSWORD, agent)
    request = login_server["requests"][0]
    assert request["method"] == "POST"
    assert request["path"] == "/api/auth/login"
    assert request["body"] == {"email": SECRET_EMAIL, "password": SECRET_PASSWORD}
    assert request["headers"]["User-Agent"] == agent
    assert "Cookie" not in request["headers"]
    assert credentials.access_token == ACCESS
    assert credentials.refresh_token == REFRESH
    assert credentials.has_session == "1"
    assert credentials.user_agent == agent
    assert SECRET_PASSWORD not in repr(credentials)


@pytest.mark.parametrize(
    ("headers", "key"),
    [
        ([], "lossless_login_incomplete"),
        (
            [
                (
                    "Set-Cookie",
                    f"jwt_access={ACCESS}; jwt_access={ACCESS}; Path=/; Secure; HttpOnly",
                ),
                ("Set-Cookie", f"jwt_refresh={REFRESH}; Path=/; Secure; HttpOnly"),
            ],
            "lossless_login_incomplete",
        ),
        (
            [
                (
                    "Set-Cookie",
                    f"jwt_access={ACCESS}; Path=/; Secure; HttpOnly; Expires=Mon, 01 Jan 2001 00:00:00 GMT",
                ),
                *_valid_headers()[1:],
            ],
            "lossless_login_incomplete",
        ),
        (
            [
                ("Set-Cookie", f"jwt_access={ACCESS}; Path=/; Secure; HttpOnly"),
                ("Set-Cookie", f"jwt_refresh={REFRESH}; Path=/; Secure"),
            ],
            "lossless_login_incomplete",
        ),
        (
            [("Set-Cookie", f"jwt_access={ACCESS}; Path=/; Secure; HttpOnly")],
            "lossless_login_incomplete",
        ),
        (
            [*_valid_headers(), ("Set-Cookie", f"jwt_access={ACCESS}; Path=/; Secure; HttpOnly")],
            "lossless_login_incomplete",
        ),
        (
            [
                ("Set-Cookie", "jwt_access=not-a-jwt; Path=/; Secure; HttpOnly"),
                *[("Set-Cookie", value) for _, value in _valid_headers()[1:]],
            ],
            "lossless_login_incomplete",
        ),
        (
            [
                ("Set-Cookie", f"jwt_access={ACCESS}; Path=/; Secure; HttpOnly; Max-Age=0"),
                *[("Set-Cookie", value) for _, value in _valid_headers()[1:]],
            ],
            "lossless_login_incomplete",
        ),
        (
            [
                (
                    "Set-Cookie",
                    f"jwt_access={ACCESS}; Domain=attacker.invalid; Path=/; Secure; HttpOnly",
                ),
                *[("Set-Cookie", value) for _, value in _valid_headers()[1:]],
            ],
            "lossless_login_incomplete",
        ),
        (
            [
                ("Set-Cookie", f"jwt_access={ACCESS}; Path=/other; Secure; HttpOnly"),
                *[("Set-Cookie", value) for _, value in _valid_headers()[1:]],
            ],
            "lossless_login_incomplete",
        ),
        (
            [
                (
                    "Set-Cookie",
                    f"jwt_access={ACCESS}; Path=/; Secure; HttpOnly; jwt_refresh={REFRESH}",
                ),
                ("Set-Cookie", f"jwt_refresh={REFRESH}; Path=/; Secure; HttpOnly"),
            ],
            "lossless_login_incomplete",
        ),
        (
            [
                ("Set-Cookie", f"jwt_access={ACCESS}; Path=/; HttpOnly"),
                *[("Set-Cookie", value) for _, value in _valid_headers()[1:]],
            ],
            "lossless_login_incomplete",
        ),
    ],
)
async def test_rejects_unusable_cookie_sets(
    login_server: Any, headers: list[tuple[str, str]], key: str
) -> None:
    """Reject absent, duplicated, mixed, invalid, expired or out-of-scope cookies."""
    login_server["headers_to_set"] = headers
    with pytest.raises(PasswordLoginError) as error:
        await login_with_password(SECRET_EMAIL, SECRET_PASSWORD)
    assert error.value.error_key == key
    assert SECRET_PASSWORD not in str(error.value)


@pytest.mark.parametrize(
    ("status", "key"),
    [
        (401, "lossless_login_rejected"),
        (403, "lossless_login_rejected"),
        (429, "lossless_login_throttled"),
        (500, "lossless_login_unavailable"),
        (503, "lossless_login_throttled"),
        (302, "lossless_login_incomplete"),
    ],
)
async def test_http_errors_are_static_and_redirects_are_not_followed(
    login_server: Any, status: int, key: str
) -> None:
    """Map statuses to known setup keys and never forward credentials through redirects."""
    login_server["status"] = status
    if status == 302:
        login_server["headers_to_set"] = [("Location", "/redirect-target")]
    with pytest.raises(PasswordLoginError) as error:
        await login_with_password(SECRET_EMAIL, SECRET_PASSWORD)
    assert error.value.error_key == key
    assert SECRET_PASSWORD not in str(error.value)
    assert not login_server.get("redirect_followed", False)


async def test_cooldown_prevents_a_second_physical_request(login_server: Any) -> None:
    """Honor Retry-After across calls sharing the event loop without retrying."""
    login_server["status"] = 429
    login_server["headers_to_set"] = [("Retry-After", "120")]
    for _ in range(2):
        with pytest.raises(PasswordLoginError) as error:
            await login_with_password(SECRET_EMAIL, SECRET_PASSWORD)
        assert error.value.error_key == "lossless_login_throttled"
    assert len(login_server["requests"]) == 1


@pytest.mark.parametrize("value", [None, 42, "", "bad", "x" * 321, "a\nb@example.invalid"])
async def test_invalid_email_rejected_before_network(login_server: Any, value: object) -> None:
    """Reject malformed and unbounded email input without making an HTTP request."""
    with pytest.raises(PasswordLoginError) as error:
        await login_with_password(value, SECRET_PASSWORD)
    assert error.value.error_key == "lossless_login_invalid_input"
    assert login_server["requests"] == []


@pytest.mark.parametrize("value", [None, 42, "", "x" * 1025, "pass\x00word", "pass\x85word"])
async def test_invalid_password_rejected_before_network(login_server: Any, value: object) -> None:
    """Reject invalid password types, controls and sizes before any request."""
    with pytest.raises(PasswordLoginError) as error:
        await login_with_password(SECRET_EMAIL, value)
    assert error.value.error_key == "lossless_login_invalid_input"
    assert login_server["requests"] == []


async def test_ua_validation_and_static_error_text(login_server: Any) -> None:
    """Validate the User-Agent and keep private submitted text out of failures."""
    secret = "private-agent-secret\r\n"  # noqa: S105 - synthetic fixture
    with pytest.raises(PasswordLoginError) as error:
        await login_with_password(SECRET_EMAIL, SECRET_PASSWORD, secret)
    assert error.value.error_key == "lossless_login_invalid_input"
    assert secret not in str(error.value)
    assert secret not in repr(error.value)
    assert login_server["requests"] == []


async def test_network_timeout_is_generic(
    login_server: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Convert a local delayed response timeout into a static unavailable key."""
    login_server["slow"] = True
    monkeypatch.setattr(login_module, "_REQUEST_TIMEOUT", 0.03)
    with pytest.raises(PasswordLoginError) as error:
        await login_with_password(SECRET_EMAIL, SECRET_PASSWORD)
    assert error.value.error_key == "lossless_login_unavailable"
    assert SECRET_PASSWORD not in str(error.value)


async def test_cancellation_closes_temporary_session(
    login_server: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Propagate cancellation and close the real temporary aiohttp session."""
    login_server["slow"] = True
    original_session = aiohttp.ClientSession
    sessions: list[aiohttp.ClientSession] = []

    def tracked_session(*args: Any, **kwargs: Any) -> aiohttp.ClientSession:
        session = original_session(*args, **kwargs)
        sessions.append(session)
        return session

    monkeypatch.setattr(aiohttp, "ClientSession", tracked_session)
    task = asyncio.create_task(login_with_password(SECRET_EMAIL, SECRET_PASSWORD))
    await login_server["handler_started"].wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(sessions) == 1
    assert sessions[0].closed


async def test_response_json_tokens_are_not_accepted(
    login_server: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A body that invents token fields cannot substitute for issued cookies."""
    monkeypatch.setattr(login_module, "_LOGIN_URL", login_server["base_url"] + "json-login")
    with pytest.raises(PasswordLoginError) as error:
        await login_with_password(SECRET_EMAIL, SECRET_PASSWORD)
    assert error.value.error_key == "lossless_login_incomplete"


async def test_credentials_repr_does_not_contain_synthetic_secrets(login_server: Any) -> None:
    """Ensure neither password nor returned token values are rendered in credentials."""
    credentials = await login_with_password(SECRET_EMAIL, SECRET_PASSWORD)
    assert len(login_server["requests"]) == 1
    rendered = repr(credentials)
    assert SECRET_PASSWORD not in rendered
    assert ACCESS not in rendered
    assert REFRESH not in rendered


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (None, 60.0),
        ("invalid-date", 60.0),
        ("nan", 60.0),
        ("inf", 60.0),
        ("-10", 0.0),
        ("172800", 172800.0),
    ],
)
def test_retry_delay_never_shortens_a_valid_long_service_cooldown(
    header: str | None, expected: float
) -> None:
    """Honor long service delays and keep malformed or nonfinite headers bounded."""
    assert login_module._retry_delay(header) == expected  # noqa: SLF001 - exercise header parser


async def test_optional_session_marker_defaults_without_mixing_cookies(login_server: Any) -> None:
    """A complete fresh pair can omit the non-secret browser session marker."""
    login_server["headers_to_set"] = _valid_headers()[:2]
    credentials = await login_with_password(SECRET_EMAIL, SECRET_PASSWORD)
    assert credentials.has_session == "1"
    assert credentials.refresh_token == REFRESH
