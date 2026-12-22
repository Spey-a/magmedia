"""Client for the MediaDive REST API.

MediaDive needs no key. It answers with HTTP 200 even for a bad call and puts
the real outcome in the body's ``status`` field, so every response is unwrapped
through :func:`_unwrap` rather than trusted on the HTTP code alone.

Two views of a recipe exist. ``medium/{id}`` is the weigh-out recipe, as
solutions and steps; ``medium-composition/{id}`` is the flattened molecular
composition. Only the latter is usable for us -- see CLAUDE.md.
"""

from __future__ import annotations

import logging
from typing import Any

from magmedia.fetch import CachedSession, FetchError

log = logging.getLogger(__name__)

BASE_URL = "https://mediadive.dsmz.de/rest"


def _unwrap(payload: Any, context: str) -> Any:
    if not isinstance(payload, dict):
        raise FetchError(f"{context}: expected a JSON object, got {type(payload).__name__}")
    status = payload.get("status")
    if status != 200:
        raise FetchError(
            f"{context}: MediaDive reported status {status} "
            f"({payload.get('error')}: {payload.get('msg')})"
        )
    return payload.get("data")


class MediaDiveClient:
    """Read-only access to the MediaDive REST API."""

    def __init__(self, session: CachedSession, base_url: str = BASE_URL) -> None:
        self.session = session
        self.base_url = base_url.rstrip("/")

    def _get(self, path: str, key: str, missing_ok: bool = False) -> Any:
        payload = self.session.get_json(
            f"{self.base_url}/{path}", key=key, missing_ok=missing_ok
        )
        if payload is None and missing_ok:
            return None
        return _unwrap(payload, context=path)

    def list_media(self) -> list[dict]:
        """Every medium MediaDive knows, with its ``complex_medium`` flag."""
        return self._get("media", key="mediadive/media") or []

    def list_ingredients(self) -> list[dict]:
        """Every ingredient, with ChEBI and CAS identifiers where MediaDive has them."""
        return self._get("ingredients", key="mediadive/ingredients") or []

    def medium(self, medium_id: str) -> dict:
        """The weigh-out recipe: solutions and steps. Not what we model on."""
        return self._get(f"medium/{medium_id}", key=f"mediadive/medium/{medium_id}") or {}

    def medium_composition(self, medium_id: str) -> list[dict] | None:
        """The flattened molecular composition: compound, g/l, mmol/l, optional.

        None means MediaDive holds the medium but no composition for it. It
        answers 404 "Medium does not exist" in that case, which is about the
        composition and not about the medium: medium 115a is listed by
        ``/media`` and served by ``/medium/115a``, yet has no composition.
        That absence is data for step 2, not a fetch failure.
        """
        return self._get(
            f"medium-composition/{medium_id}",
            key=f"mediadive/medium_composition/{medium_id}",
            missing_ok=True,
        )

    def medium_strains(self, medium_id: str) -> list[dict]:
        """Strains MediaDive lists for a medium. Kept for cross-checking only."""
        return (
            self._get(f"medium-strains/{medium_id}", key=f"mediadive/medium_strains/{medium_id}")
            or []
        )

    def ingredient(self, ingredient_id: str) -> dict:
        return self._get(f"ingredient/{ingredient_id}", key=f"mediadive/ingredient/{ingredient_id}") or {}
