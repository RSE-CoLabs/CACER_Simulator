from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Mapping

import openpyxl
import pandas as pd
from pydantic import BaseModel, ConfigDict, TypeAdapter

from source.config.contracts_v2 import (
    CSV_MODELS,
    CanonicalScenarioV2,
    CatalogEntry,
    CatalogsV2,
    CommunitySettings,
    FinanceAssumptionsV2,
    ParticipantCategoryV2,
    PipelineSettings,
    ScenarioManifestV2,
    SimulationSettings,
    TechnicalAssumptions,
)
from source.config.utilities import load_yaml
from source.data_structures import BuildingProperties, HeatPumpProperties


ALTERNATIVE_A_SCHEMA_VERSION = "alternative-a-v1"


class _AlternativeAModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AlternativeAReferences(_AlternativeAModel):
    scenario_data: Literal["scenario_data.xlsx"]
    network_data: Literal["network_data.xlsx"]
    technology_catalog: Literal["technology_catalog.yml", "technology_catalog.xlsx"]
    load_profiles: Literal["load_profiles.xlsx"]
    climate_catalog: Literal["climate_catalog.yml", "climate_catalog.xlsx"]
    economic_catalog: Literal["economic_catalog.yml", "economic_catalog.xlsx"]
    output_presets: Literal["output_presets.yml"]


class AlternativeAReferenceCatalogs(_AlternativeAModel):
    participant_categories: list[ParticipantCategoryV2]
    locations: list[CatalogEntry]
    municipalities_dataset: Literal["italian_municipalities"]


class AlternativeAScenarioManifest(_AlternativeAModel):
    schema_version: Literal["alternative-a-v1"]
    scenario_id: str
    name: str
    simulation: SimulationSettings
    community: CommunitySettings
    technical_assumptions: TechnicalAssumptions
    modules: PipelineSettings
    references: AlternativeAReferences
    reference_catalogs: AlternativeAReferenceCatalogs
    legacy_metadata: Mapping[str, Any] | None = None
    migration_metadata: Mapping[str, Any] | None = None
    validation_metadata: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class AlternativeAPackage:
    manifest: AlternativeAScenarioManifest
    canonical_scenario: CanonicalScenarioV2
    tariff_periods: pd.DataFrame
    building_properties: Mapping[str, BuildingProperties]
    heat_pump_properties: Mapping[str, HeatPumpProperties]
    unresolved_building_ids: tuple[str, ...]


def load_alternative_a_package(
    package_root: Path,
) -> AlternativeAPackage:
    package_root = package_root.resolve()
    manifest = AlternativeAScenarioManifest.model_validate(
        load_yaml(package_root / "scenario.yml")
    )
    references = manifest.references
    resource_paths = _validate_package_resources(package_root, manifest)
    technology = _load_technology_catalog(resource_paths["technology_catalog"])
    economic = _load_economic_catalog(resource_paths["economic_catalog"])
    _validate_climate_catalog(resource_paths["climate_catalog"])
    _load_versioned_mapping(resource_paths["output_presets"])

    scenario_tables = _read_workbook_tables(
        resource_paths["scenario_data"]
    )
    network_tables = _read_workbook_tables(
        resource_paths["network_data"]
    )
    profile_tables = _read_workbook_tables(
        resource_paths["load_profiles"]
    )

    catalogs = _canonical_catalogs(
        manifest,
        technology,
        economic,
        profile_tables,
        scenario_tables,
    )
    canonical = CanonicalScenarioV2.model_validate(
        {
            "manifest": _canonical_manifest(manifest),
            "catalogs": catalogs,
            "finance_assumptions": FinanceAssumptionsV2.model_validate(
                economic["scenario_assumptions"]
            ),
            **_canonical_tables(scenario_tables, network_tables),
        }
    )
    building_properties, unresolved = _property_catalog(
        technology,
        "buildings",
        BuildingProperties,
    )
    heat_pump_properties, unresolved_heat_pumps = _property_catalog(
        technology,
        "heat_pumps",
        HeatPumpProperties,
    )
    if unresolved_heat_pumps:
        raise ValueError(
            "Alternative A heat-pump entries lack properties: "
            f"{sorted(unresolved_heat_pumps)}"
        )
    return AlternativeAPackage(
        manifest=manifest,
        canonical_scenario=canonical,
        tariff_periods=pd.DataFrame(economic["tariff_periods"]),
        building_properties=building_properties,
        heat_pump_properties=heat_pump_properties,
        unresolved_building_ids=tuple(sorted(unresolved)),
    )


def _load_versioned_mapping(path: Path) -> dict[str, Any]:
    values = load_yaml(path)
    if values.get("schema_version") != ALTERNATIVE_A_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported schema_version in {path}: "
            f"{values.get('schema_version')!r}"
        )
    return values


