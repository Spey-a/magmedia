"""Step 2: filter the fetched material down to the qualified benchmark set.

Every filter step prints before and after counts and writes one row per
excluded medium or strain to data/processed/exclusions.csv with a
machine-readable reason, so that nothing leaves the dataset silently.

Reads only data/interim/ (written by 01) plus the hand-read DSMZ recipes in
magmedia.manual_media. Makes no network calls.

    python scripts/02_filter_dataset.py
"""

from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path

import pandas as pd

from magmedia import manual_media, trophic
from magmedia.filtering import UNDEFINED_INGREDIENTS, mask_undefined, semi_defined_media
from magmedia.bacdive import iter_cached_records
from magmedia.checks import EmptyExtraction, assert_extracted, assert_non_empty

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"

exclusions: list[dict] = []


def exclude(level: str, identifier: str, reason: str, detail: str = "") -> None:
    exclusions.append(
        {"level": level, "id": str(identifier), "reason": reason, "detail": detail}
    )


def step(name: str, before: int, after: int, unit: str = "strains") -> None:
    lost = before - after
    print(f"  {name:<34} {before:>7,} -> {after:>7,} {unit}  ({lost:,} removed)")


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    pairs = pd.read_parquet(INTERIM / "strain_media.parquet")
    media = pd.read_parquet(INTERIM / "mediadive_media.parquet")
    comp = pd.read_parquet(INTERIM / "mediadive_composition.parquet")
    for frame, name in ((pairs, "strain_media"), (media, "media"), (comp, "composition")):
        assert_non_empty(frame, context=f"interim {name}")
    return pairs, media, comp


