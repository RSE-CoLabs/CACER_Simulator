from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import replace
import random

import numpy as np
import pandas as pd

from source.load.contracts import (
    LoadProviderRequest,
    LoadProviderResult,
    validate_profile_table,
)
from source.load.profile_sources import (
    build_arera_profiles,
    build_custom_profiles,
    build_measured_profiles,
)
from source.load import v1_provider

__all__ = [
    "PROFILE_PROVIDERS",
    "assemble_provider_results",
    "build_emulator_v1_profiles",
    "build_generated_profiles",
    "group_consuming_profile_types_by_source",
    "select_profile_provider",
]


ProfileProvider = Callable[..., LoadProviderResult]


def build_emulator_v1_profiles(
    request: LoadProviderRequest,
    *,
    python_rng: random.Random,
    numpy_rng: object = None,
    random_variations: object = None,
) -> LoadProviderResult:
    """Adapt the synthetic v1 provider to the generated-source interface."""
    del numpy_rng, random_variations
    if not isinstance(python_rng, random.Random):
        raise TypeError("python_rng must be an instance of random.Random")
    return v1_provider.run_v1_provider(
        request,
        dsm_profile_type_ids=_dsm_profile_type_ids(request),
        rng=python_rng,
    )


PROFILE_PROVIDERS: Mapping[str, ProfileProvider] = {
    "arera": build_arera_profiles,
    "real profile": build_measured_profiles,
    "emulated profile": build_emulator_v1_profiles,
}


def select_profile_provider(source_id: object) -> ProfileProvider:
    """Select a profile provider without performing I/O or calculations."""
    if source_id in PROFILE_PROVIDERS:
        return PROFILE_PROVIDERS[str(source_id)]
    if isinstance(source_id, str):
        return build_custom_profiles
    raise ValueError(f"Unsupported load profile source: {source_id!r}")


def _dsm_profile_type_ids(
    request: LoadProviderRequest,
) -> tuple[str, ...]:
    """Resolve DSM-enabled IDs before entering the synthetic provider."""
    if request.config_results.normalized is None:
        raise ValueError("Normalized configuration is required")
    requested_ids = set(request.profile_type_ids)
    resolved: list[str] = []
    for participant in (
        request.config_results.normalized.registries.users.values()
    ):
        profile_type_id = participant["user_type"]
        if (
            profile_type_id in requested_ids
            and participant["load_profile_id"] == "emulated profile"
            and participant["type"] != "producer"
            and bool(participant["flag_DSM"])
            and profile_type_id not in resolved
        ):
            resolved.append(profile_type_id)
    return tuple(resolved)


def build_generated_profiles(
    request: LoadProviderRequest,
    *,
    python_rng: random.Random,
    numpy_rng: np.random.RandomState | np.random.Generator | None,
) -> LoadProviderResult:
    """Coordinate all configured per-profile source providers."""
    groups = group_consuming_profile_types_by_source(request)
    variations = _random_variations(request, numpy_rng=numpy_rng)
    results: list[LoadProviderResult] = []
    for source_id, profile_type_ids in groups:
        provider = select_profile_provider(source_id)
        provider_request = replace(
            request,
            profile_type_ids=profile_type_ids,
        )
        results.append(
            provider(
                provider_request,
                python_rng=python_rng,
                numpy_rng=numpy_rng,
                random_variations=variations,
            )
        )
    return assemble_provider_results(
        results,
        calendar=request.calendar,
        expected_profile_type_ids=request.profile_type_ids,
    )


def group_consuming_profile_types_by_source(
    request: LoadProviderRequest,
) -> tuple[tuple[object, tuple[str, ...]], ...]:
    """Group requested profile types by source in first-seen order."""
    if request.config_results.normalized is None:
        raise ValueError("Normalized configuration is required")
    user_types = request.config_results.normalized.registries.user_types
    grouped_ids: OrderedDict[object, list[str]] = OrderedDict()
    for profile_type_id in request.profile_type_ids:
        if profile_type_id not in user_types:
            raise ValueError(f"Unknown profile type: {profile_type_id!r}")
        source_id = user_types[profile_type_id]["load_profile_id"]
        group_key = (
            source_id
            if source_id in PROFILE_PROVIDERS
            else "__custom__"
            if isinstance(source_id, str)
            else source_id
        )
        grouped_ids.setdefault(group_key, []).append(profile_type_id)
    return tuple(
        (source_id, tuple(profile_type_ids))
        for source_id, profile_type_ids in grouped_ids.items()
    )


