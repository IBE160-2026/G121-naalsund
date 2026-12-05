"""The coach tests never reach the network: any outbound socket connection fails the test (SM-7).

Loopback stays open: on Windows the asyncio event loop connects a socket pair to itself over
127.0.0.1, which is not network access. Tests marked `llm` (the real OpenRouter adapter, `-m llm`
only) are the one exception.
"""

import socket
from typing import Any

import pytest

LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})


def _is_loopback(address: Any) -> bool:
    return isinstance(address, tuple) and bool(address) and address[0] in LOOPBACK


@pytest.fixture(autouse=True)
def no_network(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("llm") is not None:
        return
    connect, connect_ex, getaddrinfo = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo

    def guarded(original: Any) -> Any:
        def call(self: socket.socket, address: Any, *args: Any, **kwargs: Any) -> Any:
            if not _is_loopback(address):
                raise AssertionError("network access attempted")
            return original(self, address, *args, **kwargs)

        return call

    def blocked(*_: object, **__: object) -> None:
        raise AssertionError("network access attempted")

    # The Windows Proactor loop connects with ConnectEx, past `socket.connect`: name lookup is the guard.
    def guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        if host not in LOOPBACK:
            raise AssertionError("network access attempted")
        return getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded(connect))
    monkeypatch.setattr(socket.socket, "connect_ex", guarded(connect_ex))
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)