def _validate_package_resources(
    package_root: Path,
    manifest: AlternativeAScenarioManifest,
) -> dict[str, Path]:
    references = manifest.references.model_dump()
    paths: dict[str, Path] = {}
    for name, reference in references.items():
        candidate = (package_root / reference).resolve()
        try:
            candidate.relative_to(package_root)
        except ValueError as error:
            raise ValueError(
                f"Alternative A resource {name!r} must remain inside "
                f"scenario package: {reference!r}"
            ) from error
        if not candidate.is_file():
            raise FileNotFoundError(
                f"Alternative A package resource {name!r} is missing: "
                f"{candidate}"
            )
        paths[name] = candidate
    if manifest.modules.load.mode == "external":
        contract = package_root / "external_profile_provider_contract.json"
        if contract.is_file():
            try:
                contract_values = json.loads(contract.read_text(encoding="utf-8"))
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid external profile provider contract: {contract}"
                ) from error
        else:
            contract_values = _read_embedded_external_provider_contract(
                paths["load_profiles"]
            )
        required = {
            "provider_id",
            "profile_ids",
            "timestamp_start",
            "timestamp_end",
            "timestep_minutes",
            "value_unit",
            "timezone",
            "required_columns",
        }
        missing = sorted(required.difference(contract_values))
        if missing:
            raise ValueError(
                "External profile provider contract is missing fields: "
                f"{missing}"
            )
    return paths


def _read_embedded_external_provider_contract(path: Path) -> dict[str, Any]:
    tables = _read_workbook_tables(path)
    rows = tables.get("provider_contract")
    if not rows:
        raise FileNotFoundError(
            "External Alternative A profiles require a provider contract "
            f"as {path.name!r} sheet 'provider_contract' or "
            f"package-local external_profile_provider_contract.json"
        )
    values: dict[str, Any] = {}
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
        values[str(field)] = value
    return values


def _load_technology_catalog(path: Path) -> dict[str, Any]:
    if path.suffix.lower() == ".yml":
        return _load_versioned_mapping(path)
    tables = _read_workbook_tables(path)
    buildings = _technology_entries(
        tables,
        "buildings",
        "building_properties",
        "building_id",
    )
    heat_pumps = _technology_entries(
        tables,
        "heat_pumps",
        "heat_pump_properties",
        "heat_pump_id",
    )
    return {
        "schema_version": ALTERNATIVE_A_SCHEMA_VERSION,
        "buildings": buildings,
        "heat_pumps": heat_pumps,
    }


def _technology_entries(
    tables: Mapping[str, list[dict[str, Any]]],
    entity_sheet: str,
    property_sheet: str,
    identifier_column: str,
) -> list[dict[str, Any]]:
    entities = _required_table(tables, entity_sheet)
    properties = _required_table(tables, property_sheet)
    by_set: dict[str, dict[str, tuple[Any, Any]]] = {}
    for row in properties:
        by_set.setdefault(str(row["property_set_id"]), {})[
            str(row["parameter"])
        ] = (row.get("value"), row.get("value_type"))
    entries = []
    for row in entities:
        property_set_id = str(row["property_set_id"])
        property_values = {
            str(key): _decode_property_value(value, value_type)
            for key, (value, value_type) in by_set.get(property_set_id, {}).items()
        }
        entries.append(
            {
                "id": str(row[identifier_column]),
                "name": str(row["name"]),
                "properties": property_values or None,
            }
        )
    return entries


def _decode_property_value(value: Any, value_type: Any) -> Any:
    if value_type == "json" and isinstance(value, str):
        return json.loads(value)
    return value


def _load_economic_catalog(path: Path) -> dict[str, Any]:
    if path.suffix.lower() == ".yml":
        return _load_versioned_mapping(path)
    tables = _read_workbook_tables(path)
    assumptions = {
        str(row["parameter"]): row.get("value")
        for row in _required_table(tables, "scenario_assumptions")
    }
    assumptions["schema_version"] = 2
    tariffs = [
        {"id": row["tariff_id"], "name": row["name"]}
        for row in _required_table(tables, "tariffs")
    ]
    periods = _normalize_tariff_periods(
        _required_table(tables, "tariff_periods")
    )
    funding = _group_fraction_rows(
        _required_table(tables, "funding_schemes"), include_ownership=True
    )
    repartition = _group_fraction_rows(
        _required_table(tables, "repartition_schemes"), include_ownership=False
    )
    markets = [
        {
            "id": row["market_scenario_id"],
            "name": row["name"],
        }
        for row in _required_table(tables, "market_scenarios")
    ]
    return {
        "schema_version": ALTERNATIVE_A_SCHEMA_VERSION,
        "scenario_assumptions": assumptions,
        "tariffs": tariffs,
        "tariff_periods": periods,
        "funding_schemes": funding,
        "repartition_schemes": repartition,
        "market_scenarios": markets,
    }


