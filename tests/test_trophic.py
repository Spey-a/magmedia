"""Trophic description: nitrogen detection and the descriptive flags."""

from __future__ import annotations

import pytest

from magmedia import trophic


def comp(*pairs):
    return [{"name": name, "g_l": g_l} for name, g_l in pairs]


@pytest.mark.parametrize(
    "name",
    ["NH4Cl", "(NH4)2SO4", "NaNO3", "KNO3", "Ca(NO3)2 x 4H2O", "Urea",
     "Ammonium chloride", "L-Glutamate", "Yeast extract", "Peptone"],
)
def test_bulk_nitrogen_sources_are_recognised(name):
    """NH4Cl is the most common one here and a word-boundary regex misses it."""
    assert trophic.has_bulk_nitrogen_source(comp((name, 1.0)))


@pytest.mark.parametrize("name", ["NaCl", "KH2PO4", "MgSO4 x 7H2O", "Na2S x 9H2O",
                                  "Glucose", "Na-acetate", "Agar", "Sulfur"])
def test_nitrogen_free_ingredients_are_not_flagged(name):
    assert not trophic.has_bulk_nitrogen_source(comp((name, 1.0)))


def test_trace_chelators_do_not_count_as_a_nitrogen_source():
    """Fe-NH4-citrate and Co(NO3)2 sit near 0.005 g/l; they feed nobody."""
    assert not trophic.has_bulk_nitrogen_source(
        comp(("Fe-NH4-citrate", 0.0048), ("Co(NO3)2 x 6H2O", 0.00005))
    )


def test_an_unquantified_nitrogen_compound_counts():
    assert trophic.has_bulk_nitrogen_source([{"name": "NH4Cl", "g_l": None}])


def test_flags_can_overlap():
    flags = trophic.describe("Cyanobacteriota", [], nitrogen_free_medium=True)
    assert flags["phototroph"] and flags["diazotroph"]
    assert not flags["undetermined"]


def test_undetermined_when_nothing_is_known():
    flags = trophic.describe("Pseudomonadota", [], nitrogen_free_medium=False)
    assert flags["undetermined"]


def test_ambiguous_phyla_are_not_guessed():
    """Thermodesulfobacteriota holds both lithotrophs and organotrophs."""
    for phylum in trophic.AMBIGUOUS_PHYLA:
        flags = trophic.describe(phylum, [], nitrogen_free_medium=False)
        assert not flags["chemolithotroph"]


def test_anaerobe_and_aerobe_come_from_the_oxygen_field():
    assert trophic.describe("X", ["anaerobe"], False)["anaerobe"]
    assert trophic.describe("X", ["obligate aerobe"], False)["aerobic_heterotroph"]
