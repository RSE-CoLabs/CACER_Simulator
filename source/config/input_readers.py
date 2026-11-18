from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import pandas as pd

from source.config.alternative_a import (
    ALTERNATIVE_A_SCHEMA_VERSION,
    load_alternative_a_package,
)
from source.config.contracts_v2 import (
    CanonicalScenarioV2,
)
from source.config.utilities import load_yaml
from source.data_structures import BuildingProperties, HeatPumpProperties


@dataclass(frozen=True, slots=True)
class ConfigurationSource:
    schema_version: str
    settings: Mapping[str, Any]
    user_rows: pd.DataFrame
    tariff_periods: pd.DataFrame
    municipalities: pd.DataFrame
    building_properties: Mapping[str, BuildingProperties]
    heat_pump_properties: Mapping[str, HeatPumpProperties]
    metadata: Mapping[str, Any]
    canonical_scenario: CanonicalScenarioV2 | None = None


def read_configuration_source(
    input_root: Path,
    config_path: Path,
) -> ConfigurationSource:
    header = load_yaml(config_path)
    version = header.get("schema_version")
    if version == ALTERNATIVE_A_SCHEMA_VERSION:
        return read_alternative_a_configuration_source(
            config_path.parent,
            input_root=input_root,
        )
    raise ValueError(
        f"Unsupported input schema_version {version!r} in {config_path}; "
        f"expected {ALTERNATIVE_A_SCHEMA_VERSION!r}"
    )


def read_alternative_a_configuration_source(
    package_root: Path,
    *,
    input_root: Path,
) -> ConfigurationSource:
    package = load_alternative_a_package(package_root)
    scenario = package.canonical_scenario
    municipalities_path = package_root / "municipalities.csv"
    if municipalities_path.is_file():
        municipalities = pd.read_csv(
            municipalities_path,
            encoding="unicode_escape",
        )
        municipalities_reference = str(municipalities_path)
    else:
        try:
            municipalities = pd.read_excel(
                package_root / scenario.manifest.resources.participants,
                sheet_name="municipalities",
            )
        except ValueError as error:
            raise FileNotFoundError(
                "Alternative A municipality dataset not found in the package: "
                f"{municipalities_path} or scenario_data.xlsx#municipalities"
            ) from error
        municipalities_reference = (
            f"{package_root / scenario.manifest.resources.participants}"
            "#municipalities"
        )
    return ConfigurationSource(
        schema_version=ALTERNATIVE_A_SCHEMA_VERSION,
        settings=_canonical_runtime_settings(
            scenario,
            input_root,
            package_root=package_root,
        ),
        user_rows=_canonical_user_rows(scenario),
        tariff_periods=package.tariff_periods,
        municipalities=municipalities,
        building_properties=package.building_properties,
        heat_pump_properties=package.heat_pump_properties,
        metadata={
            "reader": "alternative-a-v1",
            "config_path": str(package_root / "scenario.yml"),
            "scenario_root": str(package_root),
            "source_schema_version": ALTERNATIVE_A_SCHEMA_VERSION,
            "finance_input_root": str(package_root),
            "reporting_input_root": str(package_root),
            "tariff_periods_path": (
                f"{package_root / scenario.manifest.resources.tariff_periods}"
                "#tariff_periods"
            ),
            "municipalities_path": municipalities_reference,
            "building_properties_path": str(
                package_root / scenario.manifest.resources.building_properties
            ),
            "heat_pump_properties_path": str(
                package_root / scenario.manifest.resources.heat_pump_properties
            ),
            "unresolved_building_ids": package.unresolved_building_ids,
        },
        canonical_scenario=scenario,
    )