def _normalize_tariff_periods(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        hour = str(row["hour"])
        day_type = str(row["day_type"])
        if day_type not in {"Lav", "Sab", "Dom"}:
            raise ValueError(f"Unsupported tariff day type: {day_type!r}")
        entry = grouped.setdefault(hour, {"Hour": hour})
        value = row.get("value")
        if day_type in entry and entry[day_type] != value:
            raise ValueError(
                f"Conflicting tariff period values for {hour!r}/{day_type!r}"
            )
        entry[day_type] = value
    missing = [
        hour
        for hour, row in grouped.items()
        if any(day_type not in row for day_type in ("Lav", "Sab", "Dom"))
    ]
    if missing:
        raise ValueError(
            "Tariff periods are missing day types for hours: "
            f"{sorted(missing)}"
        )
    return list(grouped.values())


def _group_fraction_rows(
    rows: list[dict[str, Any]],
    *,
    include_ownership: bool,
) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        scheme_id = str(row["scheme_id"])
        entry = grouped.setdefault(
            scheme_id,
            {
                "id": scheme_id,
                "name": row["name"],
            },
        )
        if include_ownership:
            entry["ownership"] = row["ownership"]
            entry["esco"] = bool(row["esco"])
        entry[str(row["fraction_key"])] = row["fraction"]
    return list(grouped.values())


def _validate_climate_catalog(path: Path) -> None:
    if path.suffix.lower() == ".yml":
        _load_versioned_mapping(path)
        return
    tables = _read_workbook_tables(path)
    for name in ("datasets", "pv_tmy", "weather", "future_weather"):
        _required_table(tables, name)


def _read_workbook_tables(
    path: Path,
) -> dict[str, list[dict[str, Any]]]:
    if not path.is_file():
        raise FileNotFoundError(f"Alternative A workbook not found: {path}")
    workbook = openpyxl.load_workbook(
        path,
        read_only=True,
        data_only=False,
    )
    result: dict[str, list[dict[str, Any]]] = {}
    try:
        for sheet in workbook.worksheets:
            if (
                path.name == "economic_catalog.xlsx"
                and sheet.title.startswith("finance_")
            ):
                continue
            rows = sheet.iter_rows(values_only=True)
            header = next(rows, ())
            columns = [str(value) for value in header]
            if not columns or any(value == "None" for value in columns):
                raise ValueError(f"Invalid header in {path}:{sheet.title}")
            if len(columns) != len(set(columns)):
                raise ValueError(f"Duplicate columns in {path}:{sheet.title}")
            records = []
            for row in rows:
                if not any(value is not None for value in row):
                    continue
                if len(row) > len(columns):
                    raise ValueError(
                        f"Row has more values than columns in "
                        f"{path}:{sheet.title}"
                    )
                padded = (*row, *(None for _ in range(len(columns) - len(row))))
                records.append(
                    dict(zip(columns, padded, strict=True))
                )
            result[sheet.title] = records
    finally:
        workbook.close()
    return result


def _canonical_catalogs(
    manifest: AlternativeAScenarioManifest,
    technology: Mapping[str, Any],
    economic: Mapping[str, Any],
    profile_tables: Mapping[str, list[dict[str, Any]]],
    scenario_tables: Mapping[str, list[dict[str, Any]]],
) -> CatalogsV2:
    profile_rows = _required_table(profile_tables, "profile_catalog")
    assigned_profile_ids = {
        str(row["profile_id"])
        for row in _required_table(scenario_tables, "load_assignments")
    }
    return CatalogsV2.model_validate(
        {
            "schema_version": 2,
            "participant_categories": [
                row.model_dump()
                for row in manifest.reference_catalogs.participant_categories
            ],
            "locations": [
                row.model_dump()
                for row in manifest.reference_catalogs.locations
            ],
            "load_profiles": [
                {"id": row["profile_id"], "name": row["name"]}
                for row in profile_rows
                if str(row["profile_id"]) in assigned_profile_ids
            ],
            "tariffs": economic["tariffs"],
            "funding_schemes": economic["funding_schemes"],
            "repartition_schemes": economic["repartition_schemes"],
            "building_archetypes": [
                {"id": row["id"], "name": row["name"]}
                for row in technology["buildings"]
            ],
            "heat_pumps": [
                {"id": row["id"], "name": row["name"]}
                for row in technology["heat_pumps"]
            ],
            "market_scenarios": economic["market_scenarios"],
        }
    )


def _canonical_manifest(
    manifest: AlternativeAScenarioManifest,
) -> ScenarioManifestV2:
    references = manifest.references
    resources = {
        "catalogs": references.economic_catalog,
        "participants": "scenario_data.xlsx",
        "memberships": "scenario_data.xlsx",
        "load_assignments": "scenario_data.xlsx",
        "generation_assets": "scenario_data.xlsx",
        "storage_assets": "scenario_data.xlsx",
        "thermal_assignments": "scenario_data.xlsx",
        "finance_assignments": "scenario_data.xlsx",
        "finance_assumptions": references.economic_catalog,
        "grid_buses": "network_data.xlsx",
        "grid_lines": "network_data.xlsx",
        "grid_transformers": "network_data.xlsx",
        "grid_switches": "network_data.xlsx",
        "grid_external_sources": "network_data.xlsx",
        "grid_loads": "network_data.xlsx",
        "grid_connections": "network_data.xlsx",
        "tariff_periods": references.economic_catalog,
        "municipalities": "scenario_data.xlsx",
        "building_properties": references.technology_catalog,
        "heat_pump_properties": references.technology_catalog,
        "load_v1_appliance_profiles": references.load_profiles,
        "load_v1_usage_probabilities": references.load_profiles,
        "arera_load_profiles": references.load_profiles,
        "custom_load_profiles": references.load_profiles,
        "pv_weather_data": references.climate_catalog,
        "weather_data": references.climate_catalog,
        "finance_root": references.economic_catalog,
        "reporting_root": references.output_presets,
    }
    return ScenarioManifestV2.model_validate(
        {
            "schema_version": 2,
            "scenario_id": manifest.scenario_id,
            "name": manifest.name,
            "simulation": manifest.simulation.model_dump(),
            "community": manifest.community.model_dump(),
            "technical": manifest.technical_assumptions.model_dump(),
            "pipelines": manifest.modules.model_dump(),
            "resources": resources,
        }
    )


def _canonical_tables(
    scenario_tables: Mapping[str, list[dict[str, Any]]],
    network_tables: Mapping[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    sheet_names = {
        "participants": "participants",
        "memberships": "memberships",
        "load_assignments": "load_assignments",
        "generation_assets": "generation_assets",
        "storage_assets": "storage_assets",
        "thermal_assignments": "thermal_assignments",
        "finance_assignments": "finance_assignments",
        "grid_buses": "buses",
        "grid_lines": "lines",
        "grid_transformers": "transformers",
        "grid_switches": "switches",
        "grid_external_sources": "external_sources",
        "grid_loads": "grid_loads",
        "grid_connections": "connections",
    }
    values: dict[str, Any] = {}
    for field_name, model in CSV_MODELS.items():
        workbook = (
            network_tables
            if field_name.startswith("grid_")
            else scenario_tables
        )
        rows = _required_table(workbook, sheet_names[field_name])
        values[field_name] = TypeAdapter(list[model]).validate_python(rows)
    return values


def _required_table(
    workbook: Mapping[str, list[dict[str, Any]]],
    name: str,
) -> list[dict[str, Any]]:
    try:
        return workbook[name]
    except KeyError as error:
        raise ValueError(f"Alternative A workbook is missing sheet {name!r}") from error


def _property_catalog(
    technology: Mapping[str, Any],
    section: str,
    model_type: type[BuildingProperties] | type[HeatPumpProperties],
) -> tuple[dict[str, Any], set[str]]:
    catalog: dict[str, Any] = {}
    unresolved: set[str] = set()
    for entry in technology[section]:
        identifier = str(entry["id"])
        if identifier in catalog or identifier in unresolved:
            raise ValueError(
                f"Duplicate Alternative A technology ID: {identifier}"
            )
        properties = entry.get("properties")
        if properties is None:
            unresolved.add(identifier)
        else:
            catalog[identifier] = model_type.model_validate(
                _expand_property_paths(properties)
            )
    if technology[section] and not catalog:
        raise ValueError(
            f"Alternative A technology section {section!r} has no properties"
        )
    return catalog, unresolved


def _expand_property_paths(properties: Mapping[str, Any]) -> dict[str, Any]:
    expanded: dict[str, Any] = {}
    for key, value in properties.items():
        target = expanded
        parts = str(key).split(".")
        for part in parts[:-1]:
            nested = target.get(part)
            if nested is None:
                nested = {}
                target[part] = nested
            elif not isinstance(nested, dict):
                raise ValueError(
                    f"Conflicting Alternative A technology property path: {key!r}"
                )
            target = nested
        leaf = parts[-1]
        if leaf in target:
            raise ValueError(
                f"Duplicate Alternative A technology property path: {key!r}"
            )
        target[leaf] = value
    return expanded
