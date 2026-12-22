"""Caching, throttling and abort behaviour of the shared HTTP layer."""

from __future__ import annotations

import pytest

from magmedia.fetch import CachedSession, FetchError

from conftest import FakeResponse


def make_session(tmp_path, fake_http, timeline, **kwargs):
    return CachedSession(
        cache_dir=tmp_path,
        session=fake_http,
        sleep=timeline["sleep"],
        clock=timeline["clock"],
        **kwargs,
    )


def test_second_call_is_served_from_cache(tmp_path, fake_http, timeline):
    session = make_session(tmp_path, fake_http, timeline)
    fake_http.queue(FakeResponse({"hello": "world"}))

    first = session.get_json("https://example.invalid/x", key="x")
    second = session.get_json("https://example.invalid/x", key="x")

    assert first == second == {"hello": "world"}
    assert len(fake_http.calls) == 1
    assert session.cache_hits == 1


def test_cache_survives_a_new_session(tmp_path, fake_http, timeline):
    first = make_session(tmp_path, fake_http, timeline)
    fake_http.queue(FakeResponse({"n": 1}))
    first.get_json("https://example.invalid/x", key="x")

    fresh_http = type(fake_http)()
    second = CachedSession(
        cache_dir=tmp_path,
        session=fresh_http,
        sleep=timeline["sleep"],
        clock=timeline["clock"],
    )
    assert second.get_json("https://example.invalid/x", key="x") == {"n": 1}
    assert fresh_http.calls == []


def test_requests_are_spaced_by_min_interval(tmp_path, fake_http, timeline):
    session = make_session(tmp_path, fake_http, timeline, min_interval=0.5)
    fake_http.queue(FakeResponse({"a": 1}), FakeResponse({"b": 2}))

    session.get_json("https://example.invalid/a", key="a")
    session.get_json("https://example.invalid/b", key="b")

    assert timeline["slept"] == [0.5]


def test_retries_a_server_error_then_succeeds(tmp_path, fake_http, timeline):
    session = make_session(tmp_path, fake_http, timeline, min_interval=0)
    fake_http.queue(FakeResponse(status_code=503), FakeResponse({"ok": True}))

    assert session.get_json("https://example.invalid/x", key="x") == {"ok": True}
    assert len(fake_http.calls) == 2


def test_aborts_after_repeated_failures(tmp_path, fake_http, timeline, connection_error):
    session = make_session(tmp_path, fake_http, timeline, min_interval=0, max_retries=3)
    fake_http.queue(connection_error, connection_error, connection_error)

    with pytest.raises(FetchError, match="failed 3 times"):
        session.get_json("https://example.invalid/x", key="x")
    assert len(fake_http.calls) == 3
    assert not session.is_cached("x")


def test_client_error_is_not_retried(tmp_path, fake_http, timeline):
    session = make_session(tmp_path, fake_http, timeline, min_interval=0)
    fake_http.queue(FakeResponse(status_code=404))

    with pytest.raises(FetchError, match="HTTP 404"):
        session.get_json("https://example.invalid/x", key="x")
    assert len(fake_http.calls) == 1


def test_non_json_body_is_an_error(tmp_path, fake_http, timeline):
    session = make_session(tmp_path, fake_http, timeline, min_interval=0)
    fake_http.queue(FakeResponse(payload=None, status_code=200))

    with pytest.raises(FetchError, match="not JSON"):
        session.get_json("https://example.invalid/x", key="x")


def test_failed_fetch_leaves_no_partial_cache_entry(tmp_path, fake_http, timeline, connection_error):
    session = make_session(tmp_path, fake_http, timeline, min_interval=0, max_retries=1)
    fake_http.queue(connection_error)

    with pytest.raises(FetchError):
        session.get_json("https://example.invalid/x", key="x")

    assert list(tmp_path.glob("**/*.json.gz")) == []


def test_missing_ok_turns_404_into_none_and_caches_it(tmp_path, fake_http, timeline):
    session = make_session(tmp_path, fake_http, timeline, min_interval=0)
    fake_http.queue(FakeResponse(status_code=404))

    assert session.get_json("https://example.invalid/x", key="x", missing_ok=True) is None
    assert session.get_json("https://example.invalid/x", key="x", missing_ok=True) is None
    assert len(fake_http.calls) == 1, "an absence must be cached like any other answer"


def test_missing_ok_does_not_swallow_other_errors(tmp_path, fake_http, timeline):
    session = make_session(tmp_path, fake_http, timeline, min_interval=0)
    fake_http.queue(FakeResponse(status_code=403))

    with pytest.raises(FetchError, match="HTTP 403"):
        session.get_json("https://example.invalid/x", key="x", missing_ok=True)
