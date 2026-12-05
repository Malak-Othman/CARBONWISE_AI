from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.services.engineering_phase1 import calculate_phase1_integrity_chain


SOURCE_PROCESS_CORRELATIONS = (
    "data/reference/raw/Process_Design_Correlations-v3-full.xlsx"
)
SOURCE_EQUIPMENT_DESIGN = (
    "data/reference/raw/Equipment_Design_References-v3-full.xlsx"
)


def _decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        return None
    return number if number.is_finite() else None


def _number(item: Any) -> tuple[Decimal | None, str | None]:
    if not isinstance(item, dict):
        return None, "missing"
    number = _decimal(item.get("value"))
    unit = str(item.get("unit") or "").strip()
    if number is None or not unit:
        return None, "value/unit"
    return number, unit


def _unit(unit: str) -> str:
    return (
        unit.strip().casefold()
        .replace(" ", "")
        .replace("\u00b0", "deg")
        .replace("\u00b3", "3")
        .replace("\u00b2", "2")
    )


def _item(equipment: dict[str, Any], key: str) -> dict[str, Any]:
    value = equipment.get(key)
    return value if isinstance(value, dict) else {}


def _equipment_block(
    name: str,
    *,
    status: str,
    results: dict[str, Any],
    result_units: dict[str, str],
    missing: list[str],
    warnings: list[str],
    method: dict[str, Any],
    assumptions: list[dict[str, str]],
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "equipment": name,
        "status": status,
        "results": results,
        "result_units": result_units,
        "missing_inputs": list(dict.fromkeys(missing)),
        "warnings": list(dict.fromkeys(warnings)),
        "method": method,
        "assumptions": assumptions,
        "sources": sources,
        "output_classifications": {
            key: "CALCULATED" if status == "ready" and value is not None else "MISSING_INPUT"
            for key, value in results.items()
        },
    }


