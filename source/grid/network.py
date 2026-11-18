from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import math
import pandas as pd
import pandapower as pp


@dataclass(frozen=True, slots=True)
class NetworkInputs:
    buses: pd.DataFrame
    external_grid: pd.DataFrame
    transformers: pd.DataFrame
    lines: pd.DataFrame
    switches: pd.DataFrame
    loads: pd.DataFrame
    generators: pd.DataFrame
    storage: pd.DataFrame


_REQUIRED_COLUMNS = {
    "buses": {"name", "base kv", "vmin", "vmax", "x", "y"},
    "external_grid": {
        "name",
        "bus",
        "voltage",
        "s_sc_max_mva",
        "s_sc_min_mva",
    },
    "transformers": {
        "name",
        "name from",
        "name to",
        "Snom [MVA]",
        "short circuit [%]",
        "short circuit power factor",
        "pfe_kw",
        "i0_percent",
    },
    "lines": {"name", "name from", "name to", "r [ohm]", "x [ohm]", "rate [kA]"},
    "switches": {"name", "bus name", "element", "stato", "et"},
    "loads": {"name", "bus name", "p_mw", "power factor", "id_pod", "type"},
    "generators": {"name", "bus name", "p_mw", "power factor"},
}


def validate_network_inputs(
    inputs: NetworkInputs,
    *,
    source: str = "grid network inputs",
) -> None:
    """Validate calculation-facing grid tables before network construction."""
    tables = {
        "buses": inputs.buses,
        "external_grid": inputs.external_grid,
        "transformers": inputs.transformers,
        "lines": inputs.lines,
        "switches": inputs.switches,
        "loads": inputs.loads,
        "generators": inputs.generators,
    }
    for field, table in list(tables.items()):
        if not isinstance(table, pd.DataFrame):
            raise ValueError(f"{source}.{field} must be a pandas DataFrame")
        if table.empty and not table.columns.intersection(
            _REQUIRED_COLUMNS[field]
        ).any():
            tables[field] = pd.DataFrame(
                columns=sorted(_REQUIRED_COLUMNS[field])
            )
    for field, table in tables.items():
        if not isinstance(table, pd.DataFrame):
            raise ValueError(f"{source}.{field} must be a pandas DataFrame")
        missing = _REQUIRED_COLUMNS[field].difference(table.columns)
        if missing:
            raise ValueError(
                f"{source}.{field} is missing required columns: "
                f"{sorted(missing)}"
            )
        _validate_unique_names(table, field, source)

    buses = tables["buses"]
    external_grid = tables["external_grid"]
    transformers = tables["transformers"]
    lines = tables["lines"]
    switches = tables["switches"]
    loads = tables["loads"]
    generators = tables["generators"]
    bus_names = set(buses["name"])
    if not bus_names:
        raise ValueError(f"{source}.buses must contain at least one bus")
    _validate_numeric(
        buses,
        "base kv",
        field="buses",
        source=source,
        strictly_positive=True,
    )
    _validate_numeric(
        buses,
        "vmin",
        field="buses",
        source=source,
        strictly_positive=True,
    )
    _validate_numeric(
        buses,
        "vmax",
        field="buses",
        source=source,
        strictly_positive=True,
    )
    if (buses["vmin"] >= buses["vmax"]).any():
        raise ValueError(f"{source}.buses requires vmin < vmax for every bus")

    _validate_bus_reference(external_grid, "bus", bus_names, "external_grid", source)
    if external_grid.empty:
        raise ValueError(f"{source}.external_grid must contain at least one source")
    for column in ("voltage", "s_sc_max_mva", "s_sc_min_mva"):
        _validate_numeric(
            external_grid,
            column,
            field="external_grid",
            source=source,
            strictly_positive=True,
        )
    if (
        external_grid["s_sc_min_mva"]
        > external_grid["s_sc_max_mva"]
    ).any():
        raise ValueError(
            f"{source}.external_grid requires s_sc_min_mva <= s_sc_max_mva"
        )

    _validate_connections(
        transformers,
        "name from",
        "name to",
        bus_names,
        "transformers",
        source,
    )
    _validate_numeric(
        transformers,
        "Snom [MVA]",
        field="transformers",
        source=source,
        strictly_positive=True,
    )
    _validate_numeric(
        transformers,
        "short circuit [%]",
        field="transformers",
        source=source,
        strictly_positive=True,
    )
    _validate_numeric(
        transformers,
        "short circuit power factor",
        field="transformers",
        source=source,
        minimum=0,
        maximum=1,
        strictly_positive=True,
    )
    for column in ("pfe_kw", "i0_percent"):
        _validate_numeric(
            transformers,
            column,
            field="transformers",
            source=source,
            minimum=0,
        )

    _validate_connections(
        lines,
        "name from",
        "name to",
        bus_names,
        "lines",
        source,
    )
    for column in ("r [ohm]", "x [ohm]"):
        _validate_numeric(
            lines,
            column,
            field="lines",
            source=source,
            minimum=0,
        )
    _validate_numeric(
        lines,
        "rate [kA]",
        field="lines",
        source=source,
        strictly_positive=True,
    )

    _validate_connections(
        switches,
        "bus name",
        "element",
        bus_names,
        "switches",
        source,
    )
    if not switches.empty and not switches["et"].eq("b").all():
        raise ValueError(f"{source}.switches only supports bus switches (et='b')")
    if not switches.empty and not switches["stato"].map(
        lambda value: isinstance(value, bool)
    ).all():
        raise ValueError(f"{source}.switches.stato must contain only boolean values")

    _validate_bus_reference(loads, "bus name", bus_names, "loads", source)
    _validate_power_factors(loads, source)
    _validate_numeric(
        loads,
        "p_mw",
        field="loads",
        source=source,
        allow_nan=True,
    )
    _validate_bus_reference(
        generators,
        "bus name",
        bus_names,
        "generators",
        source,
    )
    _validate_numeric(
        generators,
        "p_mw",
        field="generators",
        source=source,
        strictly_positive=True,
    )
    _validate_power_factors(generators, source)
    _validate_unique_values(loads, "id_pod", "loads", source)


