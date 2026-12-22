"""Parsing of BacDive records, against a saved fixture."""

from __future__ import annotations

import pytest

from magmedia.bacdive import (
    MAX_IDS_PER_CALL,
    accessions,
    BacDiveClient,
    mediadive_id,
    strain_media_rows,
    taxonomy,
)
from magmedia.fetch import CachedSession

from conftest import FakeResponse


def client(tmp_path, fake_http, timeline):
    session = CachedSession(
        cache_dir=tmp_path,
        session=fake_http,
        sleep=timeline["sleep"],
        clock=timeline["clock"],
        min_interval=0,
    )
    return BacDiveClient(session)


def test_fetch_ids_builds_a_semicolon_list(tmp_path, fake_http, timeline, bacdive_batch):
    api = client(tmp_path, fake_http, timeline)
    fake_http.queue(FakeResponse(bacdive_batch))

    records = api.fetch_ids([623, 688, 689])

    assert fake_http.calls[0].endswith("/fetch/623;688;689")
    assert set(records) == {"623", "688", "689"}


def test_fetch_ids_refuses_more_than_the_api_allows(tmp_path, fake_http, timeline):
    api = client(tmp_path, fake_http, timeline)
    with pytest.raises(ValueError, match="allows 100"):
        api.fetch_ids(list(range(MAX_IDS_PER_CALL + 1)))


def test_fetch_ids_with_nothing_makes_no_request(tmp_path, fake_http, timeline):
    api = client(tmp_path, fake_http, timeline)
    assert api.fetch_ids([]) == {}
    assert fake_http.calls == []


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("https://mediadive.dsmz.de/medium/1", "1"),
        ("https://mediadive.dsmz.de/medium/1a", "1a"),
        ("https://mediadive.dsmz.de/medium/514b", "514b"),
        ("https://catalogue-crbip.pasteur.fr/fiche_milieu.xhtml?crbip=72", None),
        (None, None),
        ("", None),
    ],
)
def test_mediadive_id_only_matches_mediadive_links(link, expected):
    assert mediadive_id(link) == expected


def test_suffixed_and_plain_medium_ids_are_different_media():
    """Half of MediaDive's ids carry a letter suffix; truncating them mis-joins."""
    assert mediadive_id("https://mediadive.dsmz.de/medium/1a") != mediadive_id(
        "https://mediadive.dsmz.de/medium/1"
    )


def test_taxonomy_reads_the_ranks(bacdive_batch):
    record = bacdive_batch["results"]["688"]
    taxa = taxonomy(record)
    assert taxa["domain"] == "Bacteria"
    assert taxa["genus"]
    assert taxa["species"]
    assert set(taxa) >= {"phylum", "class", "order", "family", "type_strain"}


def test_a_dict_medium_yields_one_row(bacdive_batch):
    rows = strain_media_rows(bacdive_batch["results"]["688"])
    assert len(rows) == 1
    assert rows[0]["medium_name"]
    assert rows[0]["bacdive_id"] == 688


def test_a_list_of_media_yields_one_row_each(bacdive_batch):
    record = bacdive_batch["results"]["689"]
    media = record["Culture and growth conditions"]["culture medium"]
    rows = strain_media_rows(record)
    assert len(rows) == len(media) > 1
    assert all(row["bacdive_id"] == 689 for row in rows)


def test_a_strain_without_a_medium_still_yields_a_row(bacdive_batch):
    rows = strain_media_rows(bacdive_batch["results"]["623"])
    assert len(rows) == 1
    assert rows[0]["medium_name"] is None
    assert rows[0]["mediadive_id"] is None


def test_nothing_is_filtered_out(bacdive_batch):
    """Rows for non-MediaDive media and for growth "no" must survive."""
    rows = [r for rec in bacdive_batch["results"].values() for r in strain_media_rows(rec)]
    assert any(r["medium_name"] and r["mediadive_id"] is None for r in rows), (
        "media hosted elsewhere must be kept for step 2 to count them"
    )


def test_accessions_use_bacdives_own_field_names(bacdive_with_sequences):
    """"Genome sequences" is plural and its id field is "INSDC accession"."""
    record = next(iter(bacdive_with_sequences["results"].values()))
    found = accessions(record)
    assert found["genome_accessions"], "genome accession not picked up"
    assert found["accessions_16s"], "16S accession not picked up"
    assert all(a.startswith(("GCA_", "GCF_")) for a in found["genome_accessions"])


def test_accessions_are_empty_when_absent():
    assert accessions({}) == {"genome_accessions": [], "accessions_16s": []}
    assert accessions({"Sequence information": {}}) == {
        "genome_accessions": [],
        "accessions_16s": [],
    }
