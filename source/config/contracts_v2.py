from __future__ import annotations

import csv
import math
import warnings
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Annotated, Any, Literal, Sequence, TypeVar

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    field_validator,
    model_validator,
)


CANONICAL_SCHEMA_VERSION = 2
Identifier = Annotated[
    str,
    Field(
        min_length=1,
        max_length=80,
        pattern=r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$",
        description=(
            "Stable lowercase identifier. Use underscores between segments; "
            "display labels are not identifiers."
        ),
    ),
]
Fraction = Annotated[
    float,
    Field(ge=0, le=1, description="Dimensionless fraction [p.u.]."),
]
PositiveMonth = Annotated[
    int,
    Field(ge=1, description="One-based month from the simulation start [month]."),
]


class CanonicalModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SimulationSettings(CanonicalModel):
    start_date: date = Field(description="First simulated day [ISO date].")
    duration_years: int = Field(gt=0, description="Simulation horizon [years].")
    timestep_minutes: Literal[15, 60] = Field(
        description="Uniform simulation time step [minutes]."
    )
    random_seed: int = Field(
        description="Seed controlling reproducible stochastic input generation."
    )
    participating_load_random_variation_percent: float = Field(
        default=0,
        ge=0,
        description="Default stochastic variation for participating loads [%].",
    )
    non_participating_load_random_variation_percent: float = Field(
        default=0,
        ge=0,
        description="Default stochastic variation for non-participating loads [%].",
    )


class CommunitySettings(CanonicalModel):
    community_id: Identifier
    name: str = Field(min_length=1, description="Human-readable community name.")
    type: Literal["CER", "AUC", "AID", "NO_CACER"]
    province: str = Field(
        min_length=1,
        description="Italian province used by tariff and weather lookups.",
    )
    location_id: Identifier = Field(
        description="Default location ID from catalogs.yml."
    )


class TechnicalAssumptions(CanonicalModel):
    medium_voltage_loss_fraction: Fraction
    low_voltage_loss_fraction: Fraction
    transmission_tariff_eur_per_mwh: float = Field(
        ge=0,
        description="Transmission tariff component [EUR/MWh].",
    )
    avoided_distribution_eur_per_mwh: float = Field(
        ge=0,
        description="Avoided low-voltage distribution component [EUR/MWh].",
    )
    avoided_grid_low_voltage_eur_per_kwh: float = Field(
        ge=0,
        description="Avoided low-voltage grid coefficient [EUR/kWh].",
    )
    avoided_grid_medium_voltage_eur_per_kwh: float = Field(
        ge=0,
        description="Avoided medium-voltage grid coefficient [EUR/kWh].",
    )
    pv_annual_derating_fraction: Fraction
    battery_derating_fraction_per_cycle: Fraction
    battery_depth_of_discharge_fraction: Annotated[
        float,
        Field(gt=0, le=1, description="Default battery depth of discharge [p.u.]."),
    ]
    battery_round_trip_efficiency_fraction: Annotated[
        float,
        Field(gt=0, le=1, description="Default battery round-trip efficiency [p.u.]."),
    ]


class LoadPipelineSettings(CanonicalModel):
    mode: Literal["generated", "external", "disabled"]

    @field_validator("mode", mode="before")
    @classmethod
    def migrate_legacy_mode(cls, value: Any) -> Any:
        if value == "emulator_v1":
            warnings.warn(
                "Load mode 'emulator_v1' is deprecated; use 'generated'.",
                DeprecationWarning,
                stacklevel=2,
            )
            return "generated"
        return value


class PipelineSettings(CanonicalModel):
    load: LoadPipelineSettings
    energy: Literal["simulate", "external", "disabled"]
    grid: Literal["execute", "disabled"]
    finance: Literal["execute", "disabled"]
    reporting: Literal["execute", "disabled"]