def _blower(equipment: dict[str, Any], phase2: dict[str, Any]) -> dict[str, Any]:
    missing: list[str] = []
    warnings: list[str] = []
    results: dict[str, Any] = {}

    flow_item = _item(equipment, "actual_volumetric_flow")
    flow, flow_unit = _number(flow_item)
    pressure, pressure_unit = _number(_item(equipment, "pressure_rise"))
    efficiency, efficiency_unit = _number(_item(equipment, "efficiency"))
    density, density_unit = _number(_item(equipment, "gas_density"))
    operating_temperature, temperature_unit = _number(
        _item(equipment, "operating_temperature")
    )

    if flow is None:
        normal_flow_item = _item(equipment, "normal_volumetric_flow")
        normal_flow, normal_unit = _number(normal_flow_item)
        normal_temperature = _number(_item(equipment, "normal_temperature"))[0]
        normal_pressure = _number(_item(equipment, "normal_pressure"))[0]
        actual_pressure = _number(_item(equipment, "operating_pressure"))[0]
        if normal_flow is not None and normal_unit.lower().replace(" ", "") in {
            "nm3/s", "nm3/h", "nm3/hour",
        }:
            flow = normal_flow if normal_unit.lower().replace(" ", "") == "nm3/s" else normal_flow / Decimal("3600")
            if normal_temperature is not None and operating_temperature is not None and normal_pressure is not None and actual_pressure is not None:
                normal_temperature_k = normal_temperature + Decimal("273.15") if _unit(temperature_unit) not in {"k"} else normal_temperature
                operating_temperature_k = operating_temperature + Decimal("273.15") if _unit(temperature_unit) not in {"k"} else operating_temperature
                normal_pressure_pa = normal_pressure * Decimal("100000") if _unit(str(normal_pressure and "")) == "" else normal_pressure
                actual_pressure_pa = actual_pressure
                flow = flow * operating_temperature_k / normal_temperature_k * normal_pressure_pa / actual_pressure_pa
            else:
                missing.extend([
                    "equipment.operating_temperature.value/unit",
                    "equipment.normal_pressure.value/unit",
                    "equipment.operating_pressure.value/unit",
                ])
        else:
            missing.append("equipment.actual_volumetric_flow.value/unit")
    elif _unit(flow_unit) not in {"m3/s", "m3/h"}:
        missing.append("equipment.actual_volumetric_flow.value/unit")
    else:
        if _unit(flow_unit) == "m3/h":
            flow = flow / Decimal("3600")

    if pressure is None:
        missing.append("equipment.pressure_rise.value/unit")
    else:
        pressure_unit_normalized = _unit(pressure_unit)
        if pressure_unit_normalized not in {"pa", "kpa", "bar"}:
            missing.append("equipment.pressure_rise.value/unit")
        else:
            if pressure_unit_normalized == "kpa":
                pressure = pressure * Decimal("1000")
            elif pressure_unit_normalized == "bar":
                pressure = pressure * Decimal("100000")

    if efficiency is None:
        missing.append("equipment.efficiency.value/unit")
    else:
        efficiency_normalized = _unit(efficiency_unit)
        if efficiency_normalized not in {"fraction", "%", "percent"}:
            missing.append("equipment.efficiency.value/unit")
        else:
            efficiency = efficiency if efficiency_normalized == "fraction" else efficiency / Decimal("100")

    if density is not None and _unit(density_unit) != "kg/m3":
        missing.append("equipment.gas_density.value/unit")
    if density is None:
        missing.append("equipment.gas_density.value/unit")

    if flow is not None and pressure is not None and efficiency is not None:
        if flow <= 0 or pressure <= 0 or efficiency <= 0 or efficiency > 1:
            missing.append("equipment.blower_physical_range")
        else:
            results["volumetric_flow_m3_s"] = str(flow)
            results["gas_density_kg_m3"] = str(density) if density is not None else None
            results["pressure_rise_pa"] = str(pressure)
            results["shaft_power_kw_preliminary"] = str(flow * pressure / efficiency / Decimal("1000"))

    return _equipment_block(
        "flue_gas_blower",
        status="ready" if not missing else "blocked",
        results=results,
        result_units={
            "volumetric_flow_m3_s": "m3/s",
            "gas_density_kg_m3": "kg/m3",
            "pressure_rise_pa": "Pa",
            "shaft_power_kw_preliminary": "kW",
        },
        missing=missing,
        warnings=warnings,
        method={
            "equation": "P = Q * deltaP / eta",
            "scope": "Preliminary adiabatic/volumetric blower estimate",
            "correlation": "Ideal pressure-rise power",
        },
        assumptions=[{
            "classification": "MISSING_INPUT" if density is None else "ASSUMED",
            "statement": "Pressure rise, gas density and efficiency must be supplied explicitly.",
            "limitation": "Pressure drop components are not inferred.",
        }],
        sources=[{
            "source_id": "GPSA_ENGINEERING_DATA_BOOK",
            "source_filename": SOURCE_EQUIPMENT_DESIGN,
            "purpose": "Blower/preliminary rotating-equipment pressure and efficiency context",
            "verification_status": "REFERENCE_LIBRARY",
        }],
    )


