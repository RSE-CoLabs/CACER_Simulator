from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pandas as pd

from source.config.utilities import resolve_input_path
from source.data_structures import LoadResults
from source.load.contracts import (
    LoadProviderRequest,
    LoadProviderResult,
    ProfileTable,
    validate_profile_table,
)


def build_supplied_profiles(
    request: LoadProviderRequest,
    *,
    python_rng: object = None,
    numpy_rng: object = None,
) -> LoadProviderResult:
    """Build a canonical table from profiles supplied directly by the caller."""
    del python_rng, numpy_rng
    profiles = _supplied_profiles(request.settings.get("profiles"))
    if profiles is None:
        raise ValueError(
            "The load pipeline can only be disabled when downstream load "
            "profiles are supplied explicitly"
        )
    profiles = validate_profile_table(
        profiles,
        request.calendar,
        request.profile_type_ids or None,
    )
    return LoadProviderResult(
        profiles=profiles,
        provenance={str(column): "supplied" for column in profiles.columns},
    )


def build_external_profiles(
    request: LoadProviderRequest,
    *,
    python_rng: object = None,
    numpy_rng: object = None,
) -> LoadProviderResult:
    """Load or accept a complete external canonical profile table."""
    del python_rng, numpy_rng
    supplied = _supplied_profiles(request.settings.get("profiles"))
    profiles = (
        supplied
        if supplied is not None
        else _load_external_profiles(request)
    )
    profiles = _validate_external_profiles(
        profiles,
        expected_calendar=request.calendar,
    )
    return LoadProviderResult(
        profiles=profiles,
        provenance={str(column): "external" for column in profiles.columns},
    )


def _supplied_profiles(value: Any) -> ProfileTable | None:
    if value is None:
        return None
    if isinstance(value, LoadResults):
        if "load" not in value.profiles:
            raise TypeError(
                "Supplied LoadResults must contain a DataFrame at "
                "profiles['load']"
            )
        value = value.profiles["load"]
    if isinstance(value, pd.DataFrame):
        return value.copy()
    raise TypeError(
        "Supplied load profiles must be a pandas DataFrame or LoadResults, "
        f"not {type(value).__name__}"
    )


def _load_external_profiles(
    request: LoadProviderRequest,
) -> ProfileTable:
    configured_path = request.settings.get("path")
    if configured_path is None:
        return _load_package_external_profiles(request)
    path = resolve_input_path(request.run_context.input_root, configured_path)
    if not path.is_file():
        raise FileNotFoundError(f"External load profile not found: {path}")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        header = next(csv.reader(stream), [])
    profile_ids = header[1:]
    if len(profile_ids) != len(set(profile_ids)):
        raise ValueError(
            "External load profiles contain duplicated participant or profile "
            "identifiers"
        )
    frame = pd.read_csv(path, index_col=0, float_precision="round_trip")
    frame.index = pd.to_datetime(frame.index, errors="raise")
    frame.index.name = frame.index.name or "datetime"
    return frame


def _load_package_external_profiles(
    request: LoadProviderRequest,
) -> ProfileTable:
    scenario_root_value = request.config_results.metadata.get("scenario_root")
    if scenario_root_value is None:
        raise ValueError(
            "Package-local external load profiles require the Alternative A "
            "scenario_root metadata"
        )
    scenario_root = Path(str(scenario_root_value)).resolve()
    workbook = scenario_root / "load_profiles.xlsx"
    if not workbook.is_file():
        raise FileNotFoundError(
            f"Package-local external load workbook not found: {workbook}"
        )
    contract = _read_package_external_contract(scenario_root, workbook)
    profile_ids = tuple(str(profile_id) for profile_id in contract["profile_ids"])
    values = pd.read_excel(workbook, sheet_name="profile_values")
    required_columns = tuple(contract["required_columns"])
    missing_columns = sorted(set(required_columns).difference(values.columns))
    if missing_columns:
        raise ValueError(
            "Package-local external profile values are missing columns: "
            f"{missing_columns}"
        )
    if values.empty:
        raise ValueError(
            "Package-local external profile values are empty; provide a "
            "complete user profile DataFrame or populate load_profiles.xlsx"
        )
    values["profile_id"] = values["profile_id"].astype(str)
    unexpected_ids = sorted(set(values["profile_id"]).difference(profile_ids))
    missing_ids = sorted(set(profile_ids).difference(values["profile_id"]))
    if unexpected_ids or missing_ids:
        raise ValueError(
            "Package-local external profile IDs do not match the contract: "
            f"missing={missing_ids}, unexpected={unexpected_ids}"
        )
    values["timestamp"] = pd.to_datetime(values["timestamp"], errors="raise")
    frame = values.pivot(
        index="timestamp",
        columns="profile_id",
        values="value",
    ).sort_index()
    frame.index.name = "datetime"
    return frame.reindex(columns=profile_ids)


def _read_package_external_contract(
    scenario_root: Path,
    workbook: Path,
) -> dict[str, Any]:
    contract_path = scenario_root / "external_profile_provider_contract.json"
    if contract_path.is_file():
        try:
            contract = json.loads(contract_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ValueError(
                f"Invalid external profile provider contract: {contract_path}"
            ) from error
    else:
        rows = pd.read_excel(workbook, sheet_name="provider_contract").to_dict(
            "records"
        )
        contract = {}
        for row in rows:
            field = row.get("field")
            if field is None:
                continue
            value = row.get("value")
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except json.JSONDecodeError:
                    pass
            contract[str(field)] = value
    required = {"profile_ids", "required_columns"}
    missing = sorted(required.difference(contract))
    if missing:
        raise ValueError(
            "External profile provider contract is missing fields: "
            f"{missing}"
        )
    return contract


def _validate_external_profiles(
    profiles: ProfileTable,
    *,
    expected_calendar: pd.DataFrame | None = None,
) -> ProfileTable:
    if profiles.columns.has_duplicates:
        raise ValueError(
            "External load profiles contain duplicated participant or profile "
            "identifiers"
        )
    try:
        return validate_profile_table(
            profiles,
            expected_calendar
            if expected_calendar is not None
            else pd.DatetimeIndex(profiles.index),
        )
    except ValueError as error:
        if "do not match the simulation calendar" in str(error):
            if expected_calendar is not None and "datetime" in expected_calendar:
                expected_index = pd.DatetimeIndex(
                    pd.to_datetime(expected_calendar["datetime"], errors="raise"),
                    name=profiles.index.name or "datetime",
                )
                missing = expected_index.difference(profiles.index)
                extra = profiles.index.difference(expected_index)
                raise ValueError(
                    "External load profiles do not match the simulation "
                    f"calendar: {len(missing)} missing and {len(extra)} "
                    "extra timestamps"
                ) from error
        raise
