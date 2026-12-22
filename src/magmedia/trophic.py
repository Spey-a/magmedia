"""A provisional trophic description of the dataset. NOT a pipeline input.

This exists to answer one planning question: how much work does the per-class
exchange configuration in step 4 actually carry? It labels strains from what
we already have -- BacDive's oxygen field, the lineage, and whether the recipe
contains a bulk nitrogen source.

**Rule 1 forbids using any of this in the pipeline.** BacDive's oxygen
tolerance is a published phenotype table about the test taxon, and the lineage
hints are not genome evidence. Step 4 calls trophic class from the genome --
nitrogenase genes, carbon fixation pathways, photosystems, hydrogenases -- and
nothing here may stand in for that. The labels are written to ``results/`` for
reading, never to the qualified set the pipeline consumes.

The labels are flags, not one class each: a cyanobacterium growing on a
nitrogen-free medium is both a phototroph and a diazotroph, and collapsing
that into a single column would hide it.
"""

from __future__ import annotations

import re
from typing import Any

#: Phyla whose cultured members are overwhelmingly photoautotrophic.
PHOTOTROPH_PHYLA = {"Cyanobacteriota", "Cyanobacteria"}

#: Phyla whose cultured members are overwhelmingly chemolithotrophic:
#: methanogens, hydrogen oxidisers, ammonia oxidisers.
CHEMOLITHOTROPH_PHYLA = {
    "Methanobacteriota",
    "Euryarchaeota",
    "Aquificota",
    "Aquificae",
    "Nitrospirota",
    "Nitrospirae",
    "Nitrososphaerota",
}

#: Deliberately absent from the sets above. Thermodesulfobacteriota holds both
#: hydrogen-oxidising and organotrophic sulfate reducers, and the split is not
#: callable from phylum alone; it is left undetermined rather than guessed.
AMBIGUOUS_PHYLA = {"Thermodesulfobacteriota", "Deferribacterota"}

ANAEROBE_TERMS = {"anaerobe", "obligate anaerobe", "strictly anaerobic", "anaerobic"}
AEROBE_TERMS = {"aerobe", "obligate aerobe", "aerobic"}

#: Compounds that supply nitrogen in bulk. Matched on the ingredient name.
#: No word boundaries around the formula fragments: a boundary between "NH4"
#: and "Cl" does not exist, so r"\bNH4\b" misses NH4Cl, which is the most
#: common nitrogen source in these recipes. The concentration threshold below
#: is what keeps trace chelators such as Fe-NH4-citrate out, not the regex.
_NITROGEN_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"NH4", r"NH3", r"NH2", r"ammoni", r"NO3", r"NO2", r"nitrate",
        r"nitrite", r"urea", r"peptone", r"tryptone", r"yeast extract",
        r"casein", r"casamino", r"glutam", r"aspart", r"alanin", r"arginin",
        r"cystein", r"glycin", r"serin", r"amino acid", r"purin", r"pyrimidin",
    )
]

#: Below this, an N-bearing compound is a chelator or trace metal, not a
#: nitrogen source: Fe-NH4-citrate and Co(NO3)2 sit at ~0.005 g/l.
NITROGEN_BULK_THRESHOLD_G_L = 0.05


def oxygen_tolerance(record: dict) -> list[str]:
    """BacDive's oxygen tolerance values for a record. Descriptive only."""
    block = record.get("Physiology and metabolism") or {}
    if not isinstance(block, dict):
        return []
    entries = block.get("oxygen tolerance")
    if isinstance(entries, dict):
        entries = [entries]
    if not isinstance(entries, list):
        return []
    values = {
        e.get("oxygen tolerance")
        for e in entries
        if isinstance(e, dict) and e.get("oxygen tolerance")
    }
    return sorted(values)


def is_anaerobe(oxygen: list[str]) -> bool:
    return any(v.lower() in ANAEROBE_TERMS for v in oxygen)


def is_aerobe(oxygen: list[str]) -> bool:
    return any(v.lower() in AEROBE_TERMS for v in oxygen)


def has_bulk_nitrogen_source(composition: list[dict[str, Any]]) -> bool:
    """True if the recipe supplies nitrogen at more than trace level."""
    for row in composition:
        name = str(row.get("name") or "")
        if not any(p.search(name) for p in _NITROGEN_PATTERNS):
            continue
        g_l = row.get("g_l")
        if g_l is None or (isinstance(g_l, float) and g_l != g_l):
            return True  # unquantified but present; assume it is a real source
        if float(g_l) >= NITROGEN_BULK_THRESHOLD_G_L:
            return True
    return False


def describe(
    phylum: str | None,
    oxygen: list[str],
    nitrogen_free_medium: bool,
) -> dict[str, bool]:
    """Provisional flags for one strain. Several may be true at once."""
    phototroph = phylum in PHOTOTROPH_PHYLA
    chemolithotroph = phylum in CHEMOLITHOTROPH_PHYLA
    anaerobe = is_anaerobe(oxygen)
    aerobe = is_aerobe(oxygen)
    flags = {
        "phototroph": phototroph,
        "chemolithotroph": chemolithotroph,
        # A medium with no bulk nitrogen source can only support an organism
        # that fixes N2, so this one is inferred from our own recipes rather
        # than from a phenotype table.
        "diazotroph": nitrogen_free_medium,
        "anaerobe": anaerobe,
        "aerobic_heterotroph": aerobe and not phototroph and not chemolithotroph,
    }
    flags["undetermined"] = not any(flags.values())
    return flags
