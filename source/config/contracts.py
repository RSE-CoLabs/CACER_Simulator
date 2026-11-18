from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Literal, Mapping

import pandas as pd
from pandas.api.types import is_scalar
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


INPUT_SCHEMA_VERSION = 1


class CentralConfig(BaseModel):
    """Versioned, path-preserving contract for shared simulation settings."""

    model_config = ConfigDict(extra="allow")

    schema_version: Literal[1] = Field(
        ...,
        description="Input contract version for migration and compatibility checks.",
    )
    start_date: date = Field(..., description="First simulated day [ISO date].")
    project_lifetime_yrs: int = Field(
        ...,
        gt=0,
        description="Simulation horizon [years].",
    )
    type_of_cacer: Literal["CER", "AUC", "AID", "NO_CACER"] = Field(
        ...,
        description="Energy-sharing configuration type.",
    )
    delta_t: Literal["15Min", "1H"] = Field(
        ...,
        description="Simulation time-step duration.",
    )
    provincia_it: str = Field(
        ...,
        min_length=1,
        description="Italian province used for tariffs and weather lookup.",
    )
    rand_factor: float = Field(
        ...,
        ge=0,
        description="Random variation applied to participating loads [%].",
    )
    rand_factor_noCER: float = Field(
        ...,
        ge=0,
        description="Random variation applied to non-participating loads [%].",
    )
    perdite_MT: float = Field(
        ...,
        ge=0,
        le=1,
        description="Medium-voltage network loss factor [p.u.].",
    )
    perdite_BT: float = Field(
        ...,
        ge=0,
        le=1,
        description="Low-voltage network loss factor [p.u.].",
    )
    TRASe: float = Field(
        ...,
        ge=0,
        description="Transmission tariff component [EUR/MWh].",
    )
    BTAU: float = Field(
        ...,
        ge=0,
        description="Avoided low-voltage distribution component [EUR/MWh].",
    )
    Cpr_bt: float = Field(
        ...,
        ge=0,
        description="Low-voltage avoided-grid coefficient [EUR/kWh].",
    )
    Cpr_mt: float = Field(
        ...,
        ge=0,
        description="Medium-voltage avoided-grid coefficient [EUR/kWh].",
    )
    dod: float = Field(
        ...,
        gt=0,
        le=1,
        description="Battery depth of discharge [p.u.].",
    )
    round_trip_efficiency: float = Field(
        ...,
        gt=0,
        le=1,
        description="Battery round-trip efficiency [p.u.].",
    )
    pv_derating_factor: float = Field(
        ...,
        ge=0,
        le=1,
        description="Annual photovoltaic derating factor [p.u.].",
    )
    battery_derating_factor: float = Field(
        ...,
        ge=0,
        description="Battery capacity loss per complete cycle [p.u./cycle].",
    )
    market_scenario: str = Field(
        ...,
        min_length=1,
        description="Market scenario identifier.",
    )
    load_emulator_version: Literal[
        "version_1",
        "emulator_v1",
        "v1",
        "generated",
        "external",
    ] = Field(..., description="Default load-pipeline mode.")
    category_id: dict[str, str] = Field(
        ...,
        min_length=1,
        description="Participant category to one-character ID mapping.",
    )
    filename_users_CACER_xls: Path
    filename_giorni_tipo: Path
    filename_comuni_italiani: Path
    building_properties_folder: Path
    hp_properties_folder: Path

    @field_validator("load_emulator_version", mode="before")
    @classmethod
    def reject_embedded_v2(cls, value: Any) -> Any:
        if str(value).strip().lower() in {
            "version_2",
            "v2",
            "emulator_v2",
        }:
            raise ValueError(
                "Load emulator v2 is no longer embedded in CACER. "
                "Generate the load profile externally and configure CACER "
                "with load mode 'external'."
            )
        return value

    @field_validator("category_id")
    @classmethod
    def validate_category_ids(cls, value: dict[str, str]) -> dict[str, str]:
        invalid = {
            name: code
            for name, code in value.items()
            if not name.strip() or len(code) != 1
        }
        if invalid:
            raise ValueError(
                "category names must be non-empty and IDs must be one character: "
                f"{invalid}"
            )
        if len(set(value.values())) != len(value):
            raise ValueError("category IDs must be unique")
        return value


