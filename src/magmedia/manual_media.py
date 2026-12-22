"""Compositions read by hand from DSMZ PDFs, for media MediaDive does not hold.

BacDive links six cyanobacteria media that 404 on both ``/medium/{id}`` and
``/medium-composition/{id}``. Five of them are defined and are transcribed
here from the published DSMZ recipe PDFs; the sixth, 1693 (Cyanobacteria
Medium ES), is complex -- 30 ml/l of soil extract made from garden soil -- and
is deliberately absent, because rule 5 excludes complex media rather than
approximating them.

Components are stored the way the PDF states them, as a volume of a stock
solution, and the g/l is computed by :func:`composition`. Transcribing the
arithmetic instead of the recipe would put a hand-calculated number in the
dataset with nothing to check it against.

Provenance travels with every row: ``source="DSMZ PDF"`` and the PDF URL, so
these are never mistaken for API data.
"""

from __future__ import annotations

from typing import Any

PDF_URL = "https://www.dsmz.de/microorganisms/medium/pdf/DSMZ_Medium{id}.pdf"

SOURCE = "DSMZ PDF"

#: Trace metal mix shared by media 1672, 1676 and 1679, as g/l *within the
#: mix*; the mix itself goes into the medium at 1.0 ml/l.
_TRACE_METAL_MIX = {
    "H3BO3": 2.86,
    "MnCl2 x 4H2O": 1.81,
    "ZnSO4 x 7H2O": 0.22,
    "Na2MoO4 x 2H2O": 0.39,
    # Given in the PDF as 10 ml of a 0.8 g/100 ml stock per litre of mix.
    "CuSO4 x 5H2O": 0.08,
    # 10 ml of a 0.5 g/100 ml stock per litre of mix.
    "Co(NO3)2 x 6H2O": 0.05,
}

_ASN3_TRACE = {**_TRACE_METAL_MIX, "H3BO3": 2.9}


def _from_mix(mix: dict[str, float], volume_ml_l: float) -> list[dict]:
    return [
        {"name": name, "volume_ml_l": volume_ml_l, "stock_g_l": g_l}
        for name, g_l in mix.items()
    ]


