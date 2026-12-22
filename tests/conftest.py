"""Fixtures and a fake transport, so no test touches the live APIs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import requests

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    with (FIXTURES / name).open(encoding="utf-8") as fh:
        return json.load(fh)


class FakeResponse:
    def __init__(self, payload=None, status_code=200, text="{}"):
        self._payload = payload
        self.status_code = status_code
        self.text = text

    @property
    def ok(self) -> bool:
        return self.status_code < 400

    def json(self):
        if self._payload is None:
            raise ValueError("not JSON")
        return self._payload


class FakeHTTP:
    """Stands in for requests.Session. Replays queued responses and logs calls."""

    def __init__(self, responses=None):
        self.headers: dict[str, str] = {}
        self.responses = list(responses or [])
        self.calls: list[str] = []

    def queue(self, *responses) -> None:
        self.responses.extend(responses)

    def get(self, url, params=None, timeout=None):
        self.calls.append(url)
        if not self.responses:
            raise AssertionError(f"unexpected request to {url}")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def fake_http() -> FakeHTTP:
    return FakeHTTP()


@pytest.fixture
def timeline():
    """A clock and sleep that record delays without spending real time."""

    state = {"now": 0.0, "slept": []}

    def clock() -> float:
        return state["now"]

    def sleep(seconds: float) -> None:
        state["slept"].append(seconds)
        state["now"] += seconds

    state["clock"] = clock
    state["sleep"] = sleep
    return state


@pytest.fixture
def bacdive_batch() -> dict:
    return load("bacdive_fetch_batch.json")


@pytest.fixture
def mediadive_composition() -> dict:
    return load("mediadive_medium_composition_1.json")


@pytest.fixture
def mediadive_media() -> dict:
    return load("mediadive_media_head.json")


@pytest.fixture
def mediadive_wrongcall() -> dict:
    return load("mediadive_wrongcall.json")


@pytest.fixture
def connection_error() -> Exception:
    return requests.ConnectionError("boom")


@pytest.fixture
def bacdive_with_sequences() -> dict:
    return load("bacdive_with_sequences.json")