def add_manual_media(media: pd.DataFrame, comp: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fold in the DSMZ recipes read by hand, tagged with their provenance."""
    manual_rows = manual_media.media_table()
    manual_comp = manual_media.all_compositions()
    print(f"  + {len(manual_rows)} media read from DSMZ PDFs, "
          f"{len(manual_comp)} composition rows")
    for medium_id, why in manual_media.EXCLUDED_BY_HAND.items():
        exclude("medium", medium_id, "complex_medium_read_by_hand", why)

    if "source" not in media.columns:
        media = media.assign(source="MediaDive API")
    media = pd.concat([media, pd.DataFrame(manual_rows)], ignore_index=True)

    if "source" not in comp.columns:
        # Empty string rather than NA: an all-NA column makes pandas warn
        # about dtype inference on concat, and the value is never read.
        comp = comp.assign(source="MediaDive API", source_url="")
    comp = pd.concat([comp, pd.DataFrame(manual_comp)], ignore_index=True)

    assert_extracted(
        pd.DataFrame(manual_comp), ["medium_id", "name", "g_l", "source"],
        context="hand-read DSMZ compositions",
    )
    return media, comp


def filter_pairs(pairs: pd.DataFrame, media: pd.DataFrame, comp: pd.DataFrame) -> pd.DataFrame:
    print("\nFILTER STEPS")
    flags = media.set_index("id")["complex_medium"]
    with_comp = set(comp["medium_id"])

    n0 = pairs["bacdive_id"].nunique()

    # 1. a medium must be recorded at all
    named = pairs[pairs["medium_name"].notna()]
    for sid in set(pairs["bacdive_id"]) - set(named["bacdive_id"]):
        exclude("strain", sid, "no_medium_recorded")
    step("1. medium recorded", n0, named["bacdive_id"].nunique())

    # 2. the medium must resolve to one we hold a composition for
    resolved = named[named["mediadive_id"].notna()]
    unresolved = named[named["mediadive_id"].isna()]
    for medium_name, n in Counter(unresolved["medium_name"].dropna()).items():
        exclude("medium", medium_name, "not_a_mediadive_medium", f"{n} pairs")
    step("2. medium is in MediaDive", named["bacdive_id"].nunique(),
         resolved["bacdive_id"].nunique())

    held = resolved[resolved["mediadive_id"].isin(with_comp)]
    for medium_id in sorted(set(resolved["mediadive_id"]) - with_comp):
        exclude("medium", medium_id, "no_molecular_composition")
    step("3. composition available", resolved["bacdive_id"].nunique(),
         held["bacdive_id"].nunique())

    # 4. complex media are excluded, not approximated (rule 5)
    complex_ids = {m for m in set(held["mediadive_id"]) if flags.get(m) == 1}
    for medium_id in sorted(complex_ids):
        exclude("medium", medium_id, "complex_medium")
    defined = held[~held["mediadive_id"].isin(complex_ids)]
    step("4. not a complex medium", held["bacdive_id"].nunique(),
         defined["bacdive_id"].nunique())

    # 5. semi-defined media are KEPT, with the undefined component masked.
    # Excluding them zeroed Chlorobiota and halved the methanogens; see PLAN.md.
    semi = semi_defined_media(comp) & set(defined["mediadive_id"])
    for medium_id in sorted(semi):
        for name in sorted(
            set(comp[(comp["medium_id"] == medium_id)
                     & (comp["name"].isin(UNDEFINED_INGREDIENTS))]["name"])
        ):
            exclude("ingredient", f"{medium_id}:{name}",
                    "masked_undefined_component",
                    "medium kept, component removed from the composition")
    step("5. semi-defined kept, masked", defined["bacdive_id"].nunique(),
         defined["bacdive_id"].nunique())
    print(f"       {len(semi)} media masked: {', '.join(sorted(semi))}")
    fully = defined

    # 6. a genome is required; rule 1 means the benchmark runs on one
    qualified = fully[fully["genome_accessions"].apply(len) > 0].copy()
    for sid in set(fully["bacdive_id"]) - set(qualified["bacdive_id"]):
        exclude("strain", sid, "no_genome_accession")
    step("6. genome accession present", fully["bacdive_id"].nunique(),
         qualified["bacdive_id"].nunique())

    # The flag step 7 splits on, so every result can be reported both ways.
    qualified["semi_defined_masked"] = qualified["mediadive_id"].isin(semi)
    n_masked = qualified[qualified["semi_defined_masked"]]["bacdive_id"].nunique()
    print(f"\n  strains resting on a masked medium: {n_masked} "
          f"({100 * n_masked / qualified['bacdive_id'].nunique():.1f}%)")
    return qualified, semi


def read_oxygen(strain_ids: set) -> dict[int, list[str]]:
    """BacDive oxygen tolerance from the raw cache, for the qualified strains."""
    found: dict[int, list[str]] = {}
    for record in iter_cached_records(ROOT / "data" / "raw" / "bacdive"):
        bacdive_id = (record.get("General") or {}).get("BacDive-ID")
        if bacdive_id not in strain_ids:
            continue
        values = trophic.oxygen_tolerance(record)
        if values:
            found[bacdive_id] = values
    return found


def describe_trophy(qualified: pd.DataFrame, comp: pd.DataFrame, oxygen: dict) -> pd.DataFrame:
    """Provisional trophic flags. Descriptive only -- never a pipeline input."""
    by_medium = {m: g.to_dict("records") for m, g in comp.groupby("medium_id")}
    rows = []
    for strain in qualified.drop_duplicates("bacdive_id").itertuples():
        media_ids = set(
            qualified[qualified["bacdive_id"] == strain.bacdive_id]["mediadive_id"]
        )
        nitrogen_free = all(
            not trophic.has_bulk_nitrogen_source(by_medium.get(m, [])) for m in media_ids
        )
        flags = trophic.describe(
            strain.phylum, oxygen.get(strain.bacdive_id, []), nitrogen_free
        )
        rows.append({"bacdive_id": strain.bacdive_id, "phylum": strain.phylum,
                     "oxygen": "; ".join(oxygen.get(strain.bacdive_id, [])), **flags})
    return pd.DataFrame(rows)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)

    pairs, media, comp = load()
    print(f"loaded {len(pairs):,} strain-medium rows, {len(media):,} media, "
          f"{len(comp):,} composition rows")
    media, comp = add_manual_media(media, comp)

    qualified, semi = filter_pairs(pairs, media, comp)
    # The masked composition is what steps 4 and 5 consume.
    comp = mask_undefined(comp)
    assert_non_empty(qualified, context="qualified set")
    assert_extracted(
        qualified,
        ["bacdive_id", "mediadive_id", "phylum", "genus", "species",
         "genome_accessions", "semi_defined_masked"],
        context="qualified set",
    )

    oxygen = read_oxygen(set(qualified["bacdive_id"]))
    trophy = describe_trophy(qualified, comp, oxygen)

    qualified.to_parquet(PROCESSED / "qualified_strains.parquet", index=False)
    comp[comp["medium_id"].isin(set(qualified["mediadive_id"]))].to_parquet(
        PROCESSED / "medium_composition.parquet", index=False
    )
    pd.DataFrame(exclusions).to_csv(PROCESSED / "exclusions.csv", index=False)
    trophy.to_csv(RESULTS / "dataset_trophic_description.csv", index=False)

    n = qualified["bacdive_id"].nunique()
    print("\n" + "=" * 68)
    print("QUALIFIED SET")
    print("=" * 68)
    print(f"strains {n:,} | species {qualified['species'].nunique():,} | "
          f"genera {qualified['genus'].nunique():,} | "
          f"media {qualified['mediadive_id'].nunique():,} | "
          f"phyla {qualified['phylum'].nunique()}")
    masked = qualified[qualified["semi_defined_masked"]]["bacdive_id"].nunique()
    print(f"of which resting on a masked semi-defined medium: {masked}")
    print(f"\nexclusions written: {len(exclusions):,} rows")
    print(pd.DataFrame(exclusions)["reason"].value_counts().to_string())

    print("\nPROVISIONAL TROPHIC DESCRIPTION (descriptive only, not a pipeline input)")
    for flag in ("phototroph", "chemolithotroph", "diazotroph", "anaerobe",
                 "aerobic_heterotroph", "undetermined"):
        k = int(trophy[flag].sum())
        print(f"  {flag:<22} {k:>4}  {100 * k / len(trophy):>5.1f}%")
    print(f"  (flags overlap; {len(trophy)} strains total)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except EmptyExtraction as exc:
        print(f"\nABORTED, a filter step produced nothing: {exc}")
        raise SystemExit(1) from exc
