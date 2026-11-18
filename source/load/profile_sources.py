from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta

import numpy as np
import pandas as pd

from source.config.utilities import province_to_region, resolve_input_path
from source.data_structures import RunContext
from source.load.contracts import (
    LoadProviderRequest,
    LoadProviderResult,
    validate_profile_table,
)

__all__ = [
    "build_arera_profiles",
    "build_custom_profiles",
    "build_measured_profiles",
]


STANDARD_PROFILE_IDS = {"arera", "real profile", "emulated profile", None}
ARERA_REQUIRED_COLUMNS = {
    "Mese",
    "Regione",
    "Classe potenza",
    "Working day",
    "Ora",
    "Prelievo medio Orario Regionale (kWh)",
}
DAY_TYPE_COLUMNS = {"Working_day", "Saturday", "Sunday"}


def build_arera_profiles(
    request: LoadProviderRequest,
    *,
    python_rng: object = None,
    numpy_rng: object = None,
    emulated_profiles: pd.DataFrame | None = None,
    random_variations: Mapping[str, np.ndarray] | None = None,
) -> LoadProviderResult:
    """Build assigned ARERA profile types."""
    del python_rng, numpy_rng, emulated_profiles
    profile_types = _assigned_profile_types(request, "arera")
    arera_profiles = _load_arera_profiles(
        request.run_context,
        request.settings,
        {"arera"},
    )
    if arera_profiles is None:
        raise ValueError("ARERA profiles are required by configured profiles")
    _require_columns(arera_profiles, ARERA_REQUIRED_COLUMNS, "ARERA profiles")
    arera_profiles = arera_profiles.copy()
    arera_profiles.loc[:, "Hour"] = pd.to_datetime(
        arera_profiles["Ora"],
        format="%H",
    ).dt.time
    arera_profiles.loc[:, "Working day"] = arera_profiles[
        "Working day"
    ].map(
        {
            "Giorno feriale": "Working_day",
            "Sabato": "Saturday",
            "Domenica": "Sunday",
        }
    )
    calendar = _calendar_frame(request.calendar)
    municipalities = request.config_results.data_structures["municipalities"]
    region = province_to_region(
        request.settings["provincia_it"],
        municipalities,
    )
    cache: dict[object, pd.Series] = {}
    profiles: list[pd.Series] = []
    for profile_type_id, profile_type in profile_types:
        power_range = profile_type["power_range"]
        if power_range not in cache:
            cache[power_range] = _normalize_arera_profile(
                calendar,
                profile_type_id,
                profile_type,
                region=region,
                delta_t=str(request.settings["delta_t"]),
                arera_profiles=arera_profiles,
            )
        profile = cache[power_range].rename(profile_type_id)
        profiles.append(
            _apply_precomputed_variation(
                profile,
                profile_type_id,
                random_variations,
            )
        )
    return _provider_result(request, profiles, "arera")


def build_measured_profiles(
    request: LoadProviderRequest,
    *,
    python_rng: object = None,
    numpy_rng: object = None,
    emulated_profiles: pd.DataFrame | None = None,
    random_variations: Mapping[str, np.ndarray] | None = None,
) -> LoadProviderResult:
    """Build assigned timestamp-indexed measured profile types."""
    del python_rng, numpy_rng, emulated_profiles, random_variations
    profile_types = _assigned_profile_types(request, "real profile")
    measured = _load_real_profiles(
        request.run_context,
        request.settings,
        {"real profile"},
    )
    if measured is None:
        raise ValueError("Real profiles are required for 'real profile'")
    calendar_index = pd.DatetimeIndex(
        pd.to_datetime(request.calendar["datetime"], errors="raise"),
        name="datetime",
    )
    profiles = [
        _normalize_indexed_profile(
            measured,
            profile_type_id,
            calendar_index,
            source_name="Real",
        )
        for profile_type_id, _ in profile_types
    ]
    return _provider_result(request, profiles, "real profile")


