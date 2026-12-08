"""Keep synthetic HTTP tests from accidentally contacting a real account service."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

if TYPE_CHECKING:
    from collections.abc import Callable


async def test_external_http_is_rejected_before_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """A missed service mock must fail before DNS or a physical HTTP request."""
    attempted = False

    async def reject_dns(*_args: Any, **_kwargs: Any) -> Any:
        nonlocal attempted
        attempted = True
        raise AssertionError("Unexpected DNS access in synthetic HTTP test")

    monkeypatch.setattr(aiohttp.TCPConnector, "_resolve_host", reject_dns)
    async with aiohttp.ClientSession(trust_env=False) as session:
        with pytest.raises(RuntimeError, match="External HTTP is disabled in tests"):
            await session.get("https://outside.example.invalid/")
    assert not attempted


async def test_loopback_redirect_cannot_escape_the_http_guard(
    aiohttp_server: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Check every redirect connection rather than just the initial request URL."""
    attempted: list[str] = []
    original_resolve = aiohttp.TCPConnector._resolve_host  # noqa: SLF001 - observe DNS boundary

    async def resolve(connector: aiohttp.TCPConnector, host: str, *args: Any, **kwargs: Any) -> Any:
        if host not in {"127.0.0.1", "::1", "localhost"}:
            attempted.append(host)
            raise AssertionError("Unexpected external DNS after redirect")
        return await original_resolve(connector, host, *args, **kwargs)

    async def redirect(_request: web.Request) -> web.Response:
        raise web.HTTPFound("https://outside.example.invalid/")

    app = web.Application()
    app.router.add_get("/redirect", redirect)
    server = await aiohttp_server(app)
    monkeypatch.setattr(aiohttp.TCPConnector, "_resolve_host", resolve)
    async with aiohttp.ClientSession(trust_env=False) as session:
        with pytest.raises(RuntimeError, match="External HTTP is disabled in tests"):
            await session.get(server.make_url("/redirect"))
    assert attempted == []


@pytest.mark.parametrize("relative", [False, True])
async def test_loopback_http_remains_available(
    aiohttp_server: Callable[..., Any],
    *,
    relative: bool,
) -> None:
    """Allow real local fixture servers and resolve relative requests against base_url."""

    async def handler(_request: web.Request) -> web.Response:
        return web.json_response({"fixture": True})

    app = web.Application()
    app.router.add_get("/probe", handler)
    server = await aiohttp_server(app)
    async with aiohttp.ClientSession(
        base_url=str(server.make_url("/")) if relative else None,
        trust_env=False,
    ) as session:
        url = "/probe" if relative else str(server.make_url("/probe"))
        async with session.get(url) as response:
            assert response.status == 200
            assert await response.json() == {"fixture": True}
