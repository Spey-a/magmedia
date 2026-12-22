"""Guards for rule 7: an extraction that finds nothing must say so loudly.

A column that comes out empty because a field name was guessed wrong is
indistinguishable, downstream, from a column that is empty because the source
genuinely holds nothing. These checks force the difference to be stated.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence

import pandas as pd

log = logging.getLogger(__name__)


class EmptyExtraction(AssertionError):
    """An extraction produced nothing where something was expected."""


def _has_value(value: object) -> bool:
    """An empty list counts as no value, the way a NaN does."""
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) > 0
    if hasattr(value, "__len__") and not isinstance(value, str):
        return len(value) > 0  # numpy arrays, as parquet hands lists back
    return bool(pd.notna(value))


def _filled(series: pd.Series) -> int:
    return 0 if series.empty else int(series.map(_has_value).sum())


def assert_extracted(
    frame: pd.DataFrame,
    columns: Sequence[str],
    *,
    context: str,
    allowed_empty: Mapping[str, str] | None = None,
) -> dict[str, int]:
    """Assert that every column in *columns* has at least one value.

    *allowed_empty* maps a column name to the written reason why zero is a
    valid answer for it; such a column is logged and allowed through. Anything
    else that comes out empty raises, because a wrong field name and absent
    data look the same from here.
    """
    allowed_empty = dict(allowed_empty or {})
    counts: dict[str, int] = {}
    empty: list[str] = []

    for column in columns:
        if column not in frame.columns:
            raise EmptyExtraction(f"{context}: column {column!r} is missing entirely")
        counts[column] = _filled(frame[column])
        if counts[column] == 0:
            if column in allowed_empty:
                log.info("%s: %s is empty, allowed: %s", context, column, allowed_empty[column])
            else:
                empty.append(column)

    if empty:
        raise EmptyExtraction(
            f"{context}: extracted nothing for {', '.join(sorted(empty))} "
            f"out of {len(frame):,} rows. Either the source field name is wrong, "
            "or record why zero is valid via allowed_empty."
        )
    return counts


def assert_non_empty(frame: pd.DataFrame, *, context: str) -> None:
    """Assert that a table has rows at all."""
    if len(frame) == 0:
        raise EmptyExtraction(f"{context}: no rows at all")
