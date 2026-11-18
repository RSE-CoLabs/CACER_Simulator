from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pandas as pd
import numpy as np

from source.config.utilities import resolve_input_path
from source.data_structures import (
    ConfigResults,
    EnergyResults,
    LoadResults,
    PipelineOptions,
    RunContext,
)
from source.energy.CACER_flows import CACER_energy_flows
from source.energy.CACER_flows_for_incentives import CACER_shared_energy
from source.energy.contracts import ProfileContract, validate_required_mapping_fields
from source.energy.HP_operation import HVACOptions, HPBoundaryInput, run_hp_operation
from source.energy.PV_generation import (
    PVSimulationOptions,
    simulate_pv_profiles,
    validate_external_pv_profiles,
)


HP_MODES = {"optimized", "non_optimized", "external", "disabled"}
PV_MODES = {"simulated", "external", "disabled"}
FLOW_VERSIONS = {"legacy"}
WEATHER_COLUMNS = (
    "datetime",
    "temp_air",
    "relative_humidity",
    "ghi",
    "dni",
    "dhi",
    "IR(h)",
    "wind_speed",
    "wind_direction",
    "pressure",
)


def run_energy_pipeline(
    run_context: RunContext,
    config_results: ConfigResults,
    upstream_results: Any | None = None,
    options: PipelineOptions | None = None,
) -> EnergyResults:
    """Run the energy domain entirely in memory, then persist its outputs."""
    selected_options = options or run_context.options.energy
    if not selected_options.enabled:
        return EnergyResults(
            metadata={
                "domain": "energy",
                "enabled": False,
                "version": selected_options.version,
                "status": "disabled",
            }
        )
    if not isinstance(upstream_results, LoadResults):
        raise TypeError("Energy pipeline requires upstream LoadResults")
    if config_results.normalized is None:
        raise ValueError("Energy pipeline requires normalized configuration results")

    settings = selected_options.settings
    _validate_energy_boundary(config_results, upstream_results, settings)
    hp_mode = _mode(settings, "hp_mode", "disabled", HP_MODES)
    pv_mode = _mode(settings, "pv_mode", "simulated", PV_MODES)
    flow_version = selected_options.version or str(
        settings.get("flow_version", "legacy")
    )
    if flow_version not in FLOW_VERSIONS:
        raise ValueError(
            f"Unsupported energy flow version {flow_version!r}; "
            f"expected one of {sorted(FLOW_VERSIONS)}"
        )

    load_profiles = _load_profiles(upstream_results)
    production = _run_pv(pv_mode, config_results, settings)
    hp_results = _run_hp(
        hp_mode,
        config_results,
        upstream_results,
        settings,
        production,
    )
    energy_load = _load_with_hvac(load_profiles, hp_results)

    normalized = config_results.normalized
    config = config_results.configuration
    user_flows = CACER_energy_flows(
        energy_load,
        production,
        normalized.registries.user_types,
        normalized.matrices.plant_type_operation,
        dod=float(config["dod"]),
        round_trip_efficiency=float(config["round_trip_efficiency"]),
        battery_derating_factor=float(config["battery_derating_factor"]),
        battery_enabled=bool(settings.get("battery_enabled", True)),
    )
    shared = CACER_shared_energy(
        user_flows,
        normalized.registries.user_types,
        normalized.registries.plants,
        normalized.recap,
    )
    artifacts = _save_energy_outputs(
        run_context.energy_output,
        production,
        hp_results,
        user_flows,
        shared.aggregate_hourly,
        shared.incentive_hourly,
        shared.incentive_yearly,
        shared.valorization_hourly,
    )
    return EnergyResults(
        flows={
            "users": user_flows,
            "aggregate_hourly": shared.aggregate_hourly,
        },
        production={"pv": production},
        hvac=hp_results.hvac,
        incentives={
            "hourly": shared.incentive_hourly,
            "yearly": shared.incentive_yearly,
            "valorization_hourly": shared.valorization_hourly,
        },
        artifacts=artifacts,
        metadata={
            "domain": "energy",
            "enabled": True,
            "version": flow_version,
            "status": "completed",
            "hp_mode": hp_mode,
            "pv_mode": pv_mode,
            "battery_enabled": bool(settings.get("battery_enabled", True)),
            "pv_simulation": production.attrs.get("pv_simulation"),
        },
    )


def _mode(
    settings: Mapping[str, Any],
    key: str,
    default: str,
    allowed: set[str],
) -> str:
    value = str(settings.get(key, default)).strip().lower().replace("-", "_")
    if value not in allowed:
        raise ValueError(f"{key} must be one of {sorted(allowed)}")
    return value


