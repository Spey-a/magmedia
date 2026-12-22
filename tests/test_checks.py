"""Rule 7: an extraction that finds nothing must fail loudly."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from magmedia.checks import EmptyExtraction, assert_extracted, assert_non_empty


def test_a_column_that_is_all_none_raises():
    frame = pd.DataFrame({"id": [1, 2], "accession": [None, None]})
    with pytest.raises(EmptyExtraction, match="accession"):
        assert_extracted(frame, ["id", "accession"], context="test")


def test_a_column_of_empty_lists_raises():
    """The genome-accession bug: lists, all empty, no complaint anywhere."""
    frame = pd.DataFrame({"id": [1, 2], "genome_accessions": [[], []]})
    with pytest.raises(EmptyExtraction, match="genome_accessions"):
        assert_extracted(frame, ["genome_accessions"], context="test")


def test_one_value_is_enough():
    frame = pd.DataFrame({"genome_accessions": [[], ["GCA_1"], []]})
    assert assert_extracted(frame, ["genome_accessions"], context="test") == {
        "genome_accessions": 1
    }


def test_numpy_arrays_from_parquet_are_understood():
    frame = pd.DataFrame({"acc": [np.array([], dtype=object), np.array(["GCA_1"])]})
    assert assert_extracted(frame, ["acc"], context="test") == {"acc": 1}


def test_an_allowed_empty_column_passes_with_its_reason():
    frame = pd.DataFrame({"id": [1], "mmol_l": [None]})
    counts = assert_extracted(
        frame,
        ["id", "mmol_l"],
        context="test",
        allowed_empty={"mmol_l": "not every ingredient has a molar mass"},
    )
    assert counts["mmol_l"] == 0


def test_a_missing_column_is_not_the_same_as_an_empty_one():
    frame = pd.DataFrame({"id": [1]})
    with pytest.raises(EmptyExtraction, match="missing entirely"):
        assert_extracted(frame, ["id", "absent"], context="test")


def test_an_empty_table_raises():
    with pytest.raises(EmptyExtraction, match="no rows at all"):
        assert_non_empty(pd.DataFrame(), context="test")


def test_counts_are_returned_for_reporting():
    frame = pd.DataFrame({"a": [1, None, 3], "b": ["x", "y", None]})
    assert assert_extracted(frame, ["a", "b"], context="test") == {"a": 2, "b": 2}