MANUAL_MEDIA: dict[str, dict[str, Any]] = {
    "1672": {
        "name": "Cyanobacteria Medium BA-",
        "complex_medium": 0,
        "nitrogen_free": True,
        "components": [
            {"name": "NaCl", "volume_ml_l": 33.3, "stock_g_l": 250},
            {"name": "MgCl2 x 6H2O", "volume_ml_l": 3.3, "stock_g_l": 200},
            {"name": "KCl", "volume_ml_l": 3.3, "stock_g_l": 50},
            {"name": "MgSO4 x 7H2O", "volume_ml_l": 3.3, "stock_g_l": 350},
            {"name": "CaCl2 x 2H2O", "volume_ml_l": 3.3, "stock_g_l": 50},
            {"name": "Na3-citrate x 2H2O", "volume_ml_l": 8.3, "stock_g_l": 0.6},
            {"name": "Na2-EDTA x 2H2O", "volume_ml_l": 8.3, "stock_g_l": 0.1},
            *_from_mix(_TRACE_METAL_MIX, 1.0),
            {"name": "K2HPO4 x 3H2O", "volume_ml_l": 4.15, "stock_g_l": 8.0},
            {"name": "Na2CO3", "volume_ml_l": 2.3, "stock_g_l": 20},
            {"name": "Fe-NH4-citrate", "volume_ml_l": 0.8, "stock_g_l": 6.0},
            {"name": "Vitamin B12", "volume_ml_l": 1.0, "stock_g_l": 0.02},
        ],
    },
    "1674": {
        "name": "Cyanobacteria Medium BG11- Cu",
        "complex_medium": 0,
        "nitrogen_free": False,
        "components": [
            {"name": "MgSO4 x 7H2O", "volume_ml_l": 10, "stock_g_l": 7.5},
            {"name": "CaCl2 x 2H2O", "volume_ml_l": 10, "stock_g_l": 3.6},
            {"name": "Na3-citrate x 2H2O", "volume_ml_l": 10, "stock_g_l": 0.6},
            {"name": "Na2-EDTA x 2H2O", "volume_ml_l": 10, "stock_g_l": 0.1},
            # Trace metal mix -Cu: copper is deliberately left out.
            *_from_mix(
                {k: v for k, v in {**_TRACE_METAL_MIX, "H3BO3": 2.9}.items()
                 if k != "CuSO4 x 5H2O"},
                1.0,
            ),
            # BG11-Mix, added at 2.0 ml/l.
            {"name": "K2HPO4 x 3H2O", "volume_ml_l": 2.0, "stock_g_l": 20},
            {"name": "Na2CO3", "volume_ml_l": 2.0, "stock_g_l": 10},
            {"name": "Fe-NH4-citrate", "volume_ml_l": 2.0, "stock_g_l": 3.0},
            {"name": "Vitamin B12", "volume_ml_l": 1.0, "stock_g_l": 0.02},
        ],
    },
    "1676": {
        "name": "Cyanobacteria Medium ASN3 -",
        "complex_medium": 0,
        "nitrogen_free": True,
        "components": [
            {"name": "NaCl", "volume_ml_l": 100, "stock_g_l": 250},
            {"name": "MgCl2 x 6H2O", "volume_ml_l": 10, "stock_g_l": 200},
            {"name": "KCl", "volume_ml_l": 10, "stock_g_l": 50},
            {"name": "MgSO4 x 7H2O", "volume_ml_l": 10, "stock_g_l": 350},
            {"name": "CaCl2 x 2H2O", "volume_ml_l": 10, "stock_g_l": 50},
            {"name": "Na3-citrate x 2H2O", "volume_ml_l": 5, "stock_g_l": 0.6},
            {"name": "Na2-EDTA x 2H2O", "volume_ml_l": 5, "stock_g_l": 0.1},
            *_from_mix(_ASN3_TRACE, 1.0),
            {"name": "K2HPO4 x 3H2O", "volume_ml_l": 2.5, "stock_g_l": 8.0},
            {"name": "Na2CO3", "volume_ml_l": 1.0, "stock_g_l": 20},
            {"name": "Fe-NH4-citrate", "volume_ml_l": 0.5, "stock_g_l": 6.0},
            {"name": "Vitamin B12", "volume_ml_l": 1.0, "stock_g_l": 0.02},
        ],
    },
    "1679": {
        "name": "Cyanobacteria Medium 2xASN3",
        "complex_medium": 0,
        "nitrogen_free": False,
        "components": [
            {"name": "NaCl", "volume_ml_l": 200, "stock_g_l": 250},
            {"name": "MgCl2 x 6H2O", "volume_ml_l": 20, "stock_g_l": 200},
            {"name": "KCl", "volume_ml_l": 20, "stock_g_l": 50},
            {"name": "MgSO4 x 7H2O", "volume_ml_l": 20, "stock_g_l": 350},
            {"name": "CaCl2 x 2H2O", "volume_ml_l": 20, "stock_g_l": 50},
            {"name": "Na3-citrate x 2H2O", "volume_ml_l": 10, "stock_g_l": 0.6},
            {"name": "Na2-EDTA x 2H2O", "volume_ml_l": 10, "stock_g_l": 0.1},
            *_from_mix(_ASN3_TRACE, 1.0),
            {"name": "NaNO3", "volume_ml_l": 2.5, "stock_g_l": 300},
            {"name": "K2HPO4 x 3H2O", "volume_ml_l": 2.5, "stock_g_l": 8.0},
            {"name": "Na2CO3", "volume_ml_l": 1.0, "stock_g_l": 20},
            {"name": "Fe-NH4-citrate", "volume_ml_l": 0.5, "stock_g_l": 6.0},
            {"name": "Vitamin B12", "volume_ml_l": 1.0, "stock_g_l": 0.02},
        ],
    },
    "1732": {
        "name": "Z Medium for Cyanobacteria",
        "complex_medium": 0,
        "nitrogen_free": False,
        "components": [
            {"name": "NaNO3", "g_l": 0.480},
            {"name": "Ca(NO3)2 x 4H2O", "g_l": 0.059},
            {"name": "K2HPO4", "g_l": 0.031},
            {"name": "MgSO4 x 7H2O", "g_l": 0.025},
            {"name": "Na2CO3", "g_l": 0.021},
            # Fe-EDTA complex: 135 mg and 186 mg made up to 500 ml, 10 ml/l.
            {"name": "FeCl3 x 6H2O", "volume_ml_l": 10.0, "stock_g_l": 0.135 / 0.5},
            {"name": "NaEDTA", "volume_ml_l": 10.0, "stock_g_l": 0.186 / 0.5},
            # Micronutrient solution (after H. Gaffron): mg per 100 ml, at
            # 0.08 ml/l.
            *[
                {"name": name, "volume_ml_l": 0.08, "stock_g_l": mg_per_100ml / 100.0}
                for name, mg_per_100ml in {
                    "H3BO3": 310.0,
                    "MnSO4 x H2O": 223.0,
                    "Na2WO4 x 2H2O": 3.3,
                    "(NH4)6Mo7O24 x 4H2O": 8.8,
                    "KBr": 11.9,
                    "KJ": 8.3,
                    "ZnSO4 x 7H2O": 28.7,
                    "Cd(NO3)2 x 4H2O": 15.4,
                    "Co(NO3)2 x 6H2O": 14.6,
                    "CuSO4 x 5H2O": 12.5,
                    "NiSO4(NH4)2SO4 x 6H2O": 19.8,
                    "Cr(NO3)3 x 7H2O": 3.7,
                    "VOSO4 x 2H2O": 2.0,
                    "Al2(SO4)3K2SO4 x 24H2O": 47.4,
                }.items()
            ],
        ],
    },
}

#: Read by hand and found complex, so not transcribed. Kept here so the
#: exclusion has a reason and is not mistaken for an oversight.
EXCLUDED_BY_HAND = {
    "1693": "Cyanobacteria Medium ES: contains 30 ml/l soil extract (complex)",
}


def composition(medium_id: str) -> list[dict]:
    """Flattened composition in g/l, in the shape MediaDive returns."""
    medium = MANUAL_MEDIA[medium_id]
    rows = []
    for component in medium["components"]:
        if "g_l" in component:
            g_l = component["g_l"]
        else:
            g_l = component["volume_ml_l"] * component["stock_g_l"] / 1000.0
        rows.append(
            {
                "medium_id": medium_id,
                "name": component["name"],
                "g_l": g_l,
                "mmol_l": None,
                "optional": 0,
                "source": SOURCE,
                "source_url": PDF_URL.format(id=medium_id),
            }
        )
    return rows


def all_compositions() -> list[dict]:
    return [row for medium_id in MANUAL_MEDIA for row in composition(medium_id)]


def media_table() -> list[dict]:
    return [
        {
            "id": medium_id,
            "name": medium["name"],
            "complex_medium": medium["complex_medium"],
            "source": SOURCE,
            "link": PDF_URL.format(id=medium_id),
        }
        for medium_id, medium in MANUAL_MEDIA.items()
    ]