def _load_profiles(load_results: LoadResults) -> pd.DataFrame:
    profiles = load_results.profiles.get("load")
    if not isinstance(profiles, pd.DataFrame):
        raise ValueError("LoadResults.profiles['load'] must be a pandas DataFrame")
    return ProfileContract("load profiles", non_negative=True).normalize(profiles)


def _validate_energy_boundary(
    config_results: ConfigResults,
    load_results: LoadResults,
    settings: Mapping[str, Any],
) -> None:
    calendar = config_results.calendars.get("calendar")
    if not isinstance(calendar, pd.DataFrame) or "datetime" not in calendar:
        raise ValueError("ConfigResults.calendars['calendar'] must contain datetime")
    calendar_index = pd.DatetimeIndex(pd.to_datetime(calendar["datetime"]))
    if not calendar_index.is_unique or not calendar_index.is_monotonic_increasing:
        raise ValueError("simulation calendar must be unique and sorted")
    load_profiles = _load_profiles(load_results)
    if not load_profiles.index.equals(calendar_index):
        raise ValueError("load profile index must match the simulation calendar")
    normalized = config_results.normalized
    if normalized is None:
        raise ValueError("Energy pipeline requires normalized configuration results")
    validate_required_mapping_fields(
        config_results.configuration,
        ("dod", "round_trip_efficiency", "battery_derating_factor"),
        name="energy configuration",
    )
    for key in ("dod", "round_trip_efficiency", "battery_derating_factor"):
        try:
            value = float(config_results.configuration[key])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"energy configuration field {key!r} must be numeric") from exc
        if not pd.notna(value) or not np.isfinite(value):
            raise ValueError(f"energy configuration field {key!r} must be finite")
    dod = float(config_results.configuration["dod"])
    efficiency = float(config_results.configuration["round_trip_efficiency"])
    derating = float(config_results.configuration["battery_derating_factor"])
    if not 0 < dod <= 1:
        raise ValueError("energy configuration field 'dod' must be in (0, 1]")
    if not 0 < efficiency <= 1:
        raise ValueError(
            "energy configuration field 'round_trip_efficiency' must be in (0, 1]"
        )
    if not 0 <= derating < 1:
        raise ValueError(
            "energy configuration field 'battery_derating_factor' must be in [0, 1)"
        )


def _run_hp(
    mode: str,
    config_results: ConfigResults,
    load_results: LoadResults,
    settings: Mapping[str, Any],
    production: pd.DataFrame,
) -> EnergyResults:
    external = settings.get("external_hvac_profile")
    if isinstance(external, pd.DataFrame):
        ProfileContract("external HVAC profile").normalize(
            external,
            expected_index=_load_profiles(load_results).index,
        )
    hp_options = None
    if mode in {"non_optimized", "optimized"}:
        hp_options = _hp_options(config_results, settings, production)
    return run_hp_operation(
        HPBoundaryInput(config_results, load_results, external, hp_options),
        mode=mode,
    )


def _hp_options(
    config_results: ConfigResults,
    settings: Mapping[str, Any],
    production: pd.DataFrame,
) -> HVACOptions:
    configured = settings.get("hp_options")
    if isinstance(configured, HVACOptions):
        return configured
    values = dict(configured or {})
    if not isinstance(configured, (Mapping, type(None))):
        raise TypeError("hp_options must be HVACOptions or a mapping")
    weather = values.pop("weather", None)
    if weather is None:
        weather_path = resolve_input_path(
            Path(config_results.metadata["input_root"]),
            config_results.configuration["filename_weather_data_selected_years"],
        )
        weather = _load_weather_data(weather_path)
    if not isinstance(weather, pd.DataFrame):
        raise TypeError("hp_options.weather must be a DataFrame")
    coordinates = values.pop(
        "coordinates",
        (45.4641943, 9.1896346, "Milano", 110.0, "Etc/GMT+2"),
    )
    values.setdefault("pv_production", production)
    return HVACOptions(weather=weather, coordinates=tuple(coordinates), **values)


def _load_weather_data(path: Path) -> pd.DataFrame:
    return _load_climate_data(path, "weather")


def _load_with_hvac(
    load_profiles: pd.DataFrame,
    hp_results: EnergyResults,
) -> pd.DataFrame:
    adjusted = hp_results.hvac.get("load_profiles")
    if adjusted is None:
        return load_profiles
    if not isinstance(adjusted, pd.DataFrame):
        raise TypeError("HVAC load_profiles result must be a pandas DataFrame")
    if not adjusted.index.equals(load_profiles.index):
        raise ValueError("HVAC-adjusted load index must match LoadResults")
    return adjusted


