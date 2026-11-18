from __future__ import annotations

import random
from collections.abc import Sequence
from typing import Any, Mapping

import numpy as np
import pandas as pd

from source.config.utilities import resolve_input_path
from source.data_structures import ConfigResults, RunContext
from source.load.contracts import (
    LoadProviderRequest,
    LoadProviderResult,
    validate_profile_table,
)
from source.load.dsm import DsmInputs, DsmOptions, build_dsm_schedule
from source.load.emulator_v1 import (
    TIMESTEPS_PER_DAY,
    SCHEDULED_APPLIANCES,
    V1EmulatorInputs,
    V1EmulatorOptions,
    V1Schedule,
    build_daily_profiles_from_schedule,
    emulate_load_profiles,
    flatten_daily_profiles,
)

def run_v1_provider(
    request: LoadProviderRequest,
    *,
    dsm_profile_type_ids: Sequence[str],
    rng: random.Random,
) -> LoadProviderResult:
    """Build synthetic profiles for explicitly requested profile-type IDs."""
    run_context = request.run_context
    config_results = request.config_results
    options = request.settings
    if config_results.normalized is None:
        raise ValueError("The load emulator requires normalized configuration")
    calendar = _canonical_calendar(config_results)
    requested_index = pd.DatetimeIndex(
        pd.to_datetime(request.calendar["datetime"], errors="raise"),
        name="datetime",
    )
    canonical_index = pd.DatetimeIndex(
        pd.to_datetime(calendar["datetime"], errors="raise"),
        name="datetime",
    )
    if not requested_index.equals(canonical_index):
        raise ValueError(
            "The v1 provider request does not use the canonical calendar"
        )
    profile_type_ids = list(request.profile_type_ids)
    user_types = config_results.normalized.registries.user_types
    non_emulated_ids = [
        profile_type_id
        for profile_type_id in profile_type_ids
        if profile_type_id not in user_types
        or user_types[profile_type_id]["load_profile_id"] != "emulated profile"
    ]
    if non_emulated_ids:
        raise ValueError(
            "The v1 provider only accepts profile types assigned to "
            f"'emulated profile': {non_emulated_ids}"
        )
    if not profile_type_ids:
        empty = pd.DataFrame(index=pd.to_datetime(calendar["datetime"]))
        empty.index.name = "datetime"
        return LoadProviderResult(
            profiles=validate_profile_table(empty, calendar, ()),
        )
    requested_dsm_ids = tuple(dsm_profile_type_ids)
    unknown_dsm_ids = [
        profile_type_id
        for profile_type_id in requested_dsm_ids
        if profile_type_id not in request.profile_type_ids
    ]
    if unknown_dsm_ids:
        raise ValueError(
            "DSM profile type IDs are absent from the v1 provider request: "
            f"{unknown_dsm_ids}"
        )
    if len(requested_dsm_ids) != len(set(requested_dsm_ids)):
        raise ValueError("DSM profile type IDs must be distinct")

    emulator_inputs = _load_v1_inputs(run_context, config_results)
    emulator_options = _emulator_options(options)
    reuse_start_times = bool(options.get("reuse_start_times", False))
    optimized_dsm = bool(options.get("optimized_dsm", False))
    if reuse_start_times and optimized_dsm:
        raise ValueError(
            "reuse_start_times and optimized_dsm cannot both be enabled"
        )
    configured_schedule = options.get("start_times")
    if (reuse_start_times or optimized_dsm) and configured_schedule is None:
        raise ValueError(
            "start_times is required when a supplied schedule is enabled"
        )
    schedule = (
        configured_schedule
        if isinstance(configured_schedule, V1Schedule)
        else (
            V1Schedule(tuple(configured_schedule))
            if configured_schedule is not None
            else None
        )
    )
    emulation = emulate_load_profiles(
        profile_type_ids,
        calendar,
        emulator_inputs,
        emulator_options,
        schedule=schedule,
        rng=rng,
    )
    schedules: dict[str, Any] = {
        "appliance_start_times": emulation.schedule.uses,
    }
    dsm_profiles: pd.DataFrame | None = None
    if requested_dsm_ids:
        dsm_usage_probabilities = emulator_inputs.dsm_usage_probabilities
        if dsm_usage_probabilities is None:
            raise ValueError(
                "DSM usage probabilities are required when DSM users are enabled"
            )
        dsm_schedule = build_dsm_schedule(
            emulation.schedule,
            requested_dsm_ids,
            calendar,
            DsmInputs(
                appliance_profiles=emulator_inputs.appliance_profiles,
                usage_probabilities=dsm_usage_probabilities,
                number_of_uses_probabilities=(
                    emulator_inputs.number_of_uses_probabilities
                ),
                weekly_usage_probabilities=(
                    emulator_inputs.weekly_usage_probabilities
                ),
            ),
            DsmOptions(
                apply_daily_activation_probability=(
                    emulator_options.apply_daily_activation_probability
                ),
                allow_multiple_daily_uses=(
                    emulator_options.allow_multiple_daily_uses
                ),
            ),
            rng=rng,
        )
        dsm_daily_profiles = build_daily_profiles_from_schedule(
            profile_type_ids,
            dsm_schedule,
            emulator_inputs,
            emulator_options,
            num_days=len(calendar) // TIMESTEPS_PER_DAY,
        )
        dsm_profiles = flatten_daily_profiles(
            dsm_daily_profiles,
            calendar,
        )
        schedules["dsm_appliance_start_times"] = dsm_schedule.uses
    baseline_profiles = validate_profile_table(
        emulation.profiles,
        calendar,
        profile_type_ids,
    )
    if dsm_profiles is not None:
        dsm_profiles = validate_profile_table(
            dsm_profiles,
            calendar,
            profile_type_ids,
        )
    active_profiles = (
        dsm_profiles if dsm_profiles is not None else baseline_profiles
    )
    return LoadProviderResult(
        profiles=active_profiles,
        baseline_profiles=(
            baseline_profiles if dsm_profiles is not None else None
        ),
        schedules=schedules,
        provenance={
            profile_type_id: "emulator_v1"
            for profile_type_id in profile_type_ids
        },
    )


