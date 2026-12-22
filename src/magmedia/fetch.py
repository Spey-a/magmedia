"""Cached, rate-limited HTTP against the DSMZ REST APIs.

Shared by :mod:`magmedia.bacdive` and :mod:`magmedia.mediadive` so that the
caching, throttling and abort-on-error behaviour is written and tested once.
"""

from __future__ import annotations

import gzip
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests

log = logging.getLogger(__name__)

USER_AGENT = "magmedia/0.1 (research prototype; DSMZ REST client)"

#: Neither API publishes a rate limit, so we impose one on ourselves.
DEFAULT_MIN_INTERVAL = 0.34

RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


class FetchError(RuntimeError):
    """A request failed and the run must stop rather than continue."""


@dataclass
class CachedSession:
    """HTTP GET with an on-disk cache, a floor on request spacing, and retries.

    A cached response is served without touching the network, which is what
    makes a second run of a fetch script a no-op.
    """

    cache_dir: Path
    min_interval: float = DEFAULT_MIN_INTERVAL
    max_retries: int = 4
    backoff: float = 2.0
    timeout: float = 120.0
    session: requests.Session = field(default_factory=requests.Session)
    sleep: Any = time.sleep
    clock: Any = time.monotonic

    _last_request: float | None = field(default=None, init=False)
    requests_made: int = field(default=0, init=False)
    cache_hits: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        self.cache_dir = Path(self.cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session.headers.setdefault("User-Agent", USER_AGENT)
        self.session.headers.setdefault("Accept", "application/json")

    def cache_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json.gz"

    def is_cached(self, key: str) -> bool:
        return self.cache_path(key).exists()

    def get_json(
        self, url: str, key: str, params: dict | None = None, missing_ok: bool = False
    ) -> Any:
        """Return the JSON at *url*, reading from or writing to cache entry *key*.

        With *missing_ok*, an HTTP 404 yields None and that absence is cached,
        for resources the API genuinely does not hold.
        """
        path = self.cache_path(key)
        if path.exists():
            self.cache_hits += 1
            log.debug("cache hit: %s", key)
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                return json.load(fh)

        payload = self._get_with_retries(url, params, missing_ok=missing_ok)

        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump(payload, fh)
        # Rename rather than write in place: an interrupted run must not leave a
        # truncated cache entry that the next run would read as complete.
        tmp.replace(path)
        return payload

    def _throttle(self) -> None:
        if self._last_request is not None:
            elapsed = self.clock() - self._last_request
            if elapsed < self.min_interval:
                self.sleep(self.min_interval - elapsed)
        self._last_request = self.clock()

    def _get_with_retries(self, url: str, params: dict | None, missing_ok: bool = False) -> Any:
        last: str = "no attempt made"
        for attempt in range(1, self.max_retries + 1):
            self._throttle()
            self.requests_made += 1
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last = f"{type(exc).__name__}: {exc}"
                log.warning("%s failed (attempt %d/%d): %s", url, attempt, self.max_retries, last)
            else:
                if response.status_code in RETRYABLE_STATUS:
                    last = f"HTTP {response.status_code}"
                    log.warning(
                        "%s returned %s (attempt %d/%d)",
                        url,
                        response.status_code,
                        attempt,
                        self.max_retries,
                    )
                elif missing_ok and response.status_code == 404:
                    log.info("%s: not held by the API (404)", url)
                    return None
                elif not response.ok:
                    raise FetchError(f"{url} returned HTTP {response.status_code}; not retrying")
                else:
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise FetchError(f"{url} returned a body that is not JSON: {exc}") from exc

            if attempt < self.max_retries:
                self.sleep(self.backoff**attempt)

        raise FetchError(
            f"{url} failed {self.max_retries} times in a row (last: {last}); stopping. "
            "Re-run once the API is reachable; cached responses are kept."
        )