def _canonical_runtime_settings(
    scenario: CanonicalScenarioV2,
    input_root: Path,
    *,
    package_root: Path | None = None,
) -> dict[str, Any]:
    manifest = scenario.manifest
    resources = manifest.resources
    technical = manifest.technical
    simulation = manifest.simulation
    local_root = package_root or input_root
    package_local = package_root is not None
    path_value = lambda resource: str(local_root / resource) if package_local else str(resource)
    return {
        "schema_version": ALTERNATIVE_A_SCHEMA_VERSION,
        "start_date": simulation.start_date,
        "project_lifetime_yrs": simulation.duration_years,
        "type_of_cacer": manifest.community.type,
        "delta_t": (
            "15Min" if simulation.timestep_minutes == 15 else "1H"
        ),
        "provincia_it": manifest.community.province,
        "rand_factor": simulation.participating_load_random_variation_percent,
        "rand_factor_noCER": (
            simulation.non_participating_load_random_variation_percent
        ),
        "perdite_MT": technical.medium_voltage_loss_fraction,
        "perdite_BT": technical.low_voltage_loss_fraction,
        "TRASe": technical.transmission_tariff_eur_per_mwh,
        "BTAU": technical.avoided_distribution_eur_per_mwh,
        "Cpr_bt": technical.avoided_grid_low_voltage_eur_per_kwh,
        "Cpr_mt": technical.avoided_grid_medium_voltage_eur_per_kwh,
        "dod": technical.battery_depth_of_discharge_fraction,
        "round_trip_efficiency": (
            technical.battery_round_trip_efficiency_fraction
        ),
        "pv_derating_factor": technical.pv_annual_derating_fraction,
        "battery_derating_factor": (
            technical.battery_derating_fraction_per_cycle
        ),
        "market_scenario": next(
            row.name
            for row in scenario.catalogs.market_scenarios
            if row.id == scenario.finance_assumptions.market_scenario_id
        ),
        "load_emulator_version": manifest.pipelines.load.mode,
        "category_id": {
            category.id: category.code
            for category in scenario.catalogs.participant_categories
        },
        "filename_appliances_load": path_value(resources.load_v1_appliance_profiles),
        "filename_usage_probability": path_value(
            resources.load_v1_usage_probabilities
        ),
        "filename_user_load_arera": path_value(resources.arera_load_profiles),
        "filename_carico_input": path_value(resources.custom_load_profiles),
        "_pv_weather_data": str(
            local_root / resources.pv_weather_data
        ),
        "filename_weather_data_selected_years": path_value(resources.weather_data),
        "_finance_input_root": str(local_root / resources.finance_root)
        if package_local
        else str(resources.finance_root),
        "_reporting_input_root": str(local_root / resources.reporting_root)
        if package_local
        else str(resources.reporting_root),
    }