def _validate_unique_names(
    table: pd.DataFrame,
    field: str,
    source: str,
) -> None:
    names = table["name"]
    if names.isna().any() or names.astype(str).str.strip().eq("").any():
        raise ValueError(f"{source}.{field}.name must contain non-empty values")
    duplicates = sorted(names[names.duplicated()].astype(str).unique())
    if duplicates:
        raise ValueError(f"{source}.{field} contains duplicate IDs: {duplicates}")


def _validate_unique_values(
    table: pd.DataFrame,
    column: str,
    field: str,
    source: str,
) -> None:
    values = table[column].dropna()
    duplicates = sorted(values[values.duplicated()].astype(str).unique())
    if duplicates:
        raise ValueError(
            f"{source}.{field}.{column} contains duplicate IDs: {duplicates}"
        )


def _validate_bus_reference(
    table: pd.DataFrame,
    column: str,
    bus_names: set[object],
    field: str,
    source: str,
) -> None:
    missing = sorted(set(table[column].dropna()).difference(bus_names))
    if table[column].isna().any() or missing:
        details = f"; unknown={missing}" if missing else ""
        raise ValueError(
            f"{source}.{field}.{column} contains invalid bus references{details}"
        )


def _validate_connections(
    table: pd.DataFrame,
    from_column: str,
    to_column: str,
    bus_names: set[object],
    field: str,
    source: str,
) -> None:
    _validate_bus_reference(table, from_column, bus_names, field, source)
    _validate_bus_reference(table, to_column, bus_names, field, source)
    if (table[from_column] == table[to_column]).any():
        raise ValueError(
            f"{source}.{field} connections must reference two different buses"
        )


def _validate_numeric(
    table: pd.DataFrame,
    column: str,
    *,
    field: str,
    source: str,
    minimum: float | None = None,
    maximum: float | None = None,
    strictly_positive: bool = False,
    allow_nan: bool = False,
) -> None:
    values = pd.to_numeric(table[column], errors="coerce")
    invalid = table[column].notna() & values.isna()
    invalid |= values.notna() & ~values.map(math.isfinite)
    if not allow_nan:
        invalid |= values.isna()
    if minimum is not None:
        invalid |= values.notna() & (values < minimum)
    if maximum is not None:
        invalid |= values.notna() & (values > maximum)
    if strictly_positive:
        invalid |= values.notna() & (values <= 0)
    if invalid.any():
        rows = list(table.index[invalid][:5])
        raise ValueError(
            f"{source}.{field}.{column} contains invalid numeric values "
            f"at rows {rows}"
        )


def _validate_power_factors(table: pd.DataFrame, source: str) -> None:
    values = table["power factor"].replace("-", 1)
    numeric = pd.to_numeric(values, errors="coerce")
    invalid = (
        numeric.isna()
        | ~numeric.map(math.isfinite)
        | (numeric <= 0)
        | (numeric > 1)
    )
    if invalid.any():
        rows = list(table.index[invalid][:5])
        raise ValueError(
            f"{source} power factor must be in the interval (0, 1] "
            f"at rows {rows}"
        )


def create_network(
    name: str,
    f_hz: float,
    inputs: NetworkInputs,
    flag_gen: bool = False,
):
    validate_network_inputs(inputs)

    # initializing distribution network
    network = pp.create_empty_network(name, f_hz)

    create_buses(network, inputs.buses)

    create_ext_grid(network, inputs.external_grid)

    create_trafos(network, inputs.transformers)

    create_lines(network, inputs.lines)

    create_switch(network, inputs.switches)

    create_loads(network, inputs.loads)

    if flag_gen:
        create_static_gens(network, inputs.generators)

    print("\nAll components created!\n")

    return network


