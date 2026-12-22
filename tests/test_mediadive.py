"""MediaDive client: unwrapping, and the composition versus recipe distinction."""

from __future__ import annotations

import pytest

from magmedia.fetch import CachedSession, FetchError
from magmedia.mediadive import MediaDiveClient

from conftest import FakeResponse


def client(tmp_path, fake_http, timeline):
    session = CachedSession(
        cache_dir=tmp_path,
        session=fake_http,
        sleep=timeline["sleep"],
        clock=timeline["clock"],
        min_interval=0,
    )
    return MediaDiveClient(session)


def test_composition_returns_the_ingredient_rows(tmp_path, fake_http, timeline, mediadive_composition):
    api = client(tmp_path, fake_http, timeline)
    fake_http.queue(FakeResponse(mediadive_composition))

    rows = api.medium_composition(1)

    assert fake_http.calls[0].endswith("/medium-composition/1")
    assert len(rows) == mediadive_composition["count"]
    assert {"name", "g_l", "mmol_l", "optional"} <= set(rows[0])


def test_list_media_carries_the_complex_flag(tmp_path, fake_http, timeline, mediadive_media):
    api = client(tmp_path, fake_http, timeline)
    fake_http.queue(FakeResponse(mediadive_media))

    media = api.list_media()

    assert len(media) == mediadive_media["count"]
    assert "complex_medium" in media[0]


def test_a_bad_call_is_an_error_despite_http_200(tmp_path, fake_http, timeline, mediadive_wrongcall):
    """MediaDive answers 200 and hides the failure in the body, so check the body."""
    api = client(tmp_path, fake_http, timeline)
    fake_http.queue(FakeResponse(mediadive_wrongcall, status_code=200))

    with pytest.raises(FetchError, match="WrongCall"):
        api.list_media()


def test_composition_and_recipe_are_different_endpoints(tmp_path, fake_http, timeline, mediadive_composition):
    api = client(tmp_path, fake_http, timeline)
    fake_http.queue(
        FakeResponse(mediadive_composition),
        FakeResponse({"status": 200, "count": 1, "data": {"medium": {"id": 1}, "solutions": []}}),
    )

    api.medium_composition(1)
    api.medium(1)

    assert fake_http.calls[0].endswith("/medium-composition/1")
    assert fake_http.calls[1].endswith("/medium/1")


def test_a_medium_without_a_composition_is_none_not_an_error(tmp_path, fake_http, timeline):
    """MediaDive 404s the composition of media it does hold, e.g. 115a."""
    api = client(tmp_path, fake_http, timeline)
    fake_http.queue(FakeResponse(status_code=404))

    assert api.medium_composition("115a") is None


def test_an_empty_composition_is_distinct_from_a_missing_one(tmp_path, fake_http, timeline):
    api = client(tmp_path, fake_http, timeline)
    fake_http.queue(FakeResponse({"status": 200, "count": 0, "data": []}))

    assert api.medium_composition("1") == []