def build_custom_profiles(
    request: LoadProviderRequest,
    *,
    python_rng: object = None,
    numpy_rng: object = None,
    emulated_profiles: pd.DataFrame | None = None,
    random_variations: Mapping[str, np.ndarray] | None = None,
) -> LoadProviderResult:
    """Build assigned profile types from a named custom workbook sheet."""
    del python_rng, numpy_rng, emulated_profiles
    profile_types = _assigned_profile_types(request)
    source_ids = {
        profile_type["load_profile_id"]
        for _, profile_type in profile_types
    }
    custom_profiles, weekly_factors, yearly_factor = _load_custom_profiles(
        request.run_context,
        request.settings,
        source_ids,
    )
    if (
        custom_profiles is None
        or weekly_factors is None
        or yearly_factor is None
    ):
        raise ValueError("Custom load profiles are required")
    _validate_custom_inputs(
        source_ids,
        custom_profiles,
        weekly_factors,
        yearly_factor,
    )
    calendar = _calendar_frame(request.calendar)
    cache: dict[str, pd.Series] = {}
    profiles: list[pd.Series] = []
    for profile_type_id, profile_type in profile_types:
        source_id = profile_type["load_profile_id"]
        if not isinstance(source_id, str):
            raise ValueError(
                f"Consuming profile type {profile_type_id!r} has no load profile"
            )
        if source_id not in cache:
            cache[source_id] = _normalize_custom_profile(
                calendar,
                profile_type_id,
                source_id,
                custom_profiles=custom_profiles,
                weekly_factors=weekly_factors,
                yearly_factor=yearly_factor,
            )
        profile = cache[source_id].rename(profile_type_id)
        profiles.append(
            _apply_precomputed_variation(
                profile,
                profile_type_id,
                random_variations,
            )
        )
    table = _profile_table(request, profiles)
    return LoadProviderResult(
        profiles=table,
        provenance={
            profile_type_id: str(profile_type["load_profile_id"])
            for profile_type_id, profile_type in profile_types
        },
    )


def _assigned_profile_types(
    request: LoadProviderRequest,
    expected_source_id: str | None = None,
) -> list[tuple[str, Mapping[str, object]]]:
    if request.config_results.normalized is None:
        raise ValueError("Normalized configuration is required")
    user_types = request.config_results.normalized.registries.user_types
    assigned: list[tuple[str, Mapping[str, object]]] = []
    for profile_type_id in request.profile_type_ids:
        if profile_type_id not in user_types:
            raise ValueError(f"Unknown profile type: {profile_type_id!r}")
        profile_type = user_types[profile_type_id]
        source_id = profile_type["load_profile_id"]
        if expected_source_id is not None and source_id != expected_source_id:
            raise ValueError(
                f"Profile type {profile_type_id!r} is not assigned to "
                f"{expected_source_id!r}"
            )
        assigned.append((profile_type_id, profile_type))
    return assigned


def _apply_precomputed_variation(
    profile: pd.Series,
    profile_type_id: str,
    random_variations: Mapping[str, np.ndarray] | None,
) -> pd.Series:
    if random_variations is None or profile_type_id not in random_variations:
        return profile
    return profile * random_variations[profile_type_id]


def _provider_result(
    request: LoadProviderRequest,
    profiles: list[pd.Series],
    provenance: str,
) -> LoadProviderResult:
    table = _profile_table(request, profiles)
    return LoadProviderResult(
        profiles=table,
        provenance={
            profile_type_id: provenance
            for profile_type_id in request.profile_type_ids
        },
    )


def _profile_table(
    request: LoadProviderRequest,
    profiles: list[pd.Series],
) -> pd.DataFrame:
    calendar_index = pd.DatetimeIndex(
        pd.to_datetime(request.calendar["datetime"], errors="raise"),
        name="datetime",
    )
    table = (
        pd.concat(profiles, axis=1)
        if profiles
        else pd.DataFrame(index=calendar_index, columns=pd.Index([], dtype=object))
    )
    return validate_profile_table(
        table,
        request.calendar,
        request.profile_type_ids,
    )


def _require_columns(
    table: pd.DataFrame,
    required_columns: set[str],
    source_name: str,
) -> None:
    missing = sorted(required_columns.difference(table.columns))
    if missing:
        raise ValueError(f"{source_name} are missing required columns: {missing}")