def _run_pv(
    mode: str,
    config_results: ConfigResults,
    settings: Mapping[str, Any],
) -> pd.DataFrame:
    calendar_frame = config_results.calendars["calendar"]
    if mode == "disabled":
        index = pd.DatetimeIndex(pd.to_datetime(calendar_frame["datetime"]))
        return pd.DataFrame(index=index)
    if mode == "external":
        external = settings.get("external_pv_profiles")
        if not isinstance(external, pd.DataFrame):
            raise ValueError(
                "external PV mode requires external_pv_profiles DataFrame"
            )
        return validate_external_pv_profiles(external, calendar_frame)
    municipalities = config_results.data_structures.get("municipalities")
    if not isinstance(municipalities, pd.DataFrame):
        raise ValueError("PV simulation requires the municipalities table")
    production = simulate_pv_profiles(
        config_results.registries["user_types"],
        config_results.registries["plants"],
        calendar_frame,
        config_results.configuration,
        municipalities,
        options=_pv_options(settings, config_results.configuration),
    )
    return ProfileContract("simulated PV profiles", non_negative=True).normalize(
        production,
        expected_index=pd.DatetimeIndex(pd.to_datetime(calendar_frame["datetime"])),
    )


def _pv_options(
    settings: Mapping[str, Any],
    configuration: Mapping[str, Any] | None = None,
) -> PVSimulationOptions:
    configured = settings.get("pv_options")
    if configured is None:
        frozen_weather = (configuration or {}).get("_pv_weather_data")
        if frozen_weather is not None:
            weather = _load_pv_weather_data(Path(frozen_weather))
            return PVSimulationOptions(
                weather_source="frozen PVGIS TMY",
                coordinates={
                    "Milan": (
                        45.4641943,
                        9.1896346,
                        "Milan",
                        110.0,
                        "Etc/GMT+2",
                    )
                },
                weather={"Milan": weather},
            )
        return PVSimulationOptions()
    if isinstance(configured, PVSimulationOptions):
        return configured
    if isinstance(configured, Mapping):
        return PVSimulationOptions(**configured)
    raise TypeError("pv_options must be PVSimulationOptions or a mapping")


def _load_pv_weather_data(path: Path) -> pd.DataFrame:
    weather = _load_climate_data(path, "pv_tmy")
    return weather.set_index("datetime")


def _load_climate_data(path: Path, sheet_name: str) -> pd.DataFrame:
    if path.suffix.lower() in {".xls", ".xlsx", ".xlsm"}:
        climate = pd.read_excel(path, sheet_name=sheet_name)
    else:
        climate = pd.read_csv(path)
    if list(climate.columns) != list(WEATHER_COLUMNS):
        raise ValueError(
            f"Climate data must have columns {list(WEATHER_COLUMNS)!r}; "
            f"received {list(climate.columns)!r}"
        )
    climate["datetime"] = climate["datetime"].map(pd.Timestamp)
    return climate


def _save_energy_outputs(
    output_path: Path,
    production: pd.DataFrame,
    hp_results: EnergyResults,
    user_flows: Mapping[str, pd.DataFrame],
    aggregate: pd.DataFrame,
    incentive_hourly: pd.DataFrame,
    incentive_yearly: pd.DataFrame,
    valorization: pd.DataFrame,
) -> tuple[Path, ...]:
    artifacts: list[Path] = []
    users_path = output_path / "users"
    hvac_path = output_path / "hvac"
    users_path.mkdir(exist_ok=True)
    hvac_path.mkdir(exist_ok=True)
    artifacts.append(_save_csv(production, output_path / "pv_generation.csv"))
    artifacts.append(_save_csv(aggregate, output_path / "CACER_energy_hourly.csv"))
    artifacts.append(
        _save_csv(
            incentive_hourly,
            output_path / "shared_energy_incentive_hourly.csv",
        )
    )
    artifacts.append(
        _save_csv(
            incentive_yearly,
            output_path / "shared_energy_incentive_yearly.csv",
        )
    )
    artifacts.append(
        _save_csv(
            valorization,
            output_path / "shared_energy_valorization_hourly.csv",
        )
    )
    for user_id, frame in user_flows.items():
        artifacts.append(_save_csv(frame, users_path / f"{user_id}.csv"))
    _save_hvac_frames(hp_results.hvac, hvac_path, artifacts)
    return tuple(artifacts)


def _save_hvac_frames(
    values: Mapping[str, Any],
    output_path: Path,
    artifacts: list[Path],
    prefix: str = "",
) -> None:
    for name, value in values.items():
        artifact_name = f"{prefix}_{name}" if prefix else name
        if isinstance(value, pd.DataFrame):
            artifacts.append(_save_csv(value, output_path / f"{artifact_name}.csv"))
        elif isinstance(value, Mapping):
            _save_hvac_frames(value, output_path, artifacts, artifact_name)


def _save_csv(frame: pd.DataFrame, path: Path) -> Path:
    frame.to_csv(path)
    return path