def _column(equipment: dict[str, Any], name: str) -> dict[str, Any]:
    missing: list[str] = []
    warnings: list[str] = []
    results: dict[str, Any] = {}
    flow, flow_unit = _number(_item(equipment, "volumetric_flow"))
    num_units = _decimal(equipment.get("num_units"))
    velocity, velocity_unit = _number(_item(equipment, "superficial_gas_velocity"))
    flooding_velocity, flooding_unit = _number(_item(equipment, "flooding_velocity"))
    flooding_fraction, fraction_unit = _number(_item(equipment, "flooding_fraction"))
    pressure_drop, pressure_drop_unit = _number(_item(equipment, "pressure_drop_per_m"))
    height, height_unit = _number(_item(equipment, "packing_height"))
    hog, hog_unit = _number(_item(equipment, "height_of_overall_gas_transfer_unit"))
    nog, nog_unit = _number(_item(equipment, "number_of_overall_gas_transfer_units"))

    if flow is None:
        missing.append("equipment.volumetric_flow.value/unit")
    elif _unit(flow_unit) not in {"m3/s", "m3/h"}:
        missing.append("equipment.volumetric_flow.value/unit")
    else:
        if _unit(flow_unit) == "m3/h":
            flow = flow / Decimal("3600")

    if velocity is None:
        missing.append("equipment.superficial_gas_velocity.value/unit")
    elif _unit(velocity_unit) != "m/s":
        missing.append("equipment.superficial_gas_velocity.value/unit")

    if flow is not None and velocity is not None:
        if flow <= 0 or velocity <= 0:
            missing.append("equipment.column.positive_flow_and_velocity")
        else:
            unit_count = num_units if num_units is not None and num_units > 0 else Decimal("1")
            if num_units is not None and num_units <= 0:
                missing.append("equipment.num_units.positive")
            per_unit_flow = flow / unit_count
            area = per_unit_flow / velocity
            diameter = (Decimal("4") * area / Decimal(str(math.pi))).sqrt()
            results["number_of_units"] = str(unit_count)
            results["total_process_flow_m3_s"] = str(flow)
            results["flow_per_unit_m3_s"] = str(per_unit_flow)
            results["cross_section_area_m2"] = str(area)
            results["diameter_m_preliminary"] = str(diameter)

    if flooding_velocity is not None:
        if _unit(flooding_unit) != "m/s":
            missing.append("equipment.flooding_velocity.value/unit")
        elif flooding_velocity <= 0:
            missing.append("equipment.flooding_velocity.positive")
    if flooding_fraction is not None:
        fraction_unit_normalized = _unit(fraction_unit)
        if fraction_unit_normalized not in {"fraction", "%", "percent"}:
            missing.append("equipment.flooding_fraction.value/unit")
        else:
            fraction = flooding_fraction if fraction_unit_normalized == "fraction" else flooding_fraction / Decimal("100")
            if velocity is not None and flooding_velocity is not None and flooding_velocity > 0:
                results["flooding_fraction_calculated"] = str(velocity / flooding_velocity)
            elif not (Decimal("0") < fraction <= Decimal("1")):
                missing.append("equipment.flooding_fraction.range")
            else:
                results["design_flooding_fraction"] = str(fraction)

    if pressure_drop is not None:
        if _unit(pressure_drop_unit) not in {"pa/m", "kpa/m", "bar/m"}:
            missing.append("equipment.pressure_drop_per_m.value/unit")
        else:
            results["pressure_drop_per_m_pa"] = str(
                pressure_drop * (
                    Decimal("1000") if _unit(pressure_drop_unit) == "kpa/m"
                    else Decimal("100000") if _unit(pressure_drop_unit) == "bar/m"
                    else Decimal("1")
                )
            )

    if height is not None:
        if _unit(height_unit) != "m":
            missing.append("equipment.packing_height.value/unit")
        else:
            results["packing_height_m"] = str(height)
    elif hog is not None and nog is not None:
        if _unit(hog_unit) != "m" or _unit(nog_unit) not in {"-", "dimensionless", "number"}:
            missing.append("equipment.htu_ntu.method")
        elif hog <= 0 or nog <= 0:
            missing.append("equipment.htu_ntu.positive")
        else:
            results["packing_height_m"] = str(hog * nog)
            results["packing_height_method"] = "HTU-Ntu"
    elif name in {"absorber", "stripper"}:
        missing.append("equipment.packing_height_or_hog_nog")

    if (
        "cross_section_area_m2" in results
        and "packing_height_m" in results
    ):
        per_unit_volume = (
            Decimal(results["cross_section_area_m2"])
            * Decimal(results["packing_height_m"])
        )
        results["estimated_vessel_volume_m3"] = str(per_unit_volume)
        unit_count = Decimal(results["number_of_units"])
        results["total_estimated_vessel_volume_m3"] = str(per_unit_volume * unit_count)

    source = {
        "source_id": "ECKERT_GPDC_AND_HTU_NTU",
        "source_filename": SOURCE_PROCESS_CORRELATIONS,
        "worksheet_name": "Design_Correlations",
        "purpose": "Packed-column diameter, flooding and HTU-Ntu sizing",
        "verification_status": "REFERENCE_LIBRARY",
    }
    assumptions = [{
        "classification": "ASSUMED",
        "statement": "Superficial velocity and flooding fraction are operating/design choices, not measured data.",
        "limitation": "No pressure-drop or flooding correlation result is claimed unless the required inputs are supplied.",
    }]
    return _equipment_block(
        name,
        status="ready" if not missing else "blocked",
        results=results,
        result_units={
            "cross_section_area_m2": "m2",
            "diameter_m_preliminary": "m",
            "number_of_units": "-",
            "total_process_flow_m3_s": "m3/s",
            "flow_per_unit_m3_s": "m3/s",
            "total_estimated_vessel_volume_m3": "m3",
            "flooding_fraction_calculated": "-",
            "design_flooding_fraction": "-",
            "pressure_drop_per_m_pa": "Pa/m",
            "packing_height_m": "m",
        },
        missing=missing,
        warnings=warnings,
        method={
            "equation": "A = Q_g/U_g; D = sqrt(4A/pi); Z = H_OG*N_OG",
            "correlation": "Basic geometric column sizing plus HTU-Ntu where both terms are supplied",
            "validity": "HTU-Ntu is preliminary only; Eckert GPDC/pressure-drop correlations require referenced fluid and packing properties.",
        },
        assumptions=assumptions,
        sources=[source],
    )


