"""Step 1: fetch strain to medium links from BacDive and recipes from MediaDive.

Fetching only. Nothing is filtered and no exclusion decision is made here --
that is step 2, and it is decided with the counts this script reports.

Everything is cached under data/raw/, so a second run makes no network calls.

    python scripts/01_fetch_strain_media.py
    python scripts/01_fetch_strain_media.py --stop 2000   # a small slice
"""

from __future__ import annotations

import argparse
import logging
from collections import Counter
from pathlib import Path

import pandas as pd

from magmedia.bacdive import HIGHEST_KNOWN_ID, BacDiveClient, strain_media_rows
from magmedia.checks import EmptyExtraction, assert_extracted, assert_non_empty
from magmedia.fetch import CachedSession, FetchError
from magmedia.mediadive import MediaDiveClient

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=int, default=1, help="first BacDive id")
    p.add_argument("--stop", type=int, default=HIGHEST_KNOWN_ID, help="last BacDive id")
    p.add_argument("--min-interval", type=float, default=0.34, help="seconds between requests")
    p.add_argument("--verbose", action="store_true")
    return p.parse_args()


def fetch_bacdive(session: CachedSession, start: int, stop: int) -> pd.DataFrame:
    client = BacDiveClient(session)
    rows: list[dict] = []
    strains = 0
    for record in client.iter_records(start=start, stop=stop):
        strains += 1
        rows.extend(strain_media_rows(record))
        if strains % 5000 == 0:
            print(f"  ... {strains} strains, {len(rows)} rows")
    print(f"  {strains} strain records, {len(rows)} strain-medium rows")
    frame = pd.DataFrame(rows)

    # Rule 7: a guessed field name looks exactly like absent data from here.
    assert_non_empty(frame, context="BacDive strain-medium rows")
    counts = assert_extracted(
        frame,
        [
            "bacdive_id",
            "domain",
            "phylum",
            "genus",
            "species",
            "type_strain",
            "medium_name",
            "medium_link",
            "mediadive_id",
            "growth",
            "genome_accessions",
            "accessions_16s",
        ],
        context="BacDive extraction",
    )
    print("  non-empty per column: " + ", ".join(f"{k}={v:,}" for k, v in counts.items()))
    return frame


def fetch_mediadive(session: CachedSession, medium_ids: list[str]) -> tuple:
    client = MediaDiveClient(session)

    media = pd.DataFrame(client.list_media())
    if "id" in media:
        media["id"] = media["id"].astype(str)
    print(f"  {len(media)} media in MediaDive")
    assert_non_empty(media, context="MediaDive media list")
    assert_extracted(media, ["id", "name", "complex_medium"], context="MediaDive media list")

    ingredients = pd.DataFrame(client.list_ingredients())
    print(f"  {len(ingredients)} ingredients in MediaDive")
    assert_non_empty(ingredients, context="MediaDive ingredients")
    assert_extracted(ingredients, ["id", "name"], context="MediaDive ingredients")

    comp_rows: list[dict] = []
    without: list[str] = []
    for n, medium_id in enumerate(medium_ids, start=1):
        items = client.medium_composition(medium_id)
        if items is None:
            without.append(medium_id)
            continue
        for item in items:
            comp_rows.append({"medium_id": medium_id, **item})
        if n % 250 == 0:
            print(f"  ... compositions for {n}/{len(medium_ids)} media")
    composition = pd.DataFrame(comp_rows)
    assert_non_empty(composition, context="MediaDive compositions")
    assert_extracted(
        composition,
        ["medium_id", "name", "g_l", "mmol_l"],
        context="MediaDive compositions",
        allowed_empty={
            # Not every ingredient has a molar mass recorded, so mmol_l can be
            # blank throughout a small slice; it is not blank over the full run.
            "mmol_l": "MediaDive leaves mmol/l null for ingredients with no molar mass",
        },
    )
    print(
        f"  {len(composition)} composition rows for "
        f"{len(medium_ids) - len(without)} media; {len(without)} media have none"
    )

    return media, ingredients, composition, without


def report(
    strain_media: pd.DataFrame,
    media: pd.DataFrame,
    composition: pd.DataFrame,
    no_composition: list[str],
) -> None:
    linked = strain_media[strain_media["mediadive_id"].notna()]
    print("\n" + "=" * 68)
    print("STEP 1 COUNTS -- nothing filtered; these decide step 2")
    print("=" * 68)
    print(f"strain records fetched          {strain_media['bacdive_id'].nunique():>8,}")
    print(f"strains with >=1 medium named   {strain_media[strain_media['medium_name'].notna()]['bacdive_id'].nunique():>8,}")
    print(f"strains with a MediaDive medium {linked['bacdive_id'].nunique():>8,}")
    print(f"strain-medium pairs (any)       {strain_media['medium_name'].notna().sum():>8,}")
    print(f"strain-medium pairs (MediaDive) {len(linked):>8,}")
    print(f"unique media named (any)        {strain_media['medium_name'].nunique():>8,}")
    print(f"unique MediaDive media used     {linked['mediadive_id'].nunique():>8,}")
    print(f"media with a composition pulled {composition['medium_id'].nunique() if len(composition) else 0:>8,}")
    print(f"media MediaDive has no composition for {len(no_composition):>3,}")
    pairs_without = len(linked[linked["mediadive_id"].isin(set(no_composition))])
    print(f"strain-medium pairs affected by that {pairs_without:>7,}")

    if len(media) and "complex_medium" in media:
        used = set(linked["mediadive_id"].dropna().astype(str))
        sub = media[media["id"].isin(used)]
        flag = sub["complex_medium"].value_counts(dropna=False)
        print("\ncomplex_medium flag, over the MediaDive media our strains use:")
        for value, n in flag.items():
            print(f"  {str(value):<12} {n:>8,}")

    print("\nphylum distribution, strains with a MediaDive medium:")
    counts = Counter(linked["phylum"].fillna("(none)"))
    total = sum(counts.values()) or 1
    for phylum, n in counts.most_common(25):
        print(f"  {phylum:<28} {n:>8,}  {100 * n / total:>5.1f}%")
    if len(counts) > 25:
        print(f"  ... and {len(counts) - 25} more phyla")


def main() -> int:
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    INTERIM.mkdir(parents=True, exist_ok=True)
    session = CachedSession(cache_dir=RAW, min_interval=args.min_interval)

    try:
        print(f"BacDive: ids {args.start}-{args.stop}")
        strain_media = fetch_bacdive(session, args.start, args.stop)

        # Ids stay text: "1" and "1a" are different media.
        medium_ids = sorted({str(v) for v in strain_media["mediadive_id"].dropna().unique()})
        print(f"MediaDive: {len(medium_ids)} media referenced by BacDive strains")
        media, ingredients, composition, no_composition = fetch_mediadive(session, medium_ids)
    except FetchError as exc:
        print(f"\nABORTED: {exc}")
        return 1
    except EmptyExtraction as exc:
        print(f"\nABORTED, nothing extracted: {exc}")
        return 1

    strain_media.to_parquet(INTERIM / "strain_media.parquet", index=False)
    media.to_parquet(INTERIM / "mediadive_media.parquet", index=False)
    ingredients.to_parquet(INTERIM / "mediadive_ingredients.parquet", index=False)
    composition.to_parquet(INTERIM / "mediadive_composition.parquet", index=False)

    report(strain_media, media, composition, no_composition)
    print(
        f"\nnetwork requests {session.requests_made:,}, cache hits {session.cache_hits:,}"
        f"\nwrote four tables to {INTERIM}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