def _validate_custom_inputs(
    source_ids: set[object],
    custom_profiles: Mapping[str, pd.DataFrame],
    weekly_factors: Mapping[str, pd.DataFrame],
    yearly_factor: pd.DataFrame,
) -> None:
    for source_id in source_ids:
        if not isinstance(source_id, str):
            raise ValueError(f"Invalid custom load profile ID: {source_id!r}")
        if source_id not in custom_profiles:
            raise ValueError(
                f"Custom profiles do not contain worksheet {source_id!r}"
            )
        if source_id not in weekly_factors:
            raise ValueError(
                f"Custom weekly factors do not contain worksheet {source_id!r}"
            )
        daily = custom_profiles[source_id]
        if len(daily) != 96:
            raise ValueError(
                f"Custom profile {source_id!r} must contain 96 quarter-hour rows"
            )
        _require_columns(
            daily,
            DAY_TYPE_COLUMNS,
            f"Custom profile {source_id!r}",
        )
        _require_columns(
            weekly_factors[source_id],
            DAY_TYPE_COLUMNS,
            f"Custom weekly factors {source_id!r}",
        )
    _require_columns(
        yearly_factor,
        {"yearly_correction"},
        "Custom yearly factors",
    )


def _load_arera_profiles(
    run_context: RunContext,
    settings: Mapping[str, object],
    profile_ids: set[object],
) -> pd.DataFrame | None:
    if "arera" not in profile_ids:
        return None
    path = resolve_input_path(
        run_context.input_root,
        settings["filename_user_load_arera"],
    )
    if path.suffix.lower() in {".xls", ".xlsx", ".xlsm"}:
        return pd.read_excel(path, sheet_name="arera_profiles")
    return pd.read_csv(path)


def _load_real_profiles(
    run_context: RunContext,
    settings: Mapping[str, object],
    profile_ids: set[object],
) -> pd.DataFrame | None:
    if "real profile" not in profile_ids:
        return None
    configured_path = settings.get("filename_load")
    if configured_path is None:
        raise ValueError("filename_load is required for real load profiles")
    profiles = pd.read_csv(
        resolve_input_path(run_context.input_root, configured_path),
        index_col="datetime",
        float_precision="round_trip",
    )
    profiles.index = pd.to_datetime(profiles.index, errors="raise")
    profiles.index.name = "datetime"
    return profiles


def _load_custom_profiles(
    run_context: RunContext,
    settings: Mapping[str, object],
    profile_ids: set[object],
) -> tuple[
    dict[str, pd.DataFrame] | None,
    dict[str, pd.DataFrame] | None,
    pd.DataFrame | None,
]:
    custom_ids = sorted(
        profile_id
        for profile_id in profile_ids.difference(STANDARD_PROFILE_IDS)
        if isinstance(profile_id, str)
    )
    if not custom_ids:
        return None, None, None
    workbook_path = resolve_input_path(
        run_context.input_root,
        settings["filename_carico_input"],
    )
    custom_profiles = {
        profile_id: pd.read_excel(
            workbook_path,
            sheet_name=profile_id,
            usecols="A:N",
            index_col=0,
        )
        for profile_id in custom_ids
    }
    weekly_factors = {
        profile_id: pd.read_excel(
            workbook_path,
            sheet_name=profile_id,
            usecols="P:S",
            index_col=0,
        )
        for profile_id in custom_ids
    }
    yearly_factor = pd.read_excel(
        workbook_path,
        sheet_name="Yearly_Variation",
        index_col=0,
    )
    return custom_profiles, weekly_factors, yearly_factor


def upsample_arera_dataframe_to_15min(load_user: pd.DataFrame) -> pd.DataFrame:
    profile = load_user.copy()
    profile.loc[:, "Hour"] = pd.to_datetime(
        profile["Hour"],
        format="%H:%M:%S",
    )
    pivot = pd.pivot_table(
        profile,
        values="Prelievo medio Orario Regionale (kWh)",
        index="Hour",
        columns="Working day",
    )
    final_hour = pd.DataFrame(
        pivot.iloc[-1:].to_numpy(),
        index=pivot.index[-1:] + timedelta(hours=1),
        columns=pivot.columns,
    )
    pivot = pd.concat((pivot, final_hour), axis=0)
    result = (
        pivot.resample("15min", offset="1h", closed="left")
        .mean()
        .ffill()
        .div(4)
        .iloc[:-1]
        .reset_index()
    )
    result["Hour"] = result.pop("Hour").dt.time
    return result


def _calendar_frame(calendar_df: pd.DataFrame) -> pd.DataFrame:
    calendar = calendar_df.copy()
    calendar.loc[:, "datetime"] = pd.to_datetime(
        calendar["datetime"],
        errors="raise",
    )
    index = pd.DatetimeIndex(calendar["datetime"], name="datetime")
    if index.has_duplicates:
        raise ValueError("Load calendar contains duplicate timestamps")
    if not index.is_monotonic_increasing:
        raise ValueError("Load calendar timestamps must be monotonic increasing")
    calendar.loc[:, "hour"] = index.time
    calendar.loc[:, "week"] = index.isocalendar().week.to_numpy()
    calendar.loc[:, "month"] = index.month
    calendar.loc[:, "year"] = index.year
    return calendar