def _canonical_user_rows(scenario: CanonicalScenarioV2) -> pd.DataFrame:
    location_names = {
        row.id: row.name for row in scenario.catalogs.locations
    }
    funding_names = {
        row.id: row.name for row in scenario.catalogs.funding_schemes
    }
    memberships = {
        row.participant_id: row for row in scenario.memberships
    }
    loads = {row.participant_id: row for row in scenario.load_assignments}
    thermal = {
        row.participant_id: row for row in scenario.thermal_assignments
    }
    generation: dict[str, dict[str, Any]] = {}
    for asset in scenario.generation_assets:
        values = generation.setdefault(asset.owner_participant_id, {})
        if asset.technology in values:
            raise ValueError(
                "The shared runtime configuration supports one generation "
                f"asset per technology and participant; duplicate "
                f"{asset.technology!r} for {asset.owner_participant_id!r}"
            )
        values[asset.technology] = asset
    storage: dict[str, Any] = {}
    for asset in scenario.storage_assets:
        if asset.owner_participant_id in storage:
            raise ValueError(
                "The shared runtime configuration supports one storage asset "
                f"per participant; duplicate for {asset.owner_participant_id!r}"
            )
        storage[asset.owner_participant_id] = asset
    finance = {row.asset_id: row for row in scenario.finance_assignments}

    rows: list[dict[str, Any]] = []
    for participant in scenario.participants:
        membership = memberships.get(participant.participant_id)
        load = loads.get(participant.participant_id)
        thermal_assignment = thermal.get(participant.participant_id)
        assets = generation.get(participant.participant_id, {})
        pv = assets.get("pv")
        wind = assets.get("wind")
        battery = storage.get(participant.participant_id)
        owned_assets = [
            asset
            for asset in (pv, wind, battery)
            if asset is not None
        ]
        funding_rows = [
            finance.get(
                asset.asset_id
                if hasattr(asset, "asset_id")
                else asset.storage_id
            )
            for asset in owned_assets
        ]
        funding_values = [row for row in funding_rows if row is not None]
        funding = funding_values[0] if funding_values else None
        if len(
            {
                (
                    row.funding_scheme_id,
                    row.private_grant_fraction,
                    row.public_grant_fraction,
                    row.debt_fraction,
                    row.disbursement_month,
                )
                for row in funding_values
            }
        ) > 1:
            raise ValueError(
                "Legacy runtime normalization requires one funding assignment "
                f"per participant; {participant.participant_id!r} has differing "
                "asset assignments"
            )
        commissioning = {
            asset.commissioning_month for asset in owned_assets
        }
        retirement = {
            asset.retirement_month for asset in owned_assets
        }
        if len(commissioning) > 1 or len(retirement) > 1:
            raise ValueError(
                "Legacy runtime normalization requires common asset lifecycle "
                f"months for participant {participant.participant_id!r}"
            )
        rows.append(
            {
                "number_type_id": None,
                "flag": participant.active,
                "user_type": participant.participant_id,
                "num": participant.represented_count,
                "stakeholder": None,
                "type": None,
                "consuming": None,
                "producing": None,
                "category": participant.category_id,
                "power_range": participant.power_range,
                "supplier": load.supplier_id if load else None,
                "tariff": load.tariff_id if load else None,
                "load_profile_id": load.profile_id if load else None,
                "flag_DSM": load.demand_side_management if load else False,
                "pv": pv.capacity_kw if pv else None,
                "tilt_angle": pv.tilt_degrees if pv else None,
                "azimuth": pv.azimuth_degrees if pv else None,
                "pv_mounting": pv.mounting if pv else None,
                "wind": wind.capacity_kw if wind else None,
                "battery": battery.capacity_kwh if battery else None,
                "new_plant": any(asset.new_plant for asset in (pv, wind) if asset),
                "voltage": None,
                "mv_cabinet": False,
                "building_archetype": (
                    thermal_assignment.building_archetype_id
                    if thermal_assignment
                    else None
                ),
                "hvac_type": (
                    thermal_assignment.hvac_type if thermal_assignment else None
                ),
                "th_comfort_heating": (
                    thermal_assignment.heating_comfort_celsius
                    if thermal_assignment
                    else None
                ),
                "th_comfort_cooling": (
                    thermal_assignment.cooling_comfort_celsius
                    if thermal_assignment
                    else None
                ),
                "heat_load": None,
                "error": None,
                "flag_cacer": membership is not None,
                "denomination": participant.name,
                "funding_scheme": (
                    funding_names[funding.funding_scheme_id]
                    if funding
                    else None
                ),
                "dummy_user": participant.dummy_user,
                "condominium": participant.condominium,
                "grant_private": (
                    funding.private_grant_fraction if funding else 0
                ),
                "grant_pnrr": (
                    funding.public_grant_fraction if funding else 0
                ),
                "debt": funding.debt_fraction if funding else 0,
                "disbursement_month": (
                    funding.disbursement_month if funding else None
                ),
                "commissioning_month": (
                    next(iter(commissioning)) if commissioning else None
                ),
                "entry_month": membership.entry_month if membership else 1,
                "exit_month": (
                    "end"
                    if membership is None or membership.exit_month is None
                    else membership.exit_month + 1
                ),
                "CP": None,
                "location": location_names[participant.location_id],
            }
        )
    return pd.DataFrame(rows)


