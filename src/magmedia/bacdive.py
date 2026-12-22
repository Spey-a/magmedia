"""Client for the BacDive REST API, and extraction of strain to medium links.

BacDive dropped its registration requirement in February 2026, so no key or
token is needed. The v1 endpoints are frozen at their April 2025 content; v2 is
the one to use.

Strain to medium links come from here, never from MediaDive -- see CLAUDE.md.
"""

from __future__ import annotations

import gzip
import json
import logging
import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from magmedia.fetch import CachedSession

log = logging.getLogger(__name__)

BASE_URL = "https://api.bacdive.dsmz.de/v2"

#: The detail view accepts at most this many semicolon-separated ids per call.
MAX_IDS_PER_CALL = 100

#: Highest id probed as present; ids above this returned no records.
HIGHEST_KNOWN_ID = 200_000

TAXONOMIC_RANKS = ("domain", "phylum", "class", "order", "family", "genus", "species")

# MediaDive ids are not integers: half of them carry a letter suffix ("1a",
# "514b"), and those are different media from "1" and "514". Parsed as text.
_MEDIADIVE_MEDIUM = re.compile(r"mediadive\.dsmz\.de/medium/([^/?#\s\"']+)", re.IGNORECASE)


class BacDiveClient:
    """Read-only access to the BacDive v2 detail view."""

    def __init__(self, session: CachedSession, base_url: str = BASE_URL) -> None:
        self.session = session
        self.base_url = base_url.rstrip("/")

    def fetch_ids(self, ids: Sequence[int]) -> dict[str, dict]:
        """Fetch up to :data:`MAX_IDS_PER_CALL` records. Unknown ids are absent."""
        if not ids:
            return {}
        if len(ids) > MAX_IDS_PER_CALL:
            raise ValueError(f"{len(ids)} ids requested; the API allows {MAX_IDS_PER_CALL}")
        key = f"bacdive/fetch_{min(ids):06d}-{max(ids):06d}"
        url = f"{self.base_url}/fetch/{';'.join(str(i) for i in ids)}"
        payload = self.session.get_json(url, key=key)
        results = payload.get("results") or {}
        if not isinstance(results, dict):
            return {}
        return results

    def iter_records(
        self,
        start: int = 1,
        stop: int = HIGHEST_KNOWN_ID,
        batch_size: int = MAX_IDS_PER_CALL,
    ) -> Iterator[dict]:
        """Sweep the id space and yield every record that exists.

        BacDive publishes no endpoint that enumerates its ids, so a sweep of the
        id space in batches is the only complete enumeration available.
        """
        batch_size = min(batch_size, MAX_IDS_PER_CALL)
        for first in range(start, stop + 1, batch_size):
            ids = list(range(first, min(first + batch_size, stop + 1)))
            records = self.fetch_ids(ids)
            log.debug("ids %d-%d: %d records", ids[0], ids[-1], len(records))
            for record in records.values():
                if isinstance(record, dict):
                    yield record


def iter_cached_records(cache_dir: Path) -> Iterator[dict]:
    """Yield every BacDive record already in the raw cache. No network.

    Lets a later step re-read fields that step 1 did not flatten, without
    re-fetching 104,316 records.
    """
    for path in sorted(Path(cache_dir).glob("*.json.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            payload = json.load(fh)
        results = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(results, dict):
            continue
        for record in results.values():
            if isinstance(record, dict):
                yield record


def _as_list(value: Any) -> list[dict]:
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return [v for v in value if isinstance(v, dict)]
    return []


def mediadive_id(link: str | None) -> str | None:
    """Return the MediaDive medium id in *link*, or None for other hosts.

    The id is a string: "1" and "1a" are different media.
    """
    if not link:
        return None
    match = _MEDIADIVE_MEDIUM.search(link)
    return match.group(1) if match else None


def taxonomy(record: dict) -> dict:
    """Taxonomic ranks for a record, with None where BacDive gives nothing.

    A rank may be None for a record that is not classified that far down.
    A rank that is None for every record means the field name is wrong.
    """
    block = record.get("Name and taxonomic classification") or {}
    if not isinstance(block, dict):
        block = {}
    lpsn = block.get("LPSN") if isinstance(block.get("LPSN"), dict) else {}
    out = {rank: block.get(rank) or lpsn.get(rank) for rank in TAXONOMIC_RANKS}
    out["strain_designation"] = block.get("strain designation")
    out["type_strain"] = block.get("type strain")
    return out


def accessions(record: dict) -> dict:
    """Sequence accessions, for later matching against GTDB.

    Empty for a single record is normal: most BacDive strains have no
    sequenced genome. Empty across a whole run is not, and rule 7 says the
    caller must check that -- see :func:`magmedia.checks.assert_extracted`.
    """
    block = record.get("Sequence information") or {}
    if not isinstance(block, dict):
        block = {}
    genomes, rrna = [], []
    # BacDive spells these "Genome sequences" and "16S sequences", and the
    # genome entry carries "INSDC accession" where the 16S entry carries
    # "accession".
    for entry in _as_list(block.get("Genome sequences")):
        value = entry.get("INSDC accession") or entry.get("accession")
        if value:
            genomes.append(str(value))
    for entry in _as_list(block.get("16S sequences")):
        value = entry.get("accession") or entry.get("INSDC accession")
        if value:
            rrna.append(str(value))
    return {"genome_accessions": genomes, "accessions_16s": rrna}


def strain_media_rows(record: dict) -> list[dict]:
    """One row per (strain, culture medium) pair named in *record*.

    Nothing is filtered: media without a MediaDive link, media recorded with
    growth "no", and strains with no medium at all are all represented, so that
    step 2 decides exclusions with the numbers in hand.
    """
    general = record.get("General") or {}
    bacdive_id = general.get("BacDive-ID")
    base = {
        "bacdive_id": bacdive_id,
        "dsm_number": general.get("DSM-Number"),
        **taxonomy(record),
        **accessions(record),
    }

    conditions = record.get("Culture and growth conditions") or {}
    if not isinstance(conditions, dict):
        conditions = {}
    media = _as_list(conditions.get("culture medium"))
    if not media:
        return [{**base, "medium_name": None, "medium_link": None,
                 "mediadive_id": None, "growth": None, "has_composition": False}]

    rows = []
    for medium in media:
        link = medium.get("link")
        rows.append(
            {
                **base,
                "medium_name": medium.get("name"),
                "medium_link": link,
                "mediadive_id": mediadive_id(link),
                "growth": medium.get("growth"),
                "has_composition": bool(medium.get("composition")),
            }
        )
    return rows