def _canonical_calendar(config_results: ConfigResults) -> pd.DataFrame:
    if config_results.normalized is None:
        raise ValueError("The load pipeline requires normalized configuration")
    calendar = config_results.normalized.calendars.calendar
    if "datetime" not in calendar:
        raise ValueError("The canonical load calendar requires a datetime column")
    index = pd.DatetimeIndex(
        pd.to_datetime(calendar["datetime"], errors="raise"),
        name="datetime",
    )
    if index.has_duplicates:
        raise ValueError("The canonical load calendar contains duplicate timestamps")
    if not index.is_monotonic_increasing:
        raise ValueError(
            "The canonical load calendar must be monotonic increasing"
        )

    simulation = config_results.normalized.domain_objects.simulation
    if pd.Timedelta(simulation.index_frequency) != pd.Timedelta(minutes=15):
        raise ValueError("Load emulator v1 requires a 15-minute calendar")
    expected_end = pd.Timestamp(simulation.start_date) + pd.DateOffset(
        years=simulation.project_lifetime_years
    )
    expected_index = pd.date_range(
        start=pd.Timestamp(simulation.start_date),
        end=expected_end,
        freq=simulation.index_frequency,
        inclusive="left",
        name="datetime",
    )
    if not index.equals(expected_index):
        raise ValueError(
            "The canonical load calendar does not span the configured "
            "simulation period at 15-minute resolution"
        )
    return calendar


