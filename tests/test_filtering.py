"""Semi-defined media are masked, not dropped."""

from __future__ import annotations

import pandas as pd

from magmedia.filtering import UNDEFINED_INGREDIENTS, mask_undefined, semi_defined_media


def frame():
    return pd.DataFrame(
        [
            {"medium_id": "29", "name": "Yeast extract", "g_l": 1.0},
            {"medium_id": "29", "name": "NH4Cl", "g_l": 0.5},
            {"medium_id": "1", "name": "NaCl", "g_l": 5.0},
            {"medium_id": "141", "name": "Trypticase peptone", "g_l": 2.0},
        ]
    )


def test_semi_defined_media_are_found_by_their_undefined_ingredient():
    assert semi_defined_media(frame()) == {"29", "141"}


def test_masking_removes_the_ingredient_and_keeps_the_medium():
    masked = mask_undefined(frame())
    assert "29" in set(masked["medium_id"]), "the medium itself must survive"
    assert not set(masked["name"]) & UNDEFINED_INGREDIENTS
    assert len(masked) == 2


def test_masking_leaves_fully_defined_media_untouched():
    only_defined = frame()[frame()["medium_id"] == "1"]
    assert mask_undefined(only_defined).equals(only_defined)