def assemble_provider_results(
    results: list[LoadProviderResult],
    *,
    calendar: pd.DataFrame,
    expected_profile_type_ids: tuple[str, ...],
) -> LoadProviderResult:
    """Assemble active and optional baseline provider outputs once each."""
    columns = [
        column
        for result in results
        for column in result.profiles.columns
    ]
    duplicate_columns = sorted(
        {
            str(column)
            for column in columns
            if columns.count(column) > 1
        }
    )
    if duplicate_columns:
        raise ValueError(
            f"Profile providers returned duplicate columns: {duplicate_columns}"
        )

    active = _assemble_tables(
        [result.profiles for result in results],
        calendar=calendar,
        expected_profile_type_ids=expected_profile_type_ids,
    )
    has_baseline = any(
        result.baseline_profiles is not None for result in results
    )
    baseline = (
        _assemble_tables(
            [
                result.baseline_profiles
                if result.baseline_profiles is not None
                else result.profiles
                for result in results
            ],
            calendar=calendar,
            expected_profile_type_ids=expected_profile_type_ids,
        )
        if has_baseline
        else None
    )

    provenance: dict[str, str] = {}
    schedules: dict[str, object] = {}
    for result in results:
        for profile_type_id in result.profiles.columns:
            if profile_type_id not in result.provenance:
                raise ValueError(
                    "Profile provider omitted provenance for "
                    f"{profile_type_id!r}"
                )
            provenance[str(profile_type_id)] = result.provenance[
                profile_type_id
            ]
        duplicate_schedule_keys = schedules.keys() & result.schedules.keys()
        if duplicate_schedule_keys:
            raise ValueError(
                "Profile providers returned duplicate schedule keys: "
                f"{sorted(duplicate_schedule_keys)}"
            )
        schedules.update(result.schedules)
    return LoadProviderResult(
        profiles=active,
        baseline_profiles=baseline,
        schedules=schedules,
        provenance=provenance,
    )


def _assemble_tables(
    tables: list[pd.DataFrame],
    *,
    calendar: pd.DataFrame,
    expected_profile_type_ids: tuple[str, ...],
) -> pd.DataFrame:
    calendar_index = pd.DatetimeIndex(
        pd.to_datetime(calendar["datetime"], errors="raise"),
        name="datetime",
    )
    combined = (
        pd.concat(tables, axis=1)
        if tables
        else pd.DataFrame(index=calendar_index, columns=pd.Index([], dtype=object))
    )
    combined = combined.reindex(columns=list(expected_profile_type_ids))
    return validate_profile_table(
        combined,
        calendar,
        expected_profile_type_ids,
    )


def _random_variations(
    request: LoadProviderRequest,
    *,
    numpy_rng: np.random.RandomState | np.random.Generator | None,
) -> dict[str, np.ndarray]:
    if request.config_results.normalized is None:
        raise ValueError("Normalized configuration is required")
    rand_factor = float(request.settings["rand_factor"])
    if not rand_factor:
        return {}
    random_source = numpy_rng if numpy_rng is not None else np.random
    user_types = request.config_results.normalized.registries.user_types
    variations: dict[str, np.ndarray] = {}
    for profile_type_id in request.profile_type_ids:
        source_id = user_types[profile_type_id]["load_profile_id"]
        if source_id in {"real profile", "emulated profile"}:
            continue
        variation = rand_factor / 100 * (
            random_source.uniform(0, 1, len(request.calendar)) * 2 - 1
        )
        variations[profile_type_id] = 1 + variation
    return variations