def create_buses(network, bus_data: pd.DataFrame):

  # drop all previous elements
  network.bus.drop(network.bus.index, inplace=True)

  #adding bus to the network
  for k in range(len(bus_data)):

      if math.isnan(bus_data["x"][k]) and math.isnan(bus_data["y"][k]):
        geodata = None
      else:
        long = bus_data["y"][k]
        lat = bus_data["x"][k]
        geodata = (long, lat)

      pp.create_bus(net = network,
                    name = bus_data["name"][k],
                    vn_kv = bus_data["base kv"][k],

                    geodata = geodata,

                    min_vm_pu = bus_data["vmin"][k],
                    max_vm_pu = bus_data["vmax"][k],
                    )


def create_ext_grid(network, ext_grd_data: pd.DataFrame):

    # drop all previous elements
    network.ext_grid.drop(network.ext_grid.index, inplace=True)

    #adding external grid to the network
    for k in range(len(ext_grd_data)):

        pp.create_ext_grid(net = network,
                            name = ext_grd_data["name"][k],
                            bus = network.bus[network.bus["name"]==ext_grd_data["bus"][k]].index[0],
                            )


def create_trafos(network, transf_data: pd.DataFrame):

    # drop all previous elements
    network.trafo.drop(network.trafo.index, inplace=True)

    #adding transformer to network
    for k in range(len(transf_data)):

        FromBus = network.bus[
            network.bus["name"]==transf_data["name from"][k]
            ].index[0]

        ToBus = network.bus[
            network.bus["name"]==transf_data["name to"][k]
            ].index[0]

        pp.create_transformer_from_parameters(net = network,
                                            name = transf_data["name"][k],
                                            hv_bus = FromBus,
                                            lv_bus = ToBus,
                                            sn_mva = transf_data["Snom [MVA]"][k],
                                            max_loading_percent = 100.0,
                                            vn_hv_kv = network.bus["vn_kv"][FromBus],
                                            vn_lv_kv = network.bus["vn_kv"][ToBus],
                                            vk_percent = transf_data["short circuit [%]"][k],
                                            vkr_percent = transf_data["short circuit [%]"][k] * transf_data["short circuit power factor"][k],
                                            pfe_kw = transf_data["pfe_kw"][k],
                                            i0_percent = transf_data["i0_percent"][k],
                                            tap_side = "lv",
                                            )


def create_lines(network, line_data: pd.DataFrame):

    # drop all previous elements
    network.line.drop(network.line.index, inplace=True)

    # adding lines to the network
    for k in range(len(line_data)):

        if line_data["r [ohm]"][k] == 0 and line_data["x [ohm]"][k] == 0:
            continue

        # indexes of the buses to which the line is connected
        From_Bus = network.bus[
            network.bus["name"]==line_data["name from"][k]
            ].index[0]
        To_Bus = network.bus[
            network.bus["name"]==line_data["name to"][k]
            ].index[0]

        # creating lines in the network using the data read from excel
        pp.create_line_from_parameters(net = network, # distribution network object
                                    name = line_data["name"][k], # name of the line

                                    from_bus = From_Bus, # ID of the bus on one side which the line will be connected with
                                    to_bus = To_Bus, # ID of the bus on the other side which the line will be connected with

                                    length_km = 1.0, # length of the line in km (this need to be change in future!)

                                    r_ohm_per_km = line_data["r [ohm]"][k], # line resistance in ohm per km
                                    x_ohm_per_km = line_data["x [ohm]"][k], # line reactance in ohm per km

                                    c_nf_per_km = 0.0, # line capacitance in nano Farad per km

                                    max_i_ka = line_data["rate [kA]"][k],

                                    max_loading_percent = 60

                                    )


def create_switch(network, switch_data: pd.DataFrame):

    # drop all previous elements
    network.switch.drop(network.switch.index, inplace=True)

    for k in range(len(switch_data)):

        Bus = network.bus[
            network.bus["name"]==switch_data["bus name"][k]
            ].index[0]

        element = network.bus[
                network.bus["name"]==switch_data["element"][k]
                ].index[0]

        pp.create_switch(net = network,
                        name = switch_data["name"][k],
                        bus = Bus,
                        element = element,
                        et = 'b',
                        closed = switch_data["stato"][k],
                        )


def create_loads(network, load_data: pd.DataFrame):

    # drop all previous elements
    network.load.drop(network.load.index, inplace=True)

    # adding loads to the network
    for k in range(len(load_data)):

        Bus = network.bus[
            network.bus["name"]==load_data["bus name"][k]
            ].index[0]

        power_factor = load_data["power factor"][k]

        if power_factor == "-":
            power_factor = 1

        pp.create_load(net = network,
                        name = load_data["name"][k],
                        bus = Bus,
                        p_mw = load_data["p_mw"][k],
                        q_mvar = load_data["p_mw"][k] * math.tan (math.acos(power_factor)),
                        )


def create_static_gens(network, gen_data: pd.DataFrame):

    # drop all previous elements
    network.gen.drop(network.gen.index, inplace=True)

    # adding gens to the network
    for k in range(len(gen_data)):

        Bus = network.bus[
            network.bus["name"]==gen_data["bus name"][k]
            ].index[0]

        pp.create_sgen(network,
                    Bus,
                    p_mw = gen_data["p_mw"][k],
                    name = gen_data["name"][k],
                    )
