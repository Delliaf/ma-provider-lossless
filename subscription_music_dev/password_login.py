"""Perform an isolated, bounded Lossless.am password-login exchange."""

from __future__ import annotations

import asyncio
import json
import math
import re
import time
import unicodedata
from dataclasses import replace
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from http.cookies import CookieError, SimpleCookie
from typing import TYPE_CHECKING
from weakref import WeakKeyDictionary

import aiohttp

from .credentials import Credentials, _validate_agent, parse_session_bundle

if TYPE_CHECKING:
    from http.cookies import Morsel

    from multidict import CIMultiDictProxy

DEFAULT_LOGIN_USER_AGENT = "Music Assistant (Lossless.am)"
_LOGIN_URL = "https://lossless.am/api/auth/login"
_REQUEST_INTERVAL = 1.0
_REQUEST_TIMEOUT = 20.0
_DEFAULT_COOLDOWN = 60.0

_MAX_COOKIE_HEADERS = 32
_MAX_COOKIE_HEADER_BYTES = 16384
_MAX_EMAIL_LENGTH = 320
_MAX_PASSWORD_LENGTH = 1024


class PasswordLoginError(Exception):
    """A login failure with a non-sensitive static key for setup-flow display."""

    def __init__(self, error_key: str) -> None:
        """Initialize an error using only one of the public setup-flow keys."""
        if error_key not in {
            "lossless_login_invalid_input",
            "lossless_login_rejected",
            "lossless_login_throttled",
            "lossless_login_unavailable",
            "lossless_login_incomplete",
        }:
            raise ValueError("Invalid password-login error key")
        self.error_key = error_key
        super().__init__(error_key)


class _Pacing:
    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.last_request = 0.0
        self.cooldown_until = 0.0


_PACING: WeakKeyDictionary[asyncio.AbstractEventLoop, _Pacing] = WeakKeyDictionary()


def _pacing() -> _Pacing:
    loop = asyncio.get_running_loop()
    state = _PACING.get(loop)
    if state is None:
        state = _Pacing()
        _PACING[loop] = state
    return state


def _validate_inputs(email: object, password: object, user_agent: object) -> tuple[str, str, str]:
    if (
        not isinstance(email, str)
        or not email
        or len(email) > _MAX_EMAIL_LENGTH
        or "@" not in email
        or any(char.isspace() or unicodedata.category(char) == "Cc" for char in email)
    ):
        raise PasswordLoginError("lossless_login_invalid_input")
    if (
        not isinstance(password, str)
        or not password
        or len(password) > _MAX_PASSWORD_LENGTH
        or any(unicodedata.category(char) == "Cc" for char in password)
    ):
        raise PasswordLoginError("lossless_login_invalid_input")
    try:
        agent = _validate_agent(user_agent)
    except TypeError, ValueError:
        raise PasswordLoginError("lossless_login_invalid_input") from None
    return email, password, agent


def _retry_delay(value: str | None) -> float:
    if not value or len(value) > 128:
        return _DEFAULT_COOLDOWN
    try:
        seconds = float(value)
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=UTC)
            seconds = (retry_at - datetime.now(UTC)).total_seconds()
        except TypeError, ValueError, OverflowError:
            return _DEFAULT_COOLDOWN
    if not math.isfinite(seconds):
        return _DEFAULT_COOLDOWN
    return max(0.0, seconds)


def _cookie_value(name: str, cookie: Morsel[str]) -> str:
    domain = cookie["domain"].strip().lower()
    if domain not in {"", "lossless.am", ".lossless.am"} or cookie["path"] != "/":
        raise ValueError("Invalid session cookie scope")
    if cookie["max-age"]:
        if int(cookie["max-age"]) <= 0:
            raise ValueError("Deleted session cookie")
    elif cookie["expires"]:
        expires = parsedate_to_datetime(cookie["expires"])
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires <= datetime.now(UTC):
            raise ValueError("Expired session cookie")
    if name in {"jwt_access", "jwt_refresh"} and (not cookie["secure"] or not cookie["httponly"]):
        raise ValueError("Invalid session cookie attributes")
    return cookie.value


