"""Shared boundary contracts for energy-domain tabular data."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True, slots=True)
class ProfileContract:
    """Describe the common shape and value rules for an energy profile."""

    name: str
    required_columns: tuple[str, ...] = ()
    non_negative: bool = False
    allow_nan: bool = False

    def normalize(
        self,
        frame: pd.DataFrame,
        *,
        expected_index: pd.DatetimeIndex | None = None,
    ) -> pd.DataFrame:
        if not isinstance(frame, pd.DataFrame):
            raise TypeError(f"{self.name} must be a pandas DataFrame")
        result = frame.copy()
        if "datetime" in result.columns:
            result = result.set_index("datetime")
        try:
            result.index = pd.DatetimeIndex(pd.to_datetime(result.index))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{self.name} must have a datetime index") from exc
        result.index.name = "datetime"
        if not result.index.is_unique:
            raise ValueError(f"{self.name} index must be unique")
        if not result.index.is_monotonic_increasing:
            raise ValueError(f"{self.name} index must be sorted")
        missing = [
            column
            for column in self.required_columns
            if column not in result.columns
        ]
        if missing:
            raise ValueError(
                f"{self.name} is missing required columns: {missing}"
            )
        for column in result.columns:
            if not pd.api.types.is_numeric_dtype(result[column]):
                raise TypeError(
                    f"{self.name} column {column!r} must contain numeric values"
                )
        if result.shape[1]:
            values = result.to_numpy(dtype=float)
            if np.isinf(values).any() or (
                not self.allow_nan and np.isnan(values).any()
            ):
                raise ValueError(f"{self.name} cannot contain NaN or infinite values")
        if self.non_negative and (result < 0).any().any():
            raise ValueError(f"{self.name} cannot contain negative values")
        if expected_index is not None and not result.index.equals(expected_index):
            raise ValueError(f"{self.name} index must match the simulation calendar")
        return result


def validate_required_mapping_fields(
    values: dict[str, object] | object,
    required: Iterable[str],
    *,
    name: str,
) -> None:
    """Validate required keys at a mapping boundary with one clear error."""
    if not hasattr(values, "keys"):
        raise TypeError(f"{name} must be a mapping")
    missing = [key for key in required if key not in values.keys()]
    if missing:
        raise ValueError(f"{name} is missing required fields: {missing}")