class ScenarioResources(CanonicalModel):
    catalogs: Path
    participants: Path
    memberships: Path
    load_assignments: Path
    generation_assets: Path
    storage_assets: Path
    thermal_assignments: Path
    finance_assignments: Path
    finance_assumptions: Path
    grid_buses: Path
    grid_lines: Path
    grid_transformers: Path
    grid_switches: Path
    grid_external_sources: Path
    grid_loads: Path
    grid_connections: Path
    tariff_periods: Path
    municipalities: Path
    building_properties: Path
    heat_pump_properties: Path
    load_v1_appliance_profiles: Path
    load_v1_usage_probabilities: Path
    arera_load_profiles: Path
    custom_load_profiles: Path
    pv_weather_data: Path
    weather_data: Path
    finance_root: Path
    reporting_root: Path

    @field_validator("*")
    @classmethod
    def require_portable_relative_path(cls, value: Path) -> Path:
        normalized = PurePosixPath(str(value).replace("\\", "/"))
        if normalized.is_absolute() or ".." in normalized.parts:
            raise ValueError("resource paths must be scenario-relative and cannot contain '..'")
        return Path(*normalized.parts)


class ScenarioManifestV2(CanonicalModel):
    schema_version: Literal[2]
    scenario_id: Identifier
    name: str = Field(min_length=1, description="Human-readable scenario name.")
    simulation: SimulationSettings
    community: CommunitySettings
    technical: TechnicalAssumptions
    pipelines: PipelineSettings
    resources: ScenarioResources


class CatalogEntry(CanonicalModel):
    id: Identifier
    name: str = Field(min_length=1, description="Human-readable display name.")


class ParticipantCategoryV2(CatalogEntry):
    code: Annotated[
        str,
        Field(
            min_length=1,
            max_length=1,
            pattern=r"^[A-Za-z0-9]$",
            description="Single-character runtime category code.",
        ),
    ]


class FundingSchemeV2(CatalogEntry):
    ownership: str = Field(
        min_length=1,
        description="Legacy ownership description retained for migration.",
    )
    title_holder_fraction: Fraction = 0
    community_members_fraction: Fraction = 0
    community_fraction: Fraction = 0
    esco: bool = False


class RepartitionSchemeV2(CatalogEntry):
    prosumers_fraction: Fraction = 0
    consumers_fraction: Fraction = 0
    members_fixed_fraction: Fraction = 0
    members_variable_fraction: Fraction = 0
    esco_fraction: Fraction = 0
    community_fraction: Fraction = 0
    social_fund_fraction: Fraction = 0
    surplus_members_fraction: Fraction = 0

    @model_validator(mode="after")
    def validate_complete_repartition(self) -> RepartitionSchemeV2:
        total = sum(
            (
                self.prosumers_fraction,
                self.consumers_fraction,
                self.members_fixed_fraction,
                self.members_variable_fraction,
                self.esco_fraction,
                self.community_fraction,
                self.social_fund_fraction,
                self.surplus_members_fraction,
            )
        )
        if not math.isclose(total, 1, abs_tol=1e-9):
            raise ValueError(f"repartition fractions must sum to 1; received {total:g}")
        return self