def _heat_exchanger(
    equipment: dict[str, Any],
    name: str,
    *,
    default_reference: str,
) -> dict[str, Any]:
    missing: list[str] = []
    warnings: list[str] = []
    results: dict[str, Any] = {}

    duty, duty_unit = _number(_item(equipment, "duty"))
    if duty is None:
        hot_flow, hot_flow_unit = _number(_item(equipment, "hot_mass_flow"))
        cold_flow, cold_flow_unit = _number(_item(equipment, "cold_mass_flow"))
        cp, cp_unit = _number(_item(equipment, "cp"))
        delta_t, delta_t_unit = _number(_item(equipment, "delta_temperature"))
        if hot_flow is not None and cp is not None and delta_t is not None:
            if _unit(hot_flow_unit) == "kg/s" and _unit(cp_unit) in {"kj/kgk", "kj/kgdegk"} and _unit(delta_t_unit) in {"k", "degc", "c"}:
                duty = hot_flow * cp * delta_t
                duty_unit = "kW"
            else:
                missing.append("equipment.heat_exchanger.energy_balance_inputs")
        else:
            missing.append("equipment.duty.value/unit")
    elif _unit(duty_unit) not in {"kw", "mw", "gj/h"}:
        missing.append("equipment.duty.value/unit")
    else:
        if _unit(duty_unit) == "mw":
            duty = duty * Decimal("1000")
        elif _unit(duty_unit) == "gj/h":
            duty = duty * Decimal("1000") / Decimal("3.6")

    u_value, u_unit = _number(_item(equipment, "overall_heat_transfer_coefficient"))
    hot_in, hot_in_unit = _number(_item(equipment, "hot_in_temperature"))
    hot_out, hot_out_unit = _number(_item(equipment, "hot_out_temperature"))
    cold_in, cold_in_unit = _number(_item(equipment, "cold_in_temperature"))
    cold_out, cold_out_unit = _number(_item(equipment, "cold_out_temperature"))
    correction, correction_unit = _number(_item(equipment, "lmtd_correction_factor"))

    if u_value is None:
        missing.append("equipment.overall_heat_transfer_coefficient.value/unit")
    elif _unit(u_unit) not in {"w/m2k", "kw/m2k"}:
        missing.append("equipment.overall_heat_transfer_coefficient.value/unit")

    temperature_items = (hot_in, hot_out, cold_in, cold_out)
    temperature_units = (hot_in_unit, hot_out_unit, cold_in_unit, cold_out_unit)
    if any(value is None for value in temperature_items):
        missing.append("equipment.terminal_temperatures.value/unit")
    elif any(_unit(unit) not in {"c", "degc", "k"} for unit in temperature_units):
        missing.append("equipment.terminal_temperatures.value/unit")
    else:
        to_k = lambda value, unit: value + Decimal("273.15") if _unit(unit) in {"c", "degc"} else value
        hot_in_k = to_k(hot_in, hot_in_unit)
        hot_out_k = to_k(hot_out, hot_out_unit)
        cold_in_k = to_k(cold_in, cold_in_unit)
        cold_out_k = to_k(cold_out, cold_out_unit)
        dt1 = hot_in_k - cold_out_k
        dt2 = hot_out_k - cold_in_k
        if dt1 <= 0 or dt2 <= 0:
            missing.append("equipment.heat_exchanger.temperature_approach.positive")
        elif dt1 == dt2:
            lmtd = dt1
        else:
            lmtd = (dt1 - dt2) / (Decimal(str(math.log(float(dt1 / dt2)))))
        if all([duty is not None, u_value is not None]) and dt1 > 0 and dt2 > 0:
            u_w = u_value if _unit(u_unit) == "w/m2k" else u_value * Decimal("1000")
            ft = correction if correction is not None else Decimal("1")
            if correction is not None and not (Decimal("0") < ft <= Decimal("1")):
                missing.append("equipment.lmtd_correction_factor.range")
            if ft > 0 and u_w > 0 and lmtd > 0:
                area = duty * Decimal("1000") / (u_w * lmtd * ft)
                results["lmtd_k"] = str(lmtd)
                results["heat_transfer_area_m2"] = str(area)
                results["duty_kw"] = str(duty)

    return _equipment_block(
        name,
        status="ready" if not missing else "blocked",
        results=results,
        result_units={
            "duty_kw": "kW",
            "lmtd_k": "K",
            "heat_transfer_area_m2": "m2",
        },
        missing=missing,
        warnings=warnings,
        method={
            "equation": "Q=U*A*F_T*LMTD",
            "lmtd_equation": "LMTD=(dT1-dT2)/ln(dT1/dT2)",
            "correlation": "Sinnott & Towler LMTD method",
        },
        assumptions=[{
            "classification": "ASSUMED",
            "statement": "Terminal temperatures and overall U are supplied design choices unless accompanied by source-qualified property data.",
            "limitation": "No detailed film coefficients or fouling correction is claimed.",
        }],
        sources=[{
            "source_id": "SINNOTT_TOWLER_LMTD",
            "source_filename": SOURCE_PROCESS_CORRELATIONS,
            "worksheet_name": "Design_Correlations",
            "purpose": "LMTD equation",
            "verification_status": "REFERENCE_LIBRARY",
        }, {
            "source_id": default_reference,
            "source_filename": SOURCE_EQUIPMENT_DESIGN,
            "purpose": "Equipment-specific temperature and U-value context",
            "verification_status": "REFERENCE_LIBRARY",
        }],
    )


