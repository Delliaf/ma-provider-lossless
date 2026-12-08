"""
Enable the server's test fixture.

`mass` gives a started server in dev mode with this repository as its local provider folder.
"""

from __future__ import annotations

from typing import Any

import aiohttp
import pytest

from music_assistant.controllers.community_catalog.controller import CommunityCatalogController

pytest_plugins = ["music_assistant.testing"]


@pytest.fixture(autouse=True)
def offline_catalog_index(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the real dev-provider loader but do not fetch the public catalogue in tests."""
    monkeypatch.setattr(CommunityCatalogController, "_needs_index", lambda _self: False)


@pytest.fixture(autouse=True)
def local_http_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject non-loopback HTTP targets before DNS when a service mock is missed."""
    original_connect = aiohttp.TCPConnector.connect

    async def guarded_connect(
        connector: aiohttp.TCPConnector,
        request: aiohttp.ClientRequest,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        if request.url.host not in {"localhost", "127.0.0.1", "::1"}:
            raise RuntimeError("External HTTP is disabled in tests")
        return await original_connect(connector, request, *args, **kwargs)

    # aiohttp handles redirect hops inside _request; each hop still goes through connect.
    monkeypatch.setattr(aiohttp.TCPConnector, "connect", guarded_connect)