class CatalogsV2(CanonicalModel):
    schema_version: Literal[2]
    participant_categories: list[ParticipantCategoryV2] = Field(default_factory=list)
    locations: list[CatalogEntry] = Field(min_length=1)
    load_profiles: list[CatalogEntry] = Field(default_factory=list)
    tariffs: list[CatalogEntry] = Field(default_factory=list)
    funding_schemes: list[FundingSchemeV2] = Field(min_length=1)
    repartition_schemes: list[RepartitionSchemeV2] = Field(min_length=1)
    building_archetypes: list[CatalogEntry] = Field(default_factory=list)
    heat_pumps: list[CatalogEntry] = Field(default_factory=list)
    market_scenarios: list[CatalogEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def require_unique_catalog_ids(self) -> CatalogsV2:
        for field_name in (
            "participant_categories",
            "locations",
            "load_profiles",
            "tariffs",
            "funding_schemes",
            "repartition_schemes",
            "building_archetypes",
            "heat_pumps",
            "market_scenarios",
        ):
            _require_unique(getattr(self, field_name), "id", field_name)
        return self


class ParticipantV2(CanonicalModel):
    participant_id: Identifier
    name: str = Field(min_length=1, description="Human-readable participant name.")
    participant_type: Literal[
        "household",
        "business",
        "public_body",
        "religious_body",
        "condominium",
        "other",
    ]
    category_id: Identifier
    location_id: Identifier
    represented_count: int = Field(
        default=1,
        gt=0,
        description="Number of identical users represented by this row [count].",
    )
    active: bool = True
    power_range: str = Field(
        default="-",
        min_length=1,
        description="Legacy contractual-power range retained for runtime compatibility.",
    )
    dummy_user: bool = False
    condominium: bool = False


class MembershipV2(CanonicalModel):
    participant_id: Identifier
    community_id: Identifier
    entry_month: PositiveMonth
    exit_month: PositiveMonth | None = Field(
        default=None,
        description="Last membership month [month]; null means scenario end.",
    )

    @model_validator(mode="after")
    def validate_membership_period(self) -> MembershipV2:
        if self.exit_month is not None and self.exit_month < self.entry_month:
            raise ValueError("exit_month must be greater than or equal to entry_month")
        return self


class LoadAssignmentV2(CanonicalModel):
    participant_id: Identifier
    source_type: Literal["archetype", "external"]
    profile_id: Identifier
    supplier_id: Identifier
    tariff_id: Identifier
    annual_energy_kwh: float | None = Field(
        default=None,
        gt=0,
        description=(
            "Optional annual electricity demand [kWh/year]; null preserves the "
            "profile's native scaling."
        ),
    )
    random_variation_percent: float = Field(
        default=0,
        ge=0,
        description="Maximum stochastic load variation [%].",
    )
    demand_side_management: bool = False


class GenerationAssetV2(CanonicalModel):
    asset_id: Identifier
    owner_participant_id: Identifier
    technology: Literal["pv", "wind", "hydro", "cogeneration"]
    capacity_kw: float = Field(gt=0, description="Nominal electrical capacity [kW].")
    commissioning_month: PositiveMonth
    retirement_month: PositiveMonth | None = Field(
        default=None,
        description="Last operating month [month]; null means scenario end.",
    )
    new_plant: bool
    tilt_degrees: float | None = Field(
        default=None,
        ge=0,
        le=90,
        description="PV module tilt from horizontal [degrees]; null for non-PV assets.",
    )
    azimuth_degrees: float | None = Field(
        default=None,
        ge=0,
        le=360,
        description="PV azimuth [degrees]; null for non-PV assets.",
    )
    mounting: Literal["roof", "ground", "facade"] | None = Field(
        default=None,
        description="PV mounting type; null for non-PV assets.",
    )

    @model_validator(mode="after")
    def validate_technology_fields(self) -> GenerationAssetV2:
        pv_values = (self.tilt_degrees, self.azimuth_degrees, self.mounting)
        if self.technology == "pv" and any(value is None for value in pv_values):
            raise ValueError("PV assets require tilt_degrees, azimuth_degrees, and mounting")
        if self.technology != "pv" and any(value is not None for value in pv_values):
            raise ValueError("PV orientation and mounting must be null for non-PV assets")
        if (
            self.retirement_month is not None
            and self.retirement_month < self.commissioning_month
        ):
            raise ValueError(
                "retirement_month must be greater than or equal to commissioning_month"
            )
        return self


class StorageAssetV2(CanonicalModel):
    storage_id: Identifier
    owner_participant_id: Identifier
    capacity_kwh: float = Field(gt=0, description="Usable nameplate energy [kWh].")
    power_kw: float = Field(gt=0, description="Maximum charge/discharge power [kW].")
    depth_of_discharge_fraction: Annotated[
        float,
        Field(gt=0, le=1, description="Maximum depth of discharge [p.u.]."),
    ]
    round_trip_efficiency_fraction: Annotated[
        float,
        Field(gt=0, le=1, description="Round-trip efficiency [p.u.]."),
    ]
    commissioning_month: PositiveMonth
    retirement_month: PositiveMonth | None = Field(
        default=None,
        description="Last operating month [month]; null means scenario end.",
    )

    @model_validator(mode="after")
    def validate_storage_period(self) -> StorageAssetV2:
        if (
            self.retirement_month is not None
            and self.retirement_month < self.commissioning_month
        ):
            raise ValueError(
                "retirement_month must be greater than or equal to commissioning_month"
            )
        return self


class ThermalAssignmentV2(CanonicalModel):
    participant_id: Identifier
    building_archetype_id: Identifier
    heat_pump_id: Identifier
    hvac_type: Literal["autonomous", "centralized"]
    heating_comfort_celsius: float = Field(
        ge=5,
        le=35,
        description="Heating comfort threshold [degC].",
    )
    cooling_comfort_celsius: float = Field(
        ge=5,
        le=35,
        description="Cooling comfort threshold [degC].",
    )
    include_thermal_load: bool = True


class FinanceAssignmentV2(CanonicalModel):
    asset_id: Identifier
    funding_scheme_id: Identifier
    private_grant_fraction: Fraction = 0
    public_grant_fraction: Fraction = 0
    debt_fraction: Fraction = 0
    disbursement_month: PositiveMonth

    @model_validator(mode="after")
    def validate_funding_shares(self) -> FinanceAssignmentV2:
        total = (
            self.private_grant_fraction
            + self.public_grant_fraction
            + self.debt_fraction
        )
        if total > 1 + 1e-9:
            raise ValueError("funding fractions cannot sum to more than 1")
        return self


class FinanceAssumptionsV2(CanonicalModel):
    schema_version: Literal[2]
    market_scenario_id: Identifier
    incentives_repartition_scheme_id: Identifier
    operating_cost_repartition_scheme_id: Identifier
    surplus_repartition_scheme_id: Identifier
    discount_rate_fraction: Fraction
    inflation_rate_fraction: Fraction


class GridBusV2(CanonicalModel):
    bus_id: Identifier
    name: str = Field(min_length=1)
    nominal_voltage_kv: float = Field(gt=0, description="Nominal voltage [kV].")
    minimum_voltage_pu: float = Field(gt=0, description="Minimum voltage [p.u.].")
    maximum_voltage_pu: float = Field(gt=0, description="Maximum voltage [p.u.].")
    x_coordinate: float | None = Field(
        default=None,
        description="Optional plotting x-coordinate [arbitrary unit].",
    )
    y_coordinate: float | None = Field(
        default=None,
        description="Optional plotting y-coordinate [arbitrary unit].",
    )

    @model_validator(mode="after")
    def validate_voltage_limits(self) -> GridBusV2:
        if self.minimum_voltage_pu >= self.maximum_voltage_pu:
            raise ValueError("minimum_voltage_pu must be less than maximum_voltage_pu")
        return self


class GridLineV2(CanonicalModel):
    line_id: Identifier
    from_bus_id: Identifier
    to_bus_id: Identifier
    resistance_ohm: float = Field(ge=0, description="Series resistance [ohm].")
    reactance_ohm: float = Field(ge=0, description="Series reactance [ohm].")
    maximum_current_ka: float = Field(gt=0, description="Thermal current limit [kA].")

    @model_validator(mode="after")
    def reject_self_loop(self) -> GridLineV2:
        if self.from_bus_id == self.to_bus_id:
            raise ValueError("from_bus_id and to_bus_id must differ")
        return self


class GridTransformerV2(CanonicalModel):
    transformer_id: Identifier
    high_voltage_bus_id: Identifier
    low_voltage_bus_id: Identifier
    rated_power_mva: float = Field(gt=0, description="Rated apparent power [MVA].")
    short_circuit_voltage_percent: float = Field(
        gt=0,
        description="Short-circuit voltage [%].",
    )
    short_circuit_power_factor: Fraction
    iron_loss_kw: float = Field(ge=0, description="No-load iron loss [kW].")
    no_load_current_percent: float = Field(
        ge=0,
        description="No-load current [%].",
    )

    @model_validator(mode="after")
    def reject_same_transformer_bus(self) -> GridTransformerV2:
        if self.high_voltage_bus_id == self.low_voltage_bus_id:
            raise ValueError("high_voltage_bus_id and low_voltage_bus_id must differ")
        return self


class GridSwitchV2(CanonicalModel):
    switch_id: Identifier
    from_bus_id: Identifier
    to_bus_id: Identifier
    closed: bool

    @model_validator(mode="after")
    def reject_same_switch_bus(self) -> GridSwitchV2:
        if self.from_bus_id == self.to_bus_id:
            raise ValueError("from_bus_id and to_bus_id must differ")
        return self


class GridExternalSourceV2(CanonicalModel):
    source_id: Identifier
    bus_id: Identifier
    voltage_pu: float = Field(gt=0, description="External-grid voltage [p.u.].")
    maximum_short_circuit_power_mva: float = Field(
        gt=0,
        description="Maximum short-circuit power [MVA].",
    )
    minimum_short_circuit_power_mva: float = Field(
        gt=0,
        description="Minimum short-circuit power [MVA].",
    )

    @model_validator(mode="after")
    def validate_short_circuit_limits(self) -> GridExternalSourceV2:
        if (
            self.minimum_short_circuit_power_mva
            > self.maximum_short_circuit_power_mva
        ):
            raise ValueError(
                "minimum_short_circuit_power_mva cannot exceed "
                "maximum_short_circuit_power_mva"
            )
        return self


class GridConnectionV2(CanonicalModel):
    connection_id: Identifier
    target_type: Literal[
        "participant",
        "generation_asset",
        "storage_asset",
        "grid_load",
    ]
    target_id: Identifier
    bus_id: Identifier
    phase: Literal["single_phase", "three_phase"] | None = Field(
        default=None,
        description="Connection phase model; null for balanced-network inputs.",
    )
    nominal_voltage_kv: float | None = Field(
        default=None,
        gt=0,
        description="Optional connection voltage [kV]; null uses the bus voltage.",
    )


class GridLoadV2(CanonicalModel):
    grid_load_id: Identifier
    name: str = Field(min_length=1)
    pod_id: Identifier
    profile_type: Literal["consumer", "prosumer", "producer"]
    nominal_capacity_kw: float | None = Field(
        default=None,
        ge=0,
        description="Nominal connection capacity [kW].",
    )
    power_factor: float = Field(
        gt=0,
        le=1,
        description="Power factor [p.u.].",
    )
    embedded_generation_kw: float = Field(
        default=0,
        ge=0,
        description="Generation installed behind the connection [kW].",
    )
    active: bool = True


class CanonicalScenarioV2(CanonicalModel):
    manifest: ScenarioManifestV2
    catalogs: CatalogsV2
    participants: list[ParticipantV2]
    memberships: list[MembershipV2]
    load_assignments: list[LoadAssignmentV2]
    generation_assets: list[GenerationAssetV2]
    storage_assets: list[StorageAssetV2]
    thermal_assignments: list[ThermalAssignmentV2]
    finance_assignments: list[FinanceAssignmentV2]
    finance_assumptions: FinanceAssumptionsV2
    grid_buses: list[GridBusV2]
    grid_lines: list[GridLineV2]
    grid_transformers: list[GridTransformerV2]
    grid_switches: list[GridSwitchV2]
    grid_external_sources: list[GridExternalSourceV2]
    grid_loads: list[GridLoadV2]
    grid_connections: list[GridConnectionV2]

    @model_validator(mode="after")
    def validate_relationships(self) -> CanonicalScenarioV2:
        _require_unique(self.participants, "participant_id", "participants")
        _require_unique(self.generation_assets, "asset_id", "generation_assets")
        _require_unique(self.storage_assets, "storage_id", "storage_assets")
        _require_unique(self.grid_buses, "bus_id", "grid_buses")
        _require_unique(self.grid_lines, "line_id", "grid_lines")
        _require_unique(self.grid_transformers, "transformer_id", "grid_transformers")
        _require_unique(self.grid_switches, "switch_id", "grid_switches")
        _require_unique(
            self.grid_external_sources,
            "source_id",
            "grid_external_sources",
        )
        _require_unique(self.grid_loads, "grid_load_id", "grid_loads")
        _require_unique(self.grid_loads, "pod_id", "grid_loads")
        _require_unique(self.grid_connections, "connection_id", "grid_connections")
        _require_unique(self.memberships, "participant_id", "memberships")
        _require_unique(
            self.load_assignments,
            "participant_id",
            "load_assignments",
        )
        _require_unique(
            self.thermal_assignments,
            "participant_id",
            "thermal_assignments",
        )
        _require_unique(
            self.finance_assignments,
            "asset_id",
            "finance_assignments",
        )

        participants = {row.participant_id for row in self.participants}
        active_participants = {
            row.participant_id for row in self.participants if row.active
        }
        categories = _catalog_ids(self.catalogs.participant_categories)
        locations = _catalog_ids(self.catalogs.locations)
        profiles = _catalog_ids(self.catalogs.load_profiles)
        tariffs = _catalog_ids(self.catalogs.tariffs)
        funding_schemes = _catalog_ids(self.catalogs.funding_schemes)
        repartition_schemes = _catalog_ids(self.catalogs.repartition_schemes)
        buildings = _catalog_ids(self.catalogs.building_archetypes)
        heat_pumps = _catalog_ids(self.catalogs.heat_pumps)
        market_scenarios = _catalog_ids(self.catalogs.market_scenarios)

        _require_references(
            (row.category_id for row in self.participants),
            categories,
            "participants.category_id",
        )
        _require_references(
            (row.location_id for row in self.participants),
            locations,
            "participants.location_id",
        )
        if self.manifest.community.location_id not in locations:
            raise ValueError("community.location_id is not present in catalogs.locations")
        _require_references(
            (row.participant_id for row in self.memberships),
            participants,
            "memberships.participant_id",
        )
        invalid_communities = {
            row.community_id
            for row in self.memberships
            if row.community_id != self.manifest.community.community_id
        }
        if invalid_communities:
            raise ValueError(
                f"memberships.community_id contains unknown IDs: "
                f"{sorted(invalid_communities)}"
            )
        final_month = self.manifest.simulation.duration_years * 12
        lifecycle_months: list[int | None] = []
        lifecycle_months.extend(
            value
            for row in self.memberships
            for value in (row.entry_month, row.exit_month)
        )
        lifecycle_months.extend(
            value
            for row in self.generation_assets
            for value in (row.commissioning_month, row.retirement_month)
        )
        lifecycle_months.extend(
            value
            for row in self.storage_assets
            for value in (row.commissioning_month, row.retirement_month)
        )
        lifecycle_months.extend(
            row.disbursement_month for row in self.finance_assignments
        )
        out_of_range_months = sorted(
            {
                month
                for month in lifecycle_months
                if month is not None and month > final_month
            }
        )
        if out_of_range_months:
            raise ValueError(
                "lifecycle months exceed the scenario duration "
                f"({final_month} months): {out_of_range_months}"
            )
        _require_references(
            (row.participant_id for row in self.load_assignments),
            active_participants,
            "load_assignments.participant_id",
        )
        _require_references(
            (row.profile_id for row in self.load_assignments),
            profiles,
            "load_assignments.profile_id",
        )
        _require_references(
            (row.tariff_id for row in self.load_assignments),
            tariffs,
            "load_assignments.tariff_id",
        )
        _require_references(
            (row.owner_participant_id for row in self.generation_assets),
            active_participants,
            "generation_assets.owner_participant_id",
        )
        _require_references(
            (row.owner_participant_id for row in self.storage_assets),
            active_participants,
            "storage_assets.owner_participant_id",
        )
        _require_references(
            (row.participant_id for row in self.thermal_assignments),
            active_participants,
            "thermal_assignments.participant_id",
        )
        _require_references(
            (row.building_archetype_id for row in self.thermal_assignments),
            buildings,
            "thermal_assignments.building_archetype_id",
        )
        _require_references(
            (row.heat_pump_id for row in self.thermal_assignments),
            heat_pumps,
            "thermal_assignments.heat_pump_id",
        )

        asset_ids = {
            *(row.asset_id for row in self.generation_assets),
            *(row.storage_id for row in self.storage_assets),
        }
        _require_references(
            (row.asset_id for row in self.finance_assignments),
            asset_ids,
            "finance_assignments.asset_id",
        )
        _require_references(
            (row.funding_scheme_id for row in self.finance_assignments),
            funding_schemes,
            "finance_assignments.funding_scheme_id",
        )
        if self.finance_assumptions.market_scenario_id not in market_scenarios:
            raise ValueError(
                "finance_assumptions.market_scenario_id is not present in "
                "catalogs.market_scenarios"
            )
        _require_references(
            (
                self.finance_assumptions.incentives_repartition_scheme_id,
                self.finance_assumptions.operating_cost_repartition_scheme_id,
                self.finance_assumptions.surplus_repartition_scheme_id,
            ),
            repartition_schemes,
            "finance_assumptions repartition scheme IDs",
        )

        buses = {row.bus_id for row in self.grid_buses}
        _require_references(
            (
                bus_id
                for row in self.grid_lines
                for bus_id in (row.from_bus_id, row.to_bus_id)
            ),
            buses,
            "grid_lines bus IDs",
        )
        _require_references(
            (
                bus_id
                for row in self.grid_transformers
                for bus_id in (row.high_voltage_bus_id, row.low_voltage_bus_id)
            ),
            buses,
            "grid_transformers bus IDs",
        )
        _require_references(
            (
                bus_id
                for row in self.grid_switches
                for bus_id in (row.from_bus_id, row.to_bus_id)
            ),
            buses,
            "grid_switches bus IDs",
        )
        _require_references(
            (row.bus_id for row in self.grid_external_sources),
            buses,
            "grid_external_sources.bus_id",
        )
        if len(self.grid_external_sources) != 1:
            raise ValueError("grid requires exactly one external source/slack")
        _require_references(
            (row.bus_id for row in self.grid_connections),
            buses,
            "grid_connections.bus_id",
        )
        targets = {
            "participant": participants,
            "generation_asset": {
                row.asset_id for row in self.generation_assets
            },
            "storage_asset": {row.storage_id for row in self.storage_assets},
            "grid_load": {row.grid_load_id for row in self.grid_loads},
        }
        invalid_targets = sorted(
            f"{row.target_type}:{row.target_id}"
            for row in self.grid_connections
            if row.target_id not in targets[row.target_type]
        )
        if invalid_targets:
            raise ValueError(
                f"grid_connections contains unknown targets: {invalid_targets}"
            )
        connection_targets = [
            (row.target_type, row.target_id) for row in self.grid_connections
        ]
        duplicates = sorted(
            {
                f"{target_type}:{target_id}"
                for target_type, target_id in connection_targets
                if connection_targets.count((target_type, target_id)) > 1
            }
        )
        if duplicates:
            raise ValueError(
                "grid targets must have exactly one connection; duplicate "
                f"targets: {duplicates}"
            )
        connected_loads = {
            row.target_id
            for row in self.grid_connections
            if row.target_type == "grid_load"
        }
        active_loads = {
            row.grid_load_id for row in self.grid_loads if row.active
        }
        if connected_loads != active_loads:
            missing = sorted(active_loads - connected_loads)
            inactive = sorted(connected_loads - active_loads)
            raise ValueError(
                "active grid loads must have exactly one connection; "
                f"missing={missing}, inactive_connected={inactive}"
            )
        _validate_connected_grid(
            buses,
            self.grid_lines,
            self.grid_transformers,
            self.grid_switches,
            self.grid_external_sources[0].bus_id,
        )
        return self


def _validate_connected_grid(
    buses: set[str],
    lines: Sequence[GridLineV2],
    transformers: Sequence[GridTransformerV2],
    switches: Sequence[GridSwitchV2],
    slack_bus_id: str,
) -> None:
    adjacency = {bus_id: set() for bus_id in buses}
    edges = [
        *((row.from_bus_id, row.to_bus_id) for row in lines),
        *(
            (row.high_voltage_bus_id, row.low_voltage_bus_id)
            for row in transformers
        ),
        *(
            (row.from_bus_id, row.to_bus_id)
            for row in switches
            if row.closed
        ),
    ]
    for first, second in edges:
        adjacency[first].add(second)
        adjacency[second].add(first)
    reached: set[str] = set()
    pending = [slack_bus_id]
    while pending:
        bus_id = pending.pop()
        if bus_id in reached:
            continue
        reached.add(bus_id)
        pending.extend(adjacency[bus_id] - reached)
    disconnected = sorted(buses - reached)
    if disconnected:
        raise ValueError(
            f"grid topology contains buses disconnected from the slack: {disconnected}"
        )


CSV_MODELS: dict[str, type[CanonicalModel]] = {
    "participants": ParticipantV2,
    "memberships": MembershipV2,
    "load_assignments": LoadAssignmentV2,
    "generation_assets": GenerationAssetV2,
    "storage_assets": StorageAssetV2,
    "thermal_assignments": ThermalAssignmentV2,
    "finance_assignments": FinanceAssignmentV2,
    "grid_buses": GridBusV2,
    "grid_lines": GridLineV2,
    "grid_transformers": GridTransformerV2,
    "grid_switches": GridSwitchV2,
    "grid_external_sources": GridExternalSourceV2,
    "grid_loads": GridLoadV2,
    "grid_connections": GridConnectionV2,
}

SCHEMA_MODELS: dict[str, type[BaseModel]] = {
    "scenario-v2.schema.json": ScenarioManifestV2,
    "catalogs-v2.schema.json": CatalogsV2,
    "finance-assumptions-v2.schema.json": FinanceAssumptionsV2,
    **{
        f"{name.replace('_', '-')}-v2.schema.json": model
        for name, model in CSV_MODELS.items()
    },
}


def load_canonical_scenario_v2(scenario_root: Path) -> CanonicalScenarioV2:
    manifest = ScenarioManifestV2.model_validate(
        _read_yaml_mapping(scenario_root / "scenario.yml")
    )
    resources = manifest.resources
    values: dict[str, Any] = {"manifest": manifest}
    values["catalogs"] = CatalogsV2.model_validate(
        _read_yaml_mapping(_resource_path(scenario_root, resources.catalogs))
    )
    values["finance_assumptions"] = FinanceAssumptionsV2.model_validate(
        _read_yaml_mapping(
            _resource_path(scenario_root, resources.finance_assumptions)
        )
    )
    for name, model in CSV_MODELS.items():
        path = _resource_path(scenario_root, getattr(resources, name))
        values[name] = _read_csv_models(path, model)
    return CanonicalScenarioV2.model_validate(values)


ModelT = TypeVar("ModelT", bound=BaseModel)


def _read_csv_models(path: Path, model: type[ModelT]) -> list[ModelT]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = [
            {
                key: None if value == "" else value
                for key, value in row.items()
            }
            for row in csv.DictReader(stream)
        ]
    return TypeAdapter(list[model]).validate_python(rows)


def _read_yaml_mapping(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        value = yaml.safe_load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a YAML mapping in {path}")
    return value


def _resource_path(root: Path, relative: Path) -> Path:
    path = (root / relative).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as error:
        raise ValueError(f"Resource escapes scenario root: {relative}") from error
    return path


def _catalog_ids(values: list[CatalogEntry]) -> set[str]:
    return {entry.id for entry in values}


def _require_unique(values: list[Any], attribute: str, location: str) -> None:
    identifiers = [getattr(value, attribute) for value in values]
    duplicates = sorted(
        identifier
        for identifier in set(identifiers)
        if identifiers.count(identifier) > 1
    )
    if duplicates:
        raise ValueError(f"{location}.{attribute} contains duplicates: {duplicates}")


def _require_references(
    values: Any,
    accepted: set[str],
    location: str,
) -> None:
    unknown = sorted(set(values).difference(accepted))
    if unknown:
        raise ValueError(f"{location} contains unknown IDs: {unknown}")