def _reboiler(snapshot: dict[str, Any], equipment: dict[str, Any]) -> dict[str, Any]:
    phase2 = calculate_phase1_integrity_chain(snapshot)
    reboiler_gj_h = None
    if phase2["status"] == "ready":
        reboiler_gj_h = _decimal(phase2["results"].get("reboiler_duty_gj_h"))

    missing: list[str] = []
    results: dict[str, Any] = {}
    if reboiler_gj_h is None:
        missing.append("phase2.reboiler_duty_gj_h")
    else:
        duty_kw = reboiler_gj_h * Decimal("1000") / Decimal("3.6")
        results["duty_kw"] = str(duty_kw)
        results["duty_gj_h"] = str(reboiler_gj_h)

    u_value, u_unit = _number(_item(equipment, "overall_heat_transfer_coefficient"))
    steam_temperature, steam_unit = _number(_item(equipment, "steam_temperature"))
    process_temperature, process_unit = _number(_item(equipment, "process_temperature"))

    if u_value is None:
        missing.append("equipment.overall_heat_transfer_coefficient.value/unit")
    elif _unit(u_unit) not in {"w/m2k", "kw/m2k"}:
        missing.append("equipment.overall_heat_transfer_coefficient.value/unit")
    if steam_temperature is None or process_temperature is None:
        missing.append("equipment.steam_and_process_temperatures.value/unit")
    elif _unit(steam_unit) not in {"c", "degc", "k"} or _unit(process_unit) not in {"c", "degc", "k"}:
        missing.append("equipment.steam_and_process_temperatures.value/unit")
    else:
        steam_k = steam_temperature + Decimal("273.15") if _unit(steam_unit) in {"c", "degc"} else steam_temperature
        process_k = process_temperature + Decimal("273.15") if _unit(process_unit) in {"c", "degc"} else process_temperature
        delta_t = steam_k - process_k
        if delta_t <= 0:
            missing.append("equipment.reboiler.temperature_difference.positive")
        elif u_value is not None and reboiler_gj_h is not None:
            u_w = u_value if _unit(u_unit) == "w/m2k" else u_value * Decimal("1000")
            area = reboiler_gj_h * Decimal("1000") / Decimal("3.6") * Decimal("1000") / (u_w * delta_t)
            results["temperature_difference_k"] = str(delta_t)
            results["heat_transfer_area_m2"] = str(area)

    return _equipment_block(
        "reboiler",
        status="ready" if not missing else "blocked",
        results=results,
        result_units={
            "duty_gj_h": "GJ/h",
            "duty_kw": "kW",
            "temperature_difference_k": "K",
            "heat_transfer_area_m2": "m2",
        },
        missing=missing,
        warnings=[],
        method={
            "equation": "A=Q/(U*deltaT)",
            "duty_link": "Phase 2 reboiler duty",
        },
        assumptions=[{
            "classification": "ASSUMED",
            "statement": "Steam and process temperatures plus U are explicit design choices.",
            "limitation": "No steam flow, latent-heat inventory or fouling correction is inferred.",
        }],
        sources=[{
            "source_id": "DOE_NETL_STRIPPER_REBOILER",
            "source_filename": SOURCE_EQUIPMENT_DESIGN,
            "worksheet_name": "Equipment_Design_Specs",
            "purpose": "Reboiler temperature and heat-flux context",
            "verification_status": "REFERENCE_LIBRARY",
        }],
    )