def _normalize_indexed_profile(
    profiles: pd.DataFrame,
    profile_type_id: str,
    calendar_index: pd.DatetimeIndex,
    *,
    source_name: str,
) -> pd.Series:
    if profile_type_id not in profiles.columns:
        raise ValueError(
            f"{source_name} profiles do not contain {profile_type_id!r}"
        )
    profile = profiles[profile_type_id].copy()
    profile.index = pd.DatetimeIndex(
        pd.to_datetime(profile.index, errors="raise"),
        name="datetime",
    )
    if profile.index.has_duplicates:
        raise ValueError(
            f"{source_name} profile {profile_type_id!r} contains duplicate "
            "timestamps"
        )
    if not profile.index.is_monotonic_increasing:
        profile = profile.sort_index()
    missing = calendar_index.difference(profile.index)
    extra = profile.index.difference(calendar_index)
    if len(missing) or len(extra):
        raise ValueError(
            f"{source_name} profile {profile_type_id!r} does not match the "
            f"simulation calendar: {len(missing)} missing and {len(extra)} "
            "extra timestamps"
        )
    return pd.Series(
        profile.reindex(calendar_index).to_numpy(dtype=float),
        index=calendar_index,
        name=profile_type_id,
        dtype=float,
    )


def _normalize_arera_profile(
    calendar: pd.DataFrame,
    profile_type_id: str,
    profile_type: Mapping[str, object],
    *,
    region: str,
    delta_t: str,
    arera_profiles: pd.DataFrame,
) -> pd.Series:
    monthly_profiles = []
    for month in range(1, 13):
        monthly = arera_profiles[
            (arera_profiles["Regione"] == region)
            & (
                arera_profiles["Classe potenza"]
                == profile_type["power_range"]
            )
            & (arera_profiles["Mese"] == month)
        ].copy()
        if delta_t == "15Min":
            monthly = upsample_arera_dataframe_to_15min(monthly)
        monthly.loc[:, "month"] = month
        monthly_profiles.append(monthly)
    lookup = pd.concat(monthly_profiles, ignore_index=True)
    lookup = (
        lookup.set_index(["Hour", "month"])
        .stack()
        .rename("load_active")
        .rename_axis(["hour", "month", "day_flag"])
        .reset_index()
    )
    merged = calendar.merge(
        lookup,
        on=["hour", "month", "day_flag"],
        how="left",
        validate="many_to_one",
    )
    return pd.Series(
        merged["load_active"].to_numpy(dtype=float),
        index=pd.DatetimeIndex(calendar["datetime"], name="datetime"),
        name=profile_type_id,
        dtype=float,
    )


def _normalize_custom_profile(
    calendar: pd.DataFrame,
    profile_type_id: str,
    load_profile_id: str,
    *,
    custom_profiles: Mapping[str, pd.DataFrame],
    weekly_factors: Mapping[str, pd.DataFrame],
    yearly_factor: pd.DataFrame,
) -> pd.Series:
    daily = custom_profiles[load_profile_id].copy()
    daily.loc[:, "Hour"] = pd.date_range(
        "00:00",
        "23:45",
        freq="15min",
    ).time
    daily = (
        daily.set_index("Hour")
        .stack()
        .rename("load_active")
        .rename_axis(["hour", "day_flag"])
        .reset_index()
    )
    weekly = (
        weekly_factors[load_profile_id]
        .stack()
        .rename("weekly_correction")
        .rename_axis(["week", "day_flag"])
        .reset_index()
    )
    yearly = yearly_factor[["yearly_correction"]].reset_index()
    merged = (
        calendar.merge(
            daily,
            on=["hour", "day_flag"],
            how="left",
            validate="many_to_one",
        )
        .merge(
            weekly,
            on=["week", "day_flag"],
            how="left",
            validate="many_to_one",
        )
        .merge(yearly, on="year", how="left", validate="many_to_one")
    )
    values = (
        merged["load_active"]
        * merged["weekly_correction"]
        * merged["yearly_correction"]
    )
    return pd.Series(
        values.to_numpy(dtype=float),
        index=pd.DatetimeIndex(calendar["datetime"], name="datetime"),
        name=profile_type_id,
        dtype=float,
    )

