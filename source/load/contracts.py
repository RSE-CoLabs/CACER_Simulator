from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, TypeAlias

import numpy as np
import pandas as pd

from source.data_structures import ConfigResults, RunContext


ProfileTable: TypeAlias = pd.DataFrame


@dataclass(frozen=True, slots=True)
class LoadProviderRequest:
    run_context: RunContext
    config_results: ConfigResults
    calendar: pd.DataFrame
    profile_type_ids: tuple[str, ...]
    settings: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class LoadProviderResult:
    profiles: ProfileTable
    baseline_profiles: ProfileTable | None = None
    schedules: Mapping[str, Any] = field(default_factory=dict)
    provenance: Mapping[str, str] = field(default_factory=dict)


def validate_profile_table(
    profiles: ProfileTable,
    calendar: pd.DataFrame | pd.DatetimeIndex,
    expected_profile_type_ids: Sequence[object] | None = None,
) -> ProfileTable:
    """Validate and copy a canonical, calendar-indexed load profile table."""
    if not isinstance(profiles, pd.DataFrame):
        raise TypeError("Load profiles must be a pandas DataFrame")
    if isinstance(calendar, pd.DatetimeIndex):
        calendar_index = calendar.rename("datetime")
    else:
        if "datetime" not in calendar:
            raise ValueError("Load calendar requires a datetime column")
        calendar_index = pd.DatetimeIndex(
            pd.to_datetime(calendar["datetime"], errors="raise"),
            name="datetime",
        )
    if not isinstance(profiles.index, pd.DatetimeIndex):
        raise TypeError("Load profiles must use a DatetimeIndex")
    if profiles.index.has_duplicates:
        raise ValueError("Load profile timestamps contain duplicate timestamps")
    if not profiles.index.is_monotonic_increasing:
        raise ValueError(
            "Load profile timestamps must be monotonic increasing"
        )
    if not profiles.index.equals(calendar_index):
        raise ValueError("Load profiles do not match the simulation calendar")
    if profiles.columns.has_duplicates:
        raise ValueError("Load profile columns must be unique")
    if expected_profile_type_ids is not None and profiles.columns.tolist() != list(
        expected_profile_type_ids
    ):
        raise ValueError(
            "Load profile columns do not match consuming profile types"
        )
    non_numeric = [
        column
        for column in profiles.columns
        if not pd.api.types.is_numeric_dtype(profiles[column])
    ]
    if non_numeric:
        raise TypeError(f"Load profile columns must be numeric: {non_numeric}")
    values = profiles.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Load profiles contain NaN or infinite values")
    if (values < 0).any():
        raise ValueError("Load profiles contain negative values")
    return profiles.copy()