def _condenser(equipment: dict[str, Any]) -> dict[str, Any]:
    missing: list[str] = []
    results: dict[str, Any] = {}
    duty, duty_unit = _number(_item(equipment, "duty"))
    if duty is None:
        flow, flow_unit = _number(_item(equipment, "condensate_flow"))
        latent, latent_unit = _number(_item(equipment, "latent_heat"))
        if flow is None or latent is None:
            missing.append("equipment.condenser.duty_or_condensate_latent_heat")
        elif _unit(flow_unit) not in {"kg/s", "kg/h"} or _unit(latent_unit) not in {"kj/kg", "mj/kg"}:
            missing.append("equipment.condenser.flow_latent_heat.units")
        else:
            flow_kg_s = flow if _unit(flow_unit) == "kg/s" else flow / Decimal("3600")
            latent_kj_kg = latent if _unit(latent_unit) == "kj/kg" else latent * Decimal("1000")
            duty = flow_kg_s * latent_kj_kg
            duty_unit = "kW"
    elif _unit(duty_unit) not in {"kw", "mw", "gj/h"}:
        missing.append("equipment.duty.value/unit")
    else:
        if _unit(duty_unit) == "mw":
            duty = duty * Decimal("1000")
        elif _unit(duty_unit) == "gj/h":
            duty = duty * Decimal("1000") / Decimal("3.6")

    u_value, u_unit = _number(_item(equipment, "overall_heat_transfer_coefficient"))
    hot_in, hot_in_unit = _number(_item(equipment, "hot_in_temperature"))
    hot_out, hot_out_unit = _number(_item(equipment, "hot_out_temperature"))
    cold_in, cold_in_unit = _number(_item(equipment, "cooling_in_temperature"))
    cold_out, cold_out_unit = _number(_item(equipment, "cooling_out_temperature"))

    if u_value is None:
        missing.append("equipment.overall_heat_transfer_coefficient.value/unit")
    if any(value is None for value in (hot_in, hot_out, cold_in, cold_out)):
        missing.append("equipment.condenser.terminal_temperatures.value/unit")
    elif not all(_unit(unit) in {"c", "degc", "k"} for unit in (hot_in_unit, hot_out_unit, cold_in_unit, cold_out_unit)):
        missing.append("equipment.condenser.terminal_temperatures.value/unit")
    else:
        to_k = lambda value, unit: value + Decimal("273.15") if _unit(unit) in {"c", "degc"} else value
        dt1 = to_k(hot_in, hot_in_unit) - to_k(cold_out, cold_out_unit)
        dt2 = to_k(hot_out, hot_out_unit) - to_k(cold_in, cold_in_unit)
        if dt1 <= 0 or dt2 <= 0:
            missing.append("equipment.condenser.temperature_approach.positive")
        elif u_value is not None and duty is not None:
            lmtd = dt1 if dt1 == dt2 else (dt1 - dt2) / (Decimal(str(math.log(float(dt1 / dt2)))))
            u_w = u_value if _unit(u_unit) == "w/m2k" else u_value * Decimal("1000") if _unit(u_unit) == "kw/m2k" else None
            if u_w is None:
                missing.append("equipment.overall_heat_transfer_coefficient.value/unit")
            elif duty > 0 and lmtd > 0:
                results["duty_kw"] = str(duty)
                results["lmtd_k"] = str(lmtd)
                results["heat_transfer_area_m2"] = str(duty * Decimal("1000") / (u_w * lmtd))

    return _equipment_block(
        "condenser",
        status="ready" if not missing else "blocked",
        results=results,
        result_units={"duty_kw": "kW", "lmtd_k": "K", "heat_transfer_area_m2": "m2"},
        missing=missing,
        warnings=[],
        method={"equation": "A=Q/(U*LMTD)", "lmtd_equation": "Counter-current LMTD"},
        assumptions=[{
            "classification": "ASSUMED",
            "statement": "Duty, terminal temperatures and U must be explicit or derived from explicit condensate latent heat.",
            "limitation": "Overhead composition and partial-condensation details are not represented.",
        }],
        sources=[{
            "source_id": "SINNOTT_TOWLER_CONDENSER",
            "source_filename": SOURCE_PROCESS_CORRELATIONS,
            "worksheet_name": "Design_Correlations",
            "purpose": "Condenser duty and LMTD sizing",
            "verification_status": "REFERENCE_LIBRARY",
        }],
    )