def _cookie_values(headers: CIMultiDictProxy[str]) -> dict[str, str]:
    set_cookies = headers.getall("Set-Cookie", [])
    if len(set_cookies) > _MAX_COOKIE_HEADERS:
        raise ValueError("Too many cookie headers")
    values: dict[str, str] = {}
    for header in set_cookies:
        if len(header.encode("latin-1")) > _MAX_COOKIE_HEADER_BYTES:
            raise ValueError("Oversized cookie header")
        parsed = SimpleCookie()
        parsed.load(header)
        known = parsed.keys() & {"jwt_access", "jwt_refresh", "has_session"}
        if not known:
            continue
        occurrences = re.findall(r"(?:^|;)\s*(jwt_access|jwt_refresh|has_session)\s*=", header)
        if len(parsed) != 1 or len(occurrences) != 1:
            raise ValueError("Ambiguous cookie header")
        name = next(iter(known))
        if name in values:
            raise ValueError("Duplicate session cookie")
        values[name] = _cookie_value(name, parsed[name])
    return values


def _issued_credentials(values: dict[str, str]) -> Credentials:
    if not values.keys() >= {"jwt_access", "jwt_refresh"}:
        raise ValueError("Incomplete session cookie pair")
    return parse_session_bundle(json.dumps(values), DEFAULT_LOGIN_USER_AGENT)


def _cookies(headers: CIMultiDictProxy[str]) -> Credentials:
    try:
        return _issued_credentials(_cookie_values(headers))
    except CookieError, KeyError, TypeError, ValueError, OverflowError, UnicodeError:
        raise PasswordLoginError("lossless_login_incomplete") from None


def _check_status(status: int, headers: CIMultiDictProxy[str], state: _Pacing) -> None:
    if status in (429, 503):
        state.cooldown_until = max(
            state.cooldown_until,
            time.monotonic() + _retry_delay(headers.get("Retry-After")),
        )
        raise PasswordLoginError("lossless_login_throttled")
    if status in (401, 403):
        raise PasswordLoginError("lossless_login_rejected")
    if 500 <= status <= 599:
        raise PasswordLoginError("lossless_login_unavailable")
    if status != 200:
        raise PasswordLoginError(
            "lossless_login_rejected" if 400 <= status < 500 else "lossless_login_incomplete",
        )


async def login_with_password(
    email: object,
    password: object,
    user_agent: object = DEFAULT_LOGIN_USER_AGENT,
) -> Credentials:
    """
    Exchange supplied credentials for cookies issued by the fixed Lossless.am origin.

    :param email: Account email, preserved exactly after bounded validation.
    :param password: Account password, preserved exactly after bounded validation.
    :param user_agent: Printable Music Assistant client identifier.
    """
    address, secret, agent = _validate_inputs(email, password, user_agent)
    state = _pacing()
    async with state.lock:
        now = time.monotonic()
        if now < state.cooldown_until:
            raise PasswordLoginError("lossless_login_throttled")
        delay = _REQUEST_INTERVAL - (now - state.last_request)
        if delay > 0:
            await asyncio.sleep(delay)
        state.last_request = time.monotonic()
        timeout = aiohttp.ClientTimeout(total=_REQUEST_TIMEOUT, connect=5, sock_read=10)
        try:
            async with (
                aiohttp.ClientSession(
                    cookie_jar=aiohttp.DummyCookieJar(),
                    trust_env=False,
                    timeout=timeout,
                    max_headers=64,
                    max_field_size=_MAX_COOKIE_HEADER_BYTES,
                ) as session,
                session.post(
                    _LOGIN_URL,
                    json={"email": address, "password": secret},
                    headers={"Accept": "application/json", "User-Agent": agent},
                    allow_redirects=False,
                ) as response,
            ):
                _check_status(response.status, response.headers, state)
                return replace(_cookies(response.headers), user_agent=agent)
        except asyncio.CancelledError:
            raise
        except PasswordLoginError:
            raise
        except aiohttp.ClientError, TimeoutError:
            raise PasswordLoginError("lossless_login_unavailable") from None
