"""The coach tests never reach the network: any outbound socket connection fails the test (SM-7).

Loopback stays open: on Windows the asyncio event loop connects a socket pair to itself over
127.0.0.1, which is not network access. Tests marked `llm` (the real OpenRouter adapter, `-m llm`
only) are the one exception.

Cost report (Story 6.3): for `llm`-marked tests only, when the env var `LLM_COST_REPORT` names a file,
each `event=llm_call` line (and each `event=chat_answer` line, for the retry/fallback counts) is
appended to it as one JSON object of the logged `key=value` fields plus the test node id. The lines
carry no prompt, question, answer or key, so neither does the report.
"""

import json
import logging
import os
import socket
from collections.abc import Iterator
from pathlib import Path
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


REPORTED_LOGGERS = ("app.coach.llm", "app.coach.chat")
REPORTED_EVENTS = frozenset({"llm_call", "chat_answer"})


class _CostReport(logging.Handler):
    def __init__(self, path: Path, test: str) -> None:
        super().__init__(logging.INFO)
        self.path = path
        self.test = test

    def emit(self, record: logging.LogRecord) -> None:
        fields = dict(pair.split("=", 1) for pair in record.getMessage().split() if "=" in pair)
        if fields.get("event") not in REPORTED_EVENTS:
            return
        fields["test"] = self.test
        with self.path.open("a", encoding="utf-8") as report:
            report.write(json.dumps(fields) + "\n")


@pytest.fixture(autouse=True)
def llm_cost_report(request: pytest.FixtureRequest) -> Iterator[None]:
    target = os.environ.get("LLM_COST_REPORT", "").strip()
    if not target or request.node.get_closest_marker("llm") is None:
        yield
        return
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = _CostReport(path, request.node.nodeid)
    loggers = [logging.getLogger(name) for name in REPORTED_LOGGERS]
    levels = [logger.level for logger in loggers]
    for logger in loggers:
        logger.addHandler(handler)
        if logger.getEffectiveLevel() > logging.INFO:
            logger.setLevel(logging.INFO)
    try:
        yield
    finally:
        for logger, level in zip(loggers, levels, strict=True):
            logger.removeHandler(handler)
            logger.setLevel(level)