class ParticipantRow(BaseModel):
    """Typed source row before configuration normalization."""

    model_config = ConfigDict(extra="allow")

    number_type_id: int | None = None
    flag: bool = False
    user_type: str | None = None
    num: int | None = Field(None, ge=0, description="Users represented by this row [count].")
    stakeholder: str | None = None
    type: str | None = None
    consuming: bool | None = None
    producing: bool | None = None
    category: str | None = None
    power_range: str | None = None
    supplier: str | None = None
    tariff: str | None = None
    load_profile_id: str | None = None
    flag_DSM: bool = False
    pv: float | None = Field(None, ge=0, description="Installed PV capacity [kWp].")
    tilt_angle: float | None = Field(
        None,
        ge=0,
        le=90,
        description="PV module tilt from horizontal [degrees].",
    )
    azimuth: float | None = Field(
        None,
        ge=0,
        le=360,
        description="PV azimuth [degrees].",
    )
    pv_mounting: str | None = None
    wind: float | None = Field(None, ge=0, description="Installed wind capacity [kW].")
    battery: float | None = Field(None, ge=0, description="Battery capacity [kWh].")
    new_plant: bool = False
    voltage: str | None = None
    mv_cabinet: bool = False
    building_archetype: str | None = None
    hvac_type: Literal["autonomous", "centralized"] | None = None
    th_comfort_heating: float | None = Field(
        None,
        ge=5,
        le=35,
        description="Heating comfort threshold [degC].",
    )
    th_comfort_cooling: float | None = Field(
        None,
        ge=5,
        le=35,
        description="Cooling comfort threshold [degC].",
    )
    heat_load: bool | None = None
    error: int | None = None
    flag_cacer: bool = False
    denomination: str | None = None
    funding_scheme: str | None = None
    dummy_user: bool = False
    condominium: bool = False
    grant_private: float | None = Field(None, ge=0, description="Private grant share [p.u.].")
    grant_pnrr: float | None = Field(None, ge=0, description="PNRR grant share [p.u.].")
    debt: float | None = Field(None, ge=0, description="Debt financing share [p.u.].")
    disbursement_month: int | None = Field(None, ge=1, description="Funding month [month].")
    commissioning_month: int | None = Field(None, ge=1, description="Plant start [month].")
    entry_month: int | None = Field(None, ge=1, description="Membership start [month].")
    exit_month: int | Literal["end"] | None = Field(
        None,
        description="Membership end month or 'end'.",
    )
    CP: str | None = None
    location: str | None = None

    @model_validator(mode="before")
    @classmethod
    def replace_missing_cells(cls, value: Any) -> Any:
        if not isinstance(value, Mapping):
            return value
        normalized = {
            key: None if _is_missing(cell) else cell
            for key, cell in value.items()
        }
        for key in (
            "flag",
            "flag_DSM",
            "new_plant",
            "mv_cabinet",
            "flag_cacer",
            "dummy_user",
            "condominium",
        ):
            if normalized.get(key) is None:
                normalized[key] = False
        return normalized

    @model_validator(mode="after")
    def validate_active_row(self) -> ParticipantRow:
        if not self.flag:
            return self
        required = {
            "user_type": self.user_type,
            "num": self.num,
            "category": self.category,
            "entry_month": self.entry_month,
            "exit_month": self.exit_month,
            "location": self.location,
        }
        missing = sorted(name for name, value in required.items() if value is None)
        if missing:
            raise ValueError(f"active participant row misses fields: {missing}")
        if self.num == 0:
            raise ValueError("active participant num must be greater than zero")
        if (self.building_archetype is None) != (self.hvac_type is None):
            raise ValueError(
                "building_archetype and hvac_type must be provided together"
            )
        return self