def calculate_phase3_preliminary_equipment_sizing(
    snapshot: dict[str, Any],
) -> dict[str, Any]:
    analysis = snapshot.get("analysis_inputs")
    analysis = analysis if isinstance(analysis, dict) else {}
    equipment = analysis.get("equipment")
    equipment = equipment if isinstance(equipment, dict) else {}
    scope = str(equipment.get("scope") or "").strip().casefold()
    phase2 = calculate_phase1_integrity_chain(snapshot)

    if scope == "core_amine_capture" or equipment.get("items"):
        item_map = equipment.get("items")
        item_map = item_map if isinstance(item_map, dict) else {}
        names = (
            "flue_gas_blower",
            "absorber",
            "stripper",
            "lean_rich_heat_exchanger",
            "reboiler",
            "condenser",
        )
        blocks: dict[str, Any] = {}
        for name in names:
            item = item_map.get(name)
            item = item if isinstance(item, dict) else {}
            if name == "flue_gas_blower":
                block = _blower(item, phase2)
            elif name in {"absorber", "stripper"}:
                block = _column(item, name)
            elif name == "lean_rich_heat_exchanger":
                block = _heat_exchanger(
                    item,
                    name,
                    default_reference="DOE_NETL_LEAN_RICH_EXCHANGER",
                )
            elif name == "reboiler":
                block = _reboiler(snapshot, item)
            else:
                block = _condenser(item)
            blocks[name] = block

        missing = sorted({
            f"{name}.{missing_id}"
            for name, block in blocks.items()
            for missing_id in block["missing_inputs"]
        })
        status = "ready" if all(block["status"] == "ready" for block in blocks.values()) else "blocked"
        return {
            "calculation_type": "phase3_preliminary_equipment_sizing",
            "status": status,
            "missing_inputs": missing,
            "warnings": [
                "Preliminary sizing only; no detailed mechanical design or code-compliance claim.",
            ],
            "assumptions": [
                item
                for block in blocks.values()
                for item in block["assumptions"]
            ],
            "sources": [
                item
                for block in blocks.values()
                for item in block["sources"]
            ],
            "results": {
                "equipment": blocks,
            },
            "method": {
                "scope": "Preliminary core amine capture equipment sizing",
                "calculation_version": "phase3-preliminary-equipment-1.0",
                "phase2_dependency": "phase1_integrity_chain",
            },
        }

    equipment_type = str(equipment.get("type") or "").strip().casefold()
    if equipment_type in {"blower", "fan", "flue_gas_blower"}:
        block = _blower(equipment, phase2)
    elif equipment_type in {"absorber", "stripter", "stripper"}:
        block = _column(equipment, "absorber" if equipment_type == "absorber" else "stripper")
    elif equipment_type in {"lean_rich_heat_exchanger", "heat_exchanger", "exchanger"}:
        block = _heat_exchanger(
            equipment,
            "lean_rich_heat_exchanger",
            default_reference="DOE_NETL_LEAN_RICH_EXCHANGER",
        )
    elif equipment_type in {"reboiler", "heater"}:
        block = _reboiler(snapshot, equipment)
    elif equipment_type in {"condenser", "cooler"}:
        block = _condenser(equipment)
    else:
        block = _equipment_block(
            equipment_type or "unspecified",
            status="blocked",
            results={},
            result_units={},
            missing=["equipment.type.supported_type"],
            warnings=["Supported types: blower, absorber, stripper, lean/rich heat exchanger, reboiler, condenser."],
            method={"scope": "Preliminary equipment sizing"},
            assumptions=[],
            sources=[],
        )

    return {
        "calculation_type": "equipment_sizing",
        "status": block["status"],
        "missing_inputs": block["missing_inputs"],
        "warnings": block["warnings"],
        "assumptions": block["assumptions"],
        "sources": block["sources"],
        "results": block["results"],
        "result_units": block["result_units"],
        "output_classifications": block["output_classifications"],
        "method": {
            **block["method"],
            "calculation_version": "phase3-preliminary-equipment-1.0",
        },
    }
