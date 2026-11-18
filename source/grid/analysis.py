from __future__ import annotations

import pandas as pd


def result_analysis(network):
    loads = network.res_bus["p_mw"]
    peak_bus = network.bus.loc[loads.idxmax(), "name"]
    peak_load = loads.max()
    print("Peak load:", round(peak_load * 1000, 2), "kW at", peak_bus)

    peak_voltage = network.res_bus.loc[loads.idxmax(), "vm_pu"]
    print("Voltage at peak:", round(peak_voltage, 2), "p.u. at", peak_bus)


def voltage_check(network):
    results = network.res_bus
    buses = network.bus
    if {"vm_pu"}.difference(results.columns):
        raise ValueError("network.res_bus must contain 'vm_pu'")

    if {"min_vm_pu", "max_vm_pu"}.issubset(buses.columns):
        minimum = buses["min_vm_pu"]
        maximum = buses["max_vm_pu"]
    else:
        minimum = 0.95
        maximum = 1.05

    violations = (results["vm_pu"] < minimum) | (results["vm_pu"] > maximum)
    return results.loc[violations]


def voltage_analysis(network):
    check = voltage_check(network)
    if check.empty:
        print("No voltage violations")
        return None

    print("List of all the bus that have a violations in the voltage limits: \n")
    print(check)
    return check


def _voltage_violation_table(bus_voltage_time: pd.DataFrame) -> pd.DataFrame:
    violating_values = bus_voltage_time.where(
        (bus_voltage_time < 0.95) | (bus_voltage_time > 1.05)
    )
    issues = violating_values.loc[:, violating_values.notna().any()]
    return pd.concat(
        [
            issues.min().rename("vm_min"),
            issues.max().rename("vm_max"),
        ],
        axis=1,
    ).rename_axis("bus").reset_index()


def bus_voltage_violations_analysis(busVoltageTime):
    table = _voltage_violation_table(busVoltageTime)
    if table.empty:
        print("No voltage issues!")
    else:
        print("Number of issues: " + str(len(table)) + "\n")
        print(table)
    return table


def _loading_issues(loading: pd.DataFrame) -> pd.DataFrame:
    return loading.loc[:, (loading > 100).any()]


def _loading_issue_table(loading: pd.DataFrame) -> pd.DataFrame:
    issues = _loading_issues(loading)
    return pd.concat(
        [
            issues.min().rename("min_loading"),
            issues.mean().rename("avg_loading"),
            issues.max().rename("max_loading"),
        ],
        axis=1,
    ).rename_axis("element").reset_index()


def line_loading_issue_analysis(lineLoadingTime):
    issues = _loading_issues(lineLoadingTime)
    table = _loading_issue_table(lineLoadingTime)
    if table.empty:
        print("No loading line issues!")
    else:
        print("Number of issues: " + str(len(issues.columns)) + "\n")
        print(table)
    return issues


def trafo_loading_issue_analysis(trafoLoadingTime):
    issues = _loading_issues(trafoLoadingTime)
    table = _loading_issue_table(trafoLoadingTime)
    if table.empty:
        print("No loading trafo issues!")
    else:
        print("Number of issues: " + str(len(issues.columns)) + "\n")
        print(table)
    return issues


def preliminar_check_hc_analysis_TS(result_TS_PF):
    month_list = [
        "january",
        "february",
        "march",
        "april",
        "may",
        "june",
        "july",
        "august",
        "september",
        "october",
        "november",
        "december",
    ]

    for month in month_list:
        for day_type in ["working_day", "saturday", "sunday"]:
            bus_voltage_time = result_TS_PF[month][day_type]["busVoltageTime"]
            check_1 = SSVV_check(bus_voltage_time)
            check_2 = RVC_check(bus_voltage_time)
            check_3 = thermal_limits_check(
                result_TS_PF[month][day_type]["lineLoadingTime"],
                result_TS_PF[month][day_type]["trafoLoadingTime"],
            )
            check = check_1 and check_2 and check_3

            print("Month: " + month + "; Day type: " + day_type + "\n")
            if check:
                print("All condition are verified!\n")
            else:
                print("There is some violations of the limits!")
                if not check_1:
                    print("SSVV limit is not verified!")
                if not check_2:
                    print("RVC limit is not verified!")
                if not check_3:
                    print("Thermal limit is not verified!")
                print("")


def summarize_violations(
    results: dict[str, pd.DataFrame],
) -> dict[str, pd.DataFrame | int | bool]:
    voltage = _voltage_violation_table(results["busVoltageTime"])
    lines = _loading_issues(results["lineLoadingTime"])
    transformers = _loading_issues(results["trafoLoadingTime"])
    return {
        "voltage": voltage,
        "lines": lines,
        "transformers": transformers,
        "voltage_violation_count": len(voltage),
        "line_violation_count": len(lines.columns),
        "transformer_violation_count": len(transformers.columns),
        "ssvv_ok": SSVV_check(results["busVoltageTime"]),
        "rvc_ok": RVC_check(results["busVoltageTime"]),
        "thermal_limits_ok": thermal_limits_check(
            results["lineLoadingTime"],
            results["trafoLoadingTime"],
        ),
    }


def SSVV_check(busVoltageTime):
    if busVoltageTime.empty:
        return True
    violations = (
        (busVoltageTime < 0.9) | (busVoltageTime > 1.1)
    ).sum(axis=0)
    allowed_violations = 0.05 * len(busVoltageTime)
    return bool((violations <= allowed_violations).all())


def RVC_check(busVoltageTime):
    if len(busVoltageTime) < 2:
        return True
    current = busVoltageTime.iloc[1:]
    previous = busVoltageTime.shift(1).iloc[1:]
    changes = current.subtract(previous).abs()
    relative_changes = changes.divide(previous.abs())
    zero_baseline_changes = (previous == 0) & (changes > 0)
    violations = (
        (relative_changes > 0.05) | zero_baseline_changes
    ).any(axis=0)
    return bool(not violations.any())


def thermal_limits_check(lineLoadingTime, trafoLoadingTime):
    return check_overloading(lineLoadingTime) and check_overloading(trafoLoadingTime)


def check_overloading(df):
    if df.empty:
        return True
    return bool(not (df > 100).any(axis=0).any())