@dataclass(frozen=True, slots=True)
class SheetContract:
    required_columns: frozenset[str] = field(default_factory=frozenset)
    index_column: str | None = None


@dataclass(frozen=True, slots=True)
class WorkbookContract:
    contract_id: str
    schema_version: int
    sheets: Mapping[str, SheetContract]
    require_nonempty: bool = False
    allow_additional_sheets: bool = True


PARTICIPANT_WORKBOOK = WorkbookContract(
    "participants",
    1,
    {
        "Utenti": SheetContract(
            frozenset(ParticipantRow.model_fields),
        ),
    },
)

LOAD_V1_PROFILE_WORKBOOK = WorkbookContract(
    "load-emulator-v1-profiles",
    1,
    {
        "load_profile": SheetContract(
            frozenset(
                {
                    "timestep",
                    "electricity_mains",
                    "fridge",
                    "washing_machine",
                    "dish_washer",
                    "microwaves",
                    "tv",
                    "oven",
                }
            )
        )
    },
)

LOAD_V1_PROBABILITY_WORKBOOK = WorkbookContract(
    "load-emulator-v1-probabilities",
    1,
    {
        "daily_usage_probability": SheetContract(frozenset({"time"})),
        "daily_usage_probability_DSM": SheetContract(frozenset({"time"})),
        "num_of_uses": SheetContract(frozenset({"# of uses"})),
        "week_usage_probability": SheetContract(
            frozenset({"appliance", "Working_day", "Saturday", "Sunday"})
        ),
    },
)

FINANCE_WORKBOOK = WorkbookContract(
    "finance-assumptions",
    1,
    {
        "Scenario": SheetContract(frozenset({"General inputs", "Value"})),
        "Funding scheme": SheetContract(
            frozenset(
                {
                    "Financing scheme",
                    "Ownership",
                    "Titolare POD",
                    "CACER members",
                    "CACER",
                    "ESCo_flag",
                }
            )
        ),
        "CAPEX": SheetContract(frozenset({"ITEM", "Unit", "pv", "battery"})),
        "OPEX": SheetContract(
            frozenset(
                {
                    "opex_plant_table",
                    "opex_CACER_table",
                    "opex_user_table",
                }
            )
        ),
        "ESCo": SheetContract(frozenset({"ITEM", "Unit", "Value"})),
        "Taxes": SheetContract(frozenset({"Denomination", "Item", "Value"})),
        "Surplus": SheetContract(frozenset({"Surplus Repartition Scheme"})),
        "Repartition": SheetContract(frozenset({"Repartition scheme"})),
        "Inflation": SheetContract(frozenset({"Year", "inflation_rate_pa"})),
    },
)

GRID_WORKBOOK = WorkbookContract(
    "grid-network",
    1,
    {
        "bus": SheetContract(
            frozenset({"name", "base kv", "vmax", "vmin", "x", "y"})
        ),
        "ext_grid": SheetContract(frozenset({"name", "bus"})),
        "branch(trafo)": SheetContract(
            frozenset(
                {
                    "name",
                    "name from",
                    "name to",
                    "short circuit [%]",
                    "short circuit power factor",
                    "Snom [MVA]",
                    "pfe_kw",
                    "i0_percent",
                }
            )
        ),
        "branch(line)": SheetContract(
            frozenset(
                {"name", "name from", "name to", "r [ohm]", "x [ohm]", "rate [kA]"}
            )
        ),
        "switch": SheetContract(
            frozenset({"name", "bus name", "element", "et", "stato"})
        ),
        "load": SheetContract(
            frozenset(
                {"name", "bus name", "p_mw", "power factor", "id_pod", "type"}
            )
        ),
    },
)


WORKBOOK_CONTRACTS = {
    contract.contract_id: contract
    for contract in (
        PARTICIPANT_WORKBOOK,
        LOAD_V1_PROFILE_WORKBOOK,
        LOAD_V1_PROBABILITY_WORKBOOK,
        FINANCE_WORKBOOK,
        GRID_WORKBOOK,
    )
}


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        result = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return bool(result) if is_scalar(result) else False
