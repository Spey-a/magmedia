"""Dataset filtering rules that need to be testable outside the script."""

from __future__ import annotations

import pandas as pd

#: Ingredients of undefined composition that still appear in media MediaDive
#: flags non-complex. A medium carrying one of these is "semi-defined".
UNDEFINED_INGREDIENTS = frozenset({"Yeast extract", "Trypticase peptone"})


def semi_defined_media(composition: pd.DataFrame) -> set[str]:
    """Medium ids whose composition carries an undefined ingredient."""
    hit = composition["name"].isin(UNDEFINED_INGREDIENTS)
    return set(composition.loc[hit, "medium_id"])


def mask_undefined(composition: pd.DataFrame) -> pd.DataFrame:
    """Drop the undefined ingredients, keeping the media themselves.

    Masking rather than excluding: dropping these media zeroed Chlorobiota
    and halved the methanogens, and a trophic class with no test taxa cannot
    be measured at all. See PLAN.md.
    """
    return composition[~composition["name"].isin(UNDEFINED_INGREDIENTS)].copy()
