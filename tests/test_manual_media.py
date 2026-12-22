"""Hand-read DSMZ recipes: arithmetic, provenance, and what is left out."""

from __future__ import annotations

import pytest

from magmedia import manual_media


def test_the_five_defined_cyanobacteria_media_are_present():
    assert set(manual_media.MANUAL_MEDIA) == {"1672", "1674", "1676", "1679", "1732"}


def test_the_complex_one_is_excluded_with_a_reason():
    """1693 is 30 ml/l soil extract; rule 5 excludes, never approximates."""
    assert "1693" not in manual_media.MANUAL_MEDIA
    assert "soil extract" in manual_media.EXCLUDED_BY_HAND["1693"]


def test_stock_dilution_arithmetic():
    """33.3 ml/l of a 250 g/l stock is 8.325 g/l."""
    rows = {r["name"]: r["g_l"] for r in manual_media.composition("1672")}
    assert rows["NaCl"] == pytest.approx(8.325)
    assert rows["MgSO4 x 7H2O"] == pytest.approx(1.155)
    assert rows["Vitamin B12"] == pytest.approx(0.00002)


def test_a_directly_stated_concentration_is_used_as_is():
    rows = {r["name"]: r["g_l"] for r in manual_media.composition("1732")}
    assert rows["NaNO3"] == pytest.approx(0.480)
    # 135 mg made up to 500 ml, then 10 ml/l.
    assert rows["FeCl3 x 6H2O"] == pytest.approx(0.0027)
    # 310 mg per 100 ml, then 0.08 ml/l.
    assert rows["H3BO3"] == pytest.approx(0.000248)


def test_copper_is_absent_from_the_minus_copper_medium():
    names = {r["name"] for r in manual_media.composition("1674")}
    assert "CuSO4 x 5H2O" not in names
    assert "H3BO3" in names


def test_every_row_carries_its_provenance():
    for row in manual_media.all_compositions():
        assert row["source"] == "DSMZ PDF"
        assert row["source_url"].endswith(".pdf")
        assert row["medium_id"] in row["source_url"]


def test_the_nitrogen_free_media_really_have_no_bulk_nitrogen():
    """BA- and ASN3- are for diazotrophs; the minus sign means no N."""
    from magmedia import trophic

    for medium_id in ("1672", "1676"):
        assert not trophic.has_bulk_nitrogen_source(manual_media.composition(medium_id))
    # 2xASN3 adds NaNO3 at 0.75 g/l, so it is not nitrogen-free.
    assert trophic.has_bulk_nitrogen_source(manual_media.composition("1679"))


def test_media_table_matches_the_compositions():
    table = {m["id"] for m in manual_media.media_table()}
    assert table == set(manual_media.MANUAL_MEDIA)
    assert all(m["complex_medium"] == 0 for m in manual_media.media_table())