def _load_v1_inputs(
    run_context: RunContext,
    config_results: ConfigResults,
) -> V1EmulatorInputs:
    settings = config_results.configuration
    try:
        configured_timestep = pd.Timedelta(settings["delta_t"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "Load emulator v1 requires delta_t to be configured as 15 minutes"
        ) from error
    if configured_timestep != pd.Timedelta(minutes=15):
        raise ValueError(
            "Load emulator v1 supports only delta_t == 15 minutes"
        )
    appliance_path = resolve_input_path(
        run_context.input_root,
        settings["filename_appliances_load"],
    )
    probability_path = resolve_input_path(
        run_context.input_root,
        settings["filename_usage_probability"],
    )
    appliance_profiles = pd.read_excel(
        appliance_path,
        header=0,
        index_col=0,
        sheet_name="load_profile",
    )
    required_probability_sheets = (
        "daily_usage_probability",
        "daily_usage_probability_DSM",
        "num_of_uses",
        "week_usage_probability",
    )
    probabilities = pd.read_excel(
        probability_path,
        header=0,
        index_col=0,
        sheet_name=list(required_probability_sheets),
    )

    required_appliances = set(SCHEDULED_APPLIANCES)
    tables_with_appliances = {
        "load_profile": appliance_profiles,
        "daily_usage_probability": probabilities[
            "daily_usage_probability"
        ],
        "daily_usage_probability_DSM": probabilities[
            "daily_usage_probability_DSM"
        ],
        "num_of_uses": probabilities["num_of_uses"],
    }
    for table_name, table in tables_with_appliances.items():
        missing = sorted(required_appliances.difference(table.columns))
        if missing:
            raise ValueError(
                f"V1 workbook table {table_name!r} is missing appliance "
                f"columns: {missing}"
            )
    for table_name in (
        "load_profile",
        "daily_usage_probability",
        "daily_usage_probability_DSM",
    ):
        if len(tables_with_appliances[table_name]) != TIMESTEPS_PER_DAY:
            raise ValueError(
                f"V1 workbook table {table_name!r} must contain exactly "
                f"{TIMESTEPS_PER_DAY} rows"
            )
    number_of_uses = probabilities["num_of_uses"]
    if number_of_uses.empty:
        raise ValueError(
            "V1 workbook table 'num_of_uses' must support at least one use"
        )
    supported_counts = list(range(1, len(number_of_uses) + 1))
    if list(number_of_uses.index) != supported_counts:
        raise ValueError(
            "V1 workbook table 'num_of_uses' must use consecutive one-based "
            f"counts: {supported_counts}"
        )
    weekly = probabilities["week_usage_probability"]
    required_day_types = {"Working_day", "Saturday", "Sunday"}
    missing_day_types = sorted(required_day_types.difference(weekly.columns))
    if "washing_machines" not in weekly.index or missing_day_types:
        raise ValueError(
            "V1 workbook table 'week_usage_probability' must contain the "
            "'washing_machines' row and Working_day, Saturday, Sunday columns"
        )
    validated_tables: dict[str, pd.DataFrame] = {}
    for table_name, table in {
        **tables_with_appliances,
        "week_usage_probability": weekly,
    }.items():
        numeric = table.apply(pd.to_numeric, errors="coerce")
        if numeric.isna().any().any() or not np.isfinite(
            numeric.to_numpy(dtype=float)
        ).all():
            raise ValueError(
                f"V1 workbook table {table_name!r} must contain only finite "
                "numeric values"
            )
        validated_tables[table_name] = numeric

    return V1EmulatorInputs(
        appliance_profiles=validated_tables["load_profile"],
        daily_usage_probabilities=validated_tables[
            "daily_usage_probability"
        ],
        number_of_uses_probabilities=validated_tables["num_of_uses"],
        weekly_usage_probabilities=validated_tables[
            "week_usage_probability"
        ],
        dsm_usage_probabilities=validated_tables[
            "daily_usage_probability_DSM"
        ],
    )


def _emulator_options(options: Mapping[str, Any]) -> V1EmulatorOptions:
    """Map explicit legacy flags while defaulting to corrected semantics."""
    if "apply_daily_activation_probability" in options:
        apply_daily_activation_probability = bool(
            options["apply_daily_activation_probability"]
        )
    elif "daily_activation" in options:
        apply_daily_activation_probability = not bool(
            options["daily_activation"]
        )
    else:
        apply_daily_activation_probability = True

    if "allow_multiple_daily_uses" in options:
        allow_multiple_daily_uses = bool(
            options["allow_multiple_daily_uses"]
        )
    else:
        allow_multiple_daily_uses = bool(
            options.get("multiple_daily_uses", True)
        )

    return V1EmulatorOptions(
        all_appliances=bool(options.get("all_appliances", True)),
        apply_daily_activation_probability=(
            apply_daily_activation_probability
        ),
        allow_multiple_daily_uses=allow_multiple_daily_uses,
    )
