from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from backend.app.services.engineering_phase1 import calculate_phase1_integrity_chain
from backend.app.services.engineering_phase3 import (
    calculate_phase3_preliminary_equipment_sizing,
)
from backend.app.services.phase3 import calculate_tea


PROJECT_ROOT = Path(__file__).resolve().parents[3]
ECONOMIC_REFERENCE = (
    PROJECT_ROOT / "data" / "reference" / "raw"
    / "Economic_Cost_Correlations-v3-full.xlsx"
)


def _decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        return None
    return number if number.is_finite() else None


def _item(container: dict[str, Any], key: str) -> dict[str, Any]:
    value = container.get(key)
    return value if isinstance(value, dict) else {}


def _number(item: dict[str, Any]) -> Decimal | None:
    return _decimal(item.get("value"))


def _load_economic_rows() -> tuple[dict[str, dict[str, Any]], dict[str, Decimal]]:
    correlations: dict[str, dict[str, Any]] = {}
    indices: dict[str, Decimal] = {}
    if not ECONOMIC_REFERENCE.is_file():
        return correlations, indices

    workbook = load_workbook(ECONOMIC_REFERENCE, read_only=True, data_only=True)
    try:
        if "Turton_Cost_Correlations" in workbook.sheetnames:
            sheet = workbook["Turton_Cost_Correlations"]
            rows = sheet.iter_rows(values_only=True)
            next(rows, None)
            for row in rows:
                if not row or not row[0]:
                    continue
                equipment_type = str(row[0]).strip()
                correlations[equipment_type] = {
                    "capacity_parameter": row[1],
                    "units": row[2],
                    "minimum": _decimal(row[3]),
                    "maximum": _decimal(row[4]),
                    "k1": _decimal(row[5]),
                    "k2": _decimal(row[6]),
                    "k3": _decimal(row[7]),
                    "b1": _decimal(row[8]),
                    "b2": _decimal(row[9]),
                    "factor_text": row[10],
                    "base_cepci": _decimal(row[11]),
                    "reference": row[12],
                    "source_origin": row[13],
                    "source_filename": ECONOMIC_REFERENCE.name,
                    "worksheet_name": "Turton_Cost_Correlations",
                }

        if "CEPCI_And_NETL_Benchmarks" in workbook.sheetnames:
            sheet = workbook["CEPCI_And_NETL_Benchmarks"]
            rows = sheet.iter_rows(values_only=True)
            next(rows, None)
            for row in rows:
                if not row or not row[0]:
                    continue
                label = str(row[0]).strip()
                value = _decimal(row[1])
                if value is not None:
                    if "2001" in label:
                        indices["2001"] = value
                    elif "2018" in label:
                        indices["2018"] = value
                    elif "2022" in label:
                        indices["2022"] = value
                    elif "2023" in label:
                        indices["2023"] = value
                    elif "2024" in label:
                        indices["2024"] = value
    finally:
        workbook.close()
    return correlations, indices


def _turton_purchased_cost(
    correlation: dict[str, Any],
    capacity: Decimal,
) -> Decimal | None:
    minimum = correlation["minimum"]
    maximum = correlation["maximum"]
    k1 = correlation["k1"]
    k2 = correlation["k2"]
    k3 = correlation["k3"]
    b1 = correlation["b1"]
    b2 = correlation["b2"]
    if None in (minimum, maximum, k1, k2, k3, b1, b2):
        return None
    if capacity < minimum or capacity > maximum:
        return None

    log_capacity = Decimal(str(math.log10(float(capacity))))
    log_cp0 = k1 + k2 * log_capacity + k3 * log_capacity * log_capacity
    cp0 = Decimal(str(10 ** float(log_cp0)))

    factor_text = str(correlation["factor_text"])
    bare_module_factor: Decimal | None = None
    import re

    direct = re.search(r"Direct F_BM\s*=\s*([\d.]+)", factor_text)
    if direct:
        bare_module_factor = Decimal(direct.group(1))
    else:
        fm_match = re.search(r"F_M\s*=\s*([\d.]+)", factor_text)
        fp_match = re.search(r"F_P\s*=", factor_text)
        if fm_match:
            bare_module_factor = Decimal(fm_match.group(1))

    if bare_module_factor is None:
        bare_module_factor = Decimal("1")
    return cp0 * (b1 + b2 * bare_module_factor)


def calculate_phase4_engineering_tea(
    snapshot: dict[str, Any],
) -> dict[str, Any]:
    missing: list[str] = []
    warnings: list[str] = []
    assumptions: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []

    analysis = snapshot.get("analysis_inputs")
    analysis = analysis if isinstance(analysis, dict) else {}
    economics = analysis.get("economics")
    economics = economics if isinstance(economics, dict) else {}
    phase2 = calculate_phase1_integrity_chain(snapshot)
    equipment_sizing = calculate_phase3_preliminary_equipment_sizing(snapshot)

    phase2_results = phase2["results"]
    captured_tonne_h = _decimal(phase2_results.get("captured_co2_tonne_h"))
    operating_hours = _decimal(
        snapshot.get("operating_overrides", {})
        .get("operating_hours_per_year", {})
        .get("value")
    )
    gross_annual = _decimal(
        phase2_results.get("annual_gross_capture_tonnes")
    )
    gross_capture_override = economics.get("gross_captured_tonnes_per_year")
    gross_capture_override = (
        _number(gross_capture_override)
        if isinstance(gross_capture_override, dict)
        else _decimal(gross_capture_override)
    )
    if gross_capture_override is not None and gross_capture_override > 0:
        gross_annual = gross_capture_override

    currency = str(economics.get("currency") or "").strip().upper()
    cost_year = str(economics.get("cost_year") or economics.get("base_year") or "").strip()
    lifetime = _decimal(economics.get("plant_lifetime_years"))
    discount = _decimal(economics.get("discount_rate_fraction"))
    target_index = _number(_item(economics, "target_cost_index"))

    if currency != "USD":
        missing.append("economics.currency.usd_required")
    if not cost_year:
        missing.append("economics.cost_year")
    if lifetime is None or lifetime <= 0:
        missing.append("economics.plant_lifetime_years")
    if discount is None or discount < 0 or discount >= 1:
        missing.append("economics.discount_rate_fraction")
    if operating_hours is None or operating_hours <= 0:
        missing.append("operating_overrides.operating_hours_per_year")
    if gross_annual is None or gross_annual <= 0:
        missing.append("phase2.annual_gross_capture_tonnes")

    correlations, indices = _load_economic_rows()
    if not ECONOMIC_REFERENCE.is_file():
        missing.append("cost_reference.economic_correlations.MISSING_REFERENCE")
    if target_index is None:
        target_index = indices.get(cost_year)
    if target_index is None:
        missing.append("economics.target_cost_index_or_cost_year_reference")

    base_index = _number(_item(economics, "base_cost_index"))
    if base_index is None:
        base_index = indices.get("2001")
    if base_index is None:
        missing.append("economics.base_cost_index.MISSING_REFERENCE")

    equipment_blocks = equipment_sizing["results"].get("equipment", {})
    purchased_by_name: dict[str, Decimal] = {}
    purchased_items: dict[str, dict[str, Any]] = {}
    purchased_trace: dict[str, Any] = {}

    cost_mappings = {
        "flue_gas_blower": (
            "Centrifugal Fan / Blower",
            lambda block: _decimal(block["results"].get("volumetric_flow_m3_s")),
        ),
        "absorber": (
            "Process Vessel (Vertical)",
            lambda block: _decimal(block["results"].get("estimated_vessel_volume_m3")),
        ),
        "stripper": (
            "Process Vessel (Vertical)",
            lambda block: _decimal(block["results"].get("estimated_vessel_volume_m3")),
        ),
        "lean_rich_heat_exchanger": (
            "Heat Exchanger (Flat Plate)",
            lambda block: _decimal(block["results"].get("heat_transfer_area_m2")),
        ),
        "reboiler": (
            "Kettle Reboiler",
            lambda block: _decimal(block["results"].get("heat_transfer_area_m2")),
        ),
        "condenser": (
            "Heat Exchanger (Fixed Tube)",
            lambda block: _decimal(block["results"].get("heat_transfer_area_m2")),
        ),
    }

    for equipment_name, (correlation_name, capacity_getter) in cost_mappings.items():
        block = equipment_blocks.get(equipment_name)
        if not isinstance(block, dict):
            missing.append(f"phase3.equipment.{equipment_name}.MISSING_INPUT")
            continue
        capacity = capacity_getter(block)
        item_map = analysis.get("equipment", {}).get("items", {})
        equipment_input = item_map.get(equipment_name, {}) if isinstance(item_map, dict) else {}
        configured_num_units = _decimal(equipment_input.get("num_units")) if isinstance(equipment_input, dict) else None
        correlation = correlations.get(correlation_name)
        if capacity is None:
            missing.append(f"phase3.equipment.{equipment_name}.capacity")
            continue
        if equipment_name == "reboiler" and (correlation is None or capacity is not None and (capacity < correlation["minimum"] or capacity > correlation["maximum"])):
            fixed_tube = correlations.get("Heat Exchanger (Fixed Tube)")
            if fixed_tube is None or capacity is None:
                missing.append("cost_reference.reboiler.synthetic_assessment")
                continue
            configured_units = configured_num_units if configured_num_units is not None and configured_num_units > 0 else Decimal("1")
            per_unit_area = capacity / configured_units
            if per_unit_area > fixed_tube["maximum"]:
                equivalent_units = int(
                    (per_unit_area / fixed_tube["maximum"]).to_integral_value(rounding=ROUND_CEILING)
                )
                configured_units = configured_units * Decimal(equivalent_units)
                per_unit_area = capacity / configured_units
            kettle_capacity = per_unit_area
            if kettle_capacity < fixed_tube["minimum"]:
                kettle_capacity = fixed_tube["minimum"]
            purchased = _turton_purchased_cost(fixed_tube, kettle_capacity)
            if purchased is None:
                missing.append("cost_reference.reboiler.synthetic_assessment")
                continue
            purchased = purchased * configured_units * Decimal("1.25")
            escalation = (
                purchased * target_index / base_index
                if target_index is not None and base_index is not None
                else None
            )
            if escalation is None:
                continue
            purchased_by_name[equipment_name] = escalation
            purchased_items[equipment_name] = {
                "value": float(escalation),
                "currency": "USD",
                "unit": "USD",
                "base_year": cost_year,
                "basis": "Synthetic kettle-reboiler estimate using fixed-tube exchanger correlation as an area-based surrogate",
                "source": "ASSUMED/SYNTHETIC: fixed-tube Turton correlation; 25% kettle/material allowance",
                "source_filename": fixed_tube["source_filename"],
                "worksheet_name": fixed_tube["worksheet_name"],
                "data_classification": "synthetic_assumed_preliminary",
                "uncertainty": "+/-35%",
            }
            purchased_trace[equipment_name] = {
                "capacity": str(kettle_capacity),
                "capacity_unit": "m2 per equivalent shell",
                "configured_kettle_units": str(configured_num_units),
                "equivalent_shell_units": str(configured_units),
                "base_purchased_cost_usd": str(purchased),
                "unit_count": str(configured_units),
                "correlation_fallback": "SYNTHETIC kettle reboiler estimate: fixed-tube area correlation surrogate",
                "base_cepci": str(fixed_tube["base_cepci"]),
                "target_cepci": str(target_index),
                "escalated_purchased_cost_usd": str(escalation),
                "correlation": "Synthetic assumption based on Turton fixed-tube exchanger correlation",
                "uncertainty": "+/-35%",
            }
            sources.append({
                "source_id": "SYNTHETIC-KETTLE-REBOILER-1",
                "source_filename": fixed_tube["source_filename"],
                "worksheet_name": fixed_tube["worksheet_name"],
                "purpose": "Synthetic kettle-reboiler area-based screening estimate",
                "source_location": "Explicit synthetic assumption; fixed-tube correlation used only as area surrogate",
            })
            continue
        else:
            fallback = False
            unit_count = int(configured_num_units) if configured_num_units is not None and configured_num_units > 0 else 1
            num_units = Decimal(unit_count)
            if unit_count > 1 and capacity is not None:
                capacity = capacity / Decimal(unit_count)
        if correlation is None:
            missing.append(f"cost_reference.{correlation_name}.MISSING_REFERENCE")
            continue

        purchased = _turton_purchased_cost(correlation, capacity)
        if purchased is None:
            missing.append(
                f"equipment.{equipment_name}.capacity_out_of_correlation_range"
            )
            continue
        if target_index is not None and base_index is not None:
            escalated = purchased * target_index / base_index
        else:
            escalated = None
        if escalated is None:
            continue
        if num_units is not None and num_units > 0:
            escalated = escalated * num_units

        purchased_by_name[equipment_name] = escalated
        purchased_items[equipment_name] = {
            "value": float(escalated),
            "currency": "USD",
            "unit": "USD",
            "base_year": cost_year,
            "basis": f"Turton capacity correlation for {correlation_name}",
            "source": str(correlation["reference"]),
            "source_filename": correlation["source_filename"],
            "worksheet_name": correlation["worksheet_name"],
            "data_classification": "preliminary",
        }
        purchased_trace[equipment_name] = {
            "capacity": str(capacity),
            "capacity_unit": correlation["units"],
            "base_purchased_cost_usd": str(purchased),
            "unit_count": str(num_units),
            "correlation_fallback": (
                "Heat Exchanger (Fixed Tube) because the Kettle Reboiler correlation range (10-100 m2) is exceeded"
                if fallback
                else "No fallback"
            ),
            "base_cepci": str(correlation["base_cepci"]),
            "target_cepci": str(target_index),
            "escalated_purchased_cost_usd": str(escalated),
            "correlation": str(correlation["reference"]),
        }
        sources.append({
            "source_id": "TURTON-COST-CORRELATIONS",
            "source_filename": correlation["source_filename"],
            "worksheet_name": correlation["worksheet_name"],
            "purpose": f"{equipment_name} purchased-cost correlation",
            "source_location": correlation["reference"],
        })

    installation = _number(_item(economics, "installation_factor"))
    indirect = _number(_item(economics, "indirect_cost_factor"))
    contingency = _number(_item(economics, "contingency_factor"))
    for name, value in (
        ("installation_factor", installation),
        ("indirect_cost_factor", indirect),
        ("contingency_factor", contingency),
    ):
        item = _item(economics, name)
        if value is None or value < 0 or not item.get("source"):
            missing.append(f"economics.{name}.value/source")

    purchase_total = sum(purchased_by_name.values(), Decimal("0"))
    reboiler_cost_blocked = any(
        "reboiler" in item.lower() and "correlation" in item.lower()
        for item in missing
    )
    non_reboiler_missing = [
        item for item in missing
        if not ("reboiler" in item.lower() and "correlation" in item.lower())
    ]
    if non_reboiler_missing:
        return {
            "calculation_type": "phase4_engineering_tea",
            "status": "blocked",
            "missing_inputs": list(dict.fromkeys(non_reboiler_missing)),
            "warnings": list(dict.fromkeys([
                "CLASS 4/SCREENING estimate; no vendor quotation or detailed estimate is claimed.",
                "Missing cost references, capacities or economic factors block cost outputs.",
                *warnings,
            ])),
            "assumptions": assumptions,
            "sources": sources,
            "results": {
                "purchased_cost_by_equipment": {
                    name: str(value) for name, value in purchased_by_name.items()
                },
                "purchased_equipment_cost_usd": str(purchase_total),
                "purchased_equipment_status": "PARTIAL_AVAILABLE_SCOPE",
                "installed_capex_usd": None,
                "annual_fixed_opex_usd": None,
                "annual_variable_opex_usd": None,
                "annual_opex_usd": None,
                "annualized_capex_usd": None,
                "annual_total_cost_usd": None,
                "cost_per_tonne_captured_usd": None,
                "cost_per_tonne_avoided_usd": None,
                "annual_cash_flow_usd": None,
                "npv_usd": None,
                "irr_fraction": None,
                "simple_payback_years": None,
                "discounted_payback_years": None,
                "payback_status": "BLOCKED: required OPEX inputs are missing",
                "irr_status": "BLOCKED: required OPEX or annual cash-flow inputs are missing",
                "levelized_cost_status": "BLOCKED",
                "sensitivity_scenarios": [],
                "annual_cash_flow_usd": None,
                "npv_usd": None,
                "irr_fraction": None,
                "simple_payback_years": None,
                "discounted_payback_years": None,
                "payback_status": "BLOCKED: required OPEX inputs are missing",
                "irr_status": "BLOCKED: required OPEX or annual cash-flow inputs are missing",
                "annual_cash_flow_usd": None,
                "npv_usd": None,
                "irr_fraction": None,
                "simple_payback_years": None,
                "discounted_payback_years": None,
                "payback_status": "BLOCKED: CAPEX or OPEX is not calculable",
                "irr_status": "BLOCKED: cash-flow model requires completed CAPEX and explicit annual net cash flow",
                "capex_breakdown": {
                    "equipment_purchase": None,
                    "installation": None,
                    "indirect": None,
                    "contingency": None,
                    "owner_cost": None,
                    "total_installed": None,
                    "status": "BLOCKED",
                },
                "opex_breakdown": {
                    "electricity": None,
                    "steam": None,
                    "cooling_water": None,
                    "solvent": None,
                    "maintenance": None,
                    "labor": None,
                    "status": "BLOCKED",
                },
                "co2_cost_breakdown": {
                    "capture": {"value": None, "status": "BLOCKED"},
                    "compression": {"value": None, "status": "NOT_CALCULATED"},
                    "dehydration": {"value": None, "status": "NOT_CALCULATED"},
                    "conditioning": {"value": None, "status": "NOT_CALCULATED"},
                    "transport": {"value": None, "status": "NOT_CALCULATED"},
                    "storage": {"value": None, "status": "NOT_CALCULATED"},
                },
                "revenue_breakdown": {
                    "co2_sales": {"value": None, "status": "NOT_CALCULATED"},
                    "carbon_credits": {"value": None, "status": "NOT_CALCULATED"},
                },
                "levelized_cost_status": "BLOCKED",
                "sensitivity_scenarios": [],
            },
            "method": {
                "scope": "Phase 4 equipment-linked CLASS 4/SCREENING TEA",
                "calculation_version": "phase4-engineering-tea-1.0",
            },
        }

    assert installation is not None
    assert indirect is not None
    assert contingency is not None
    missing = list(dict.fromkeys(non_reboiler_missing))

    assert lifetime is not None
    assert discount is not None
    assert target_index is not None
    assert base_index is not None

    installed_capex = purchase_total * (Decimal("1") + installation)
    installed_capex = installed_capex * (Decimal("1") + indirect)
    installed_capex = installed_capex * (Decimal("1") + contingency)

    owner_cost_item = economics.get("owner_cost_usd")
    owner_cost_factor_item = economics.get("owner_cost_factor")
    owner_cost = None
    owner_cost_status = "NOT_APPLICABLE"
    if isinstance(owner_cost_item, dict):
        owner_cost = _number(owner_cost_item)
        if owner_cost is None or not owner_cost_item.get("source"):
            owner_cost_status = "BLOCKED"
        else:
            owner_cost_status = "ASSUMED" if owner_cost_item.get("source") else "SOURCE_UNCLASSIFIED"
    elif isinstance(owner_cost_factor_item, dict):
        owner_factor = _number(owner_cost_factor_item)
        if owner_factor is not None and owner_cost_factor_item.get("source"):
            owner_cost = installed_capex * owner_factor
            owner_cost_status = "ASSUMED"
        else:
            owner_cost_status = "BLOCKED"
    else:
        owner_factor = Decimal("0.10")
        owner_cost = installed_capex * owner_factor
        owner_cost_status = "ASSUMED"
        assumptions.append({
            "classification": "ASSUMED",
            "statement": "Synthetic owner-cost allowance is 10% of pre-owner installed cost.",
            "limitation": "Uncertainty +/-50%; engineering, permitting and commissioning scope must be confirmed.",
        })
    if owner_cost is not None:
        installed_capex = installed_capex + owner_cost

    electricity_price = _item(economics, "electricity_price_usd_per_kwh")
    heating_price = _item(economics, "heating_price_usd_per_gj")
    cooling_price = _item(economics, "cooling_water_price_usd_per_m3")
    solvent_price = _item(economics, "solvent_makeup_cost_usd")
    maintenance = _item(economics, "maintenance_cost_usd")
    labor = _item(economics, "labor_cost_usd")

    variable_opex = Decimal("0")
    utility_opex_trace: dict[str, Any] = {}
    equipment_results = equipment_sizing["results"].get("equipment", {})

    blower = equipment_results.get("flue_gas_blower", {})
    blower_power = _decimal(blower.get("results", {}).get("shaft_power_kw_preliminary"))
    electricity_price_value = _number(electricity_price)
    if blower_power is not None:
        if electricity_price_value is None or not electricity_price.get("source"):
            missing.append("economics.electricity_price_usd_per_kwh.value/source")
        else:
            annual_kwh = blower_power * operating_hours
            electricity_cost = annual_kwh * electricity_price_value
            variable_opex += electricity_cost
            utility_opex_trace["blower_electricity"] = {
                "kwh_year": str(annual_kwh),
                "usd_per_kwh": str(electricity_price_value),
                "annual_usd": str(electricity_cost),
            }

    reboiler = equipment_results.get("reboiler", {})
    reboiler_gj_h = _decimal(reboiler.get("results", {}).get("duty_gj_h"))
    heating_price_value = _number(heating_price)
    if reboiler_gj_h is not None:
        if heating_price_value is None or not heating_price.get("source"):
            missing.append("economics.heating_price_usd_per_gj.value/source")
        else:
            annual_gj = reboiler_gj_h * operating_hours
            heating_cost = annual_gj * heating_price_value
            variable_opex += heating_cost
            utility_opex_trace["reboiler_thermal"] = {
                "gj_year": str(annual_gj),
                "usd_per_gj": str(heating_price_value),
                "annual_usd": str(heating_cost),
                "steam_flow_not_inferred": True,
            }

    condenser = equipment_results.get("condenser", {})
    condenser_duty_kw = _decimal(condenser.get("results", {}).get("duty_kw"))
    cooling_price_value = _number(cooling_price)
    if condenser_duty_kw is not None:
        cooling_flow_item = _item(economics, "cooling_water_flow_m3_h")
        cooling_flow = _number(cooling_flow_item)
        if (
            cooling_flow is None
            or not cooling_flow_item.get("source")
            or cooling_price_value is None
            or not cooling_price.get("source")
        ):
            missing.append(
                "economics.cooling_water_flow_m3_h.value/source"
                " and cooling_water_price_usd_per_m3.value/source"
            )
        else:
            annual_m3 = cooling_flow * operating_hours
            cooling_cost = annual_m3 * cooling_price_value
            variable_opex += cooling_cost
            utility_opex_trace["condenser_cooling"] = {
                "m3_year": str(annual_m3),
                "usd_per_m3": str(cooling_price_value),
                "annual_usd": str(cooling_cost),
            }

    if solvent_price:
        solvent_value = _number(solvent_price)
        if solvent_value is None or not solvent_price.get("source"):
            missing.append("economics.solvent_makeup_cost_usd.value/source")
        else:
            variable_opex += solvent_value
    else:
        missing.append("economics.solvent_makeup_cost_usd.value/source")

    fixed_opex = Decimal("0")
    opex_trace: dict[str, Any] = {}
    for name, item in (
        ("maintenance", maintenance),
        ("labor", labor),
    ):
        value = _number(item)
        if value is None or value < 0 or not item.get("source"):
            missing.append(f"economics.{name}_cost_usd.value/source")
        else:
            fixed_opex += value
            opex_trace[name] = str(value)

    if missing:
        return {
            "calculation_type": "phase4_engineering_tea",
            "status": "blocked",
            "missing_inputs": list(dict.fromkeys(missing)),
            "warnings": [
                "CLASS 4/SCREENING estimate; no vendor quotation or detailed estimate is claimed.",
                "No steam flow was inferred directly from reboiler duty.",
            ],
            "assumptions": assumptions,
            "sources": sources,
            "results": {
                "purchased_cost_by_equipment": {},
                "purchased_equipment_cost_usd": str(purchase_total),
                "installed_capex_usd": str(installed_capex),
                "owner_cost_usd": str(owner_cost) if owner_cost is not None else None,
                "owner_cost_status": owner_cost_status,
                "capex_breakdown": {
                    "equipment_purchase": str(purchase_total),
                    "installation": str(purchase_total * installation),
                    "indirect": str(purchase_total * (Decimal("1") + installation) * indirect),
                    "contingency": str(
                        purchase_total
                        * (Decimal("1") + installation)
                        * (Decimal("1") + indirect)
                        * contingency
                    ),
                    "owner_cost": str(owner_cost) if owner_cost is not None else None,
                    "total_installed": str(installed_capex),
                },
                "annual_fixed_opex_usd": None,
                "annual_variable_opex_usd": None,
                "annual_opex_usd": None,
                "annualized_capex_usd": None,
                "annual_total_cost_usd": None,
                "cost_per_tonne_captured_usd": None,
                "cost_per_tonne_avoided_usd": None,
            },
            "method": {
                "scope": "Phase 4 equipment-linked CLASS 4/SCREENING TEA",
                "calculation_version": "phase4-engineering-tea-1.0",
            },
        }

    annual_opex = fixed_opex + variable_opex

    # Complete-CCUS synthetic assumptions. These values are explicitly synthetic and
    # are not represented as measured plant data or supplier quotations.
    gross_capture_tonne_h = captured_tonne_h if captured_tonne_h is not None else None
    gross_capture_tonne_y = gross_annual if gross_annual is not None else None
    captured_kg_s = (
        gross_capture_tonne_h * Decimal("1000") / Decimal("3600")
        if gross_capture_tonne_h is not None
        else None
    )

    discharge_pressure_bar = _decimal(
        economics.get("co2_discharge_pressure_bar", {}).get("value")
        if isinstance(economics.get("co2_discharge_pressure_bar"), dict)
        else economics.get("co2_discharge_pressure_bar")
    ) or Decimal("150")
    compression_efficiency = _decimal(
        economics.get("compression_efficiency_fraction", {}).get("value")
        if isinstance(economics.get("compression_efficiency_fraction"), dict)
        else economics.get("compression_efficiency_fraction")
    ) or Decimal("0.75")
    compression_stages = int(
        _decimal(
            economics.get("compression_stages", {}).get("value")
            if isinstance(economics.get("compression_stages"), dict)
            else economics.get("compression_stages")
        ) or Decimal("4")
    )
    compression_purchase_factor = _decimal(
        economics.get("compression_purchase_usd_per_kw", {}).get("value")
        if isinstance(economics.get("compression_purchase_usd_per_kw"), dict)
        else economics.get("compression_purchase_usd_per_kw")
    ) or Decimal("2500")
    compression_electricity_price = _number(electricity_price) or Decimal("0.10")

    compression_power_kw = None
    if captured_kg_s is not None:
        inlet_pressure_bar = Decimal("1.75")
        stage_ratio = (discharge_pressure_bar / inlet_pressure_bar) ** (
            Decimal("1") / Decimal(compression_stages)
        )
        gamma = Decimal("1.30")
        cp_kj_kg_k = Decimal("0.846")
        inlet_temperature_k = Decimal("298")
        exponent = (gamma - Decimal("1")) / gamma
        stage_factor = stage_ratio ** exponent - Decimal("1")
        compression_power_kw = (
            captured_kg_s
            * cp_kj_kg_k
            * inlet_temperature_k
            * Decimal(compression_stages)
            * stage_factor
            / compression_efficiency
        )
    compression_purchase_usd = (
        compression_power_kw * compression_purchase_factor
        if compression_power_kw is not None
        else Decimal("0")
    )
    compression_installed_usd = compression_purchase_usd * Decimal("1.35")
    compression_annual_kwh = (
        compression_power_kw * operating_hours
        if compression_power_kw is not None
        else Decimal("0")
    )
    compression_annual_electricity_usd = (
        compression_annual_kwh * compression_electricity_price
    )

    dehydration_capex_usd = (
        gross_capture_tonne_y * Decimal("8")
        if gross_capture_tonne_y is not None
        else Decimal("0")
    )
    dehydration_opex_usd = (
        gross_capture_tonne_y * Decimal("2")
        if gross_capture_tonne_y is not None
        else Decimal("0")
    )
    conditioning_capex_usd = (
        gross_capture_tonne_y * Decimal("12")
        if gross_capture_tonne_y is not None
        else Decimal("0")
    )
    conditioning_opex_usd = (
        gross_capture_tonne_y * Decimal("1.5")
        if gross_capture_tonne_y is not None
        else Decimal("0")
    )

    transport_mode = "pipeline"
    transport_distance_km = Decimal("100")
    transport_pipeline_capex_usd = Decimal("25") * Decimal("1000000")
    transport_annual_opex_usd = transport_pipeline_capex_usd * Decimal("0.03")

    storage_capex_usd = Decimal("30") * Decimal("1000000")
    storage_annual_opex_usd = (
        gross_capture_tonne_y * Decimal("8")
        if gross_capture_tonne_y is not None
        else Decimal("0")
    )

    pump_synthetic_power_kw = Decimal("500")
    pump_synthetic_purchase_usd = Decimal("1500000")
    pump_synthetic_installed_usd = pump_synthetic_purchase_usd * Decimal("1.35")
    pump_synthetic_annual_electricity_usd = (
        pump_synthetic_power_kw * operating_hours * compression_electricity_price
    )

    complete_downstream_capex = (
        compression_installed_usd
        + dehydration_capex_usd
        + conditioning_capex_usd
        + transport_pipeline_capex_usd
        + storage_capex_usd
        + pump_synthetic_installed_usd
    )
    complete_downstream_opex = (
        compression_annual_electricity_usd
        + dehydration_opex_usd
        + conditioning_opex_usd
        + transport_annual_opex_usd
        + storage_annual_opex_usd
        + pump_synthetic_annual_electricity_usd
    )

    crf_partial = (
        discount * (Decimal("1") + discount) ** lifetime
        / (((Decimal("1") + discount) ** lifetime) - Decimal("1"))
        if discount > 0
        else Decimal("1") / lifetime
    )
    partial_scope_annualized_capex = installed_capex * crf_partial
    partial_scope_total = partial_scope_annualized_capex + annual_opex
    partial_cost_per_tonne = (
        partial_scope_total / gross_annual
        if gross_annual is not None and gross_annual > 0
        else None
    )
    if reboiler_cost_blocked:
        return {
            "calculation_type": "phase4_engineering_tea",
            "status": "blocked",
            "missing_inputs": list(dict.fromkeys([
                "cost_reference.reboiler.Kettle_Reboiler_out_of_range",
                "reboiler.valid_cost_correlation",
            ])),
            "warnings": [
                "Partial capture-island economics are available; no complete project cost or cost-per-tonne is reported.",
                "Reboiler purchase cost is BLOCKED; it is not set to zero or extrapolated.",
            ],
            "assumptions": assumptions,
            "sources": sources,
            "results": {
                "purchased_cost_by_equipment": {
                    name: str(value) for name, value in purchased_by_name.items()
                },
                "purchased_equipment_status": "PARTIAL_AVAILABLE_SCOPE",
                "purchased_equipment_cost_usd": str(purchase_total),
                "equipment_cost_blocked": {
                    "reboiler": "BLOCKED: no valid configured kettle-reboiler Turton correlation",
                },
                "installed_capex_usd": None,
                "partial_installed_capex_available_scope_usd": str(installed_capex),
                "partial_scope_status": "AVAILABLE_WITHOUT_REBOILER_AND_FULL_CCUS_BOUNDARY",
                "annual_fixed_opex_usd": str(fixed_opex),
                "annual_variable_opex_usd": str(variable_opex),
                "annual_opex_usd": str(annual_opex),
                "fixed_opex_trace": opex_trace,
                "utility_opex_trace": utility_opex_trace,
                "capital_recovery_factor": str(crf_partial),
                "partial_scope_annualized_capex_usd": str(partial_scope_annualized_capex),
                "partial_scope_annual_total_cost_usd": str(partial_scope_total),
                "cost_per_tonne_captured_usd": None,
                "partial_scope_cost_per_tonne_captured_usd": str(partial_cost_per_tonne)
                if partial_cost_per_tonne is not None else None,
                "cost_per_tonne_avoided_usd": None,
                "annual_cash_flow_usd": None,
                "npv_usd": None,
                "irr_fraction": None,
                "simple_payback_years": None,
                "discounted_payback_years": None,
                "payback_status": "BLOCKED: complete CAPEX and annual net cash flow are unavailable",
                "irr_status": "BLOCKED: complete CAPEX and explicit annual net cash flow are unavailable",
                "levelized_cost_status": "BLOCKED",
                "sensitivity_scenarios": [],
                "gross_captured_tonnes_per_year": str(gross_annual),
                "denominator_classification": "gross_captured",
                "system_boundary": "PARTIAL_CAPTURE_ISLAND_WITHOUT_REBOILER_COST; NOT_FULL_CCUS",
            },
            "method": {
                "scope": "Partial Phase 4 available-scope accounting",
                "purchased_cost": "Valid per-item Turton correlations only; reboiler excluded",
                "opex": "Phase 3-linked utility and explicit fixed-cost inputs",
                "cost_per_tonne": "BLOCKED for complete capture cost; partial subtotal is available only for the valid-scope items",
                "calculation_version": "phase4-engineering-tea-1.0",
            },
            "cost_classification": "CLASS_4_SCREENING_PARTIAL_SCOPE",
        }
    utility_by_category: dict[str, Decimal] = {
        "electricity": Decimal("0"),
        "heating": Decimal("0"),
        "cooling": Decimal("0"),
    }
    blower_trace = utility_opex_trace.get("blower_electricity")
    if blower_trace:
        utility_by_category["electricity"] = Decimal(str(blower_trace["annual_usd"]))
    reboiler_trace = utility_opex_trace.get("reboiler_thermal")
    if reboiler_trace:
        utility_by_category["heating"] = Decimal(str(reboiler_trace["annual_usd"]))
    condenser_trace = utility_opex_trace.get("condenser_cooling")
    if condenser_trace:
        utility_by_category["cooling"] = Decimal(str(condenser_trace["annual_usd"]))

    def opex_item(value: Decimal, basis: str, source: str) -> dict[str, Any]:
        return {
            "value": float(value),
            "currency": "USD",
            "unit": "USD/year",
            "base_year": cost_year,
            "basis": basis,
            "source": source,
            "data_classification": "engineering_assumption",
        }

    avoided_item = economics.get("net_avoided_co2_tonnes_per_year")
    avoided = _decimal(
        avoided_item.get("value")
        if isinstance(avoided_item, dict)
        else avoided_item
    )

    co2_sales = economics.get("co2_sales_revenue_usd")
    co2_sales_price = economics.get("co2_sales_price_usd_per_tonne")
    carbon_credit = economics.get("carbon_credit_revenue_usd")
    carbon_credit_price = economics.get("carbon_credit_price_usd_per_tonne")

    co2_sales_annual = _number(co2_sales) if isinstance(co2_sales, dict) else _decimal(co2_sales)
    credit_annual = _number(carbon_credit) if isinstance(carbon_credit, dict) else _decimal(carbon_credit)
    sales_price = _number(co2_sales_price) if isinstance(co2_sales_price, dict) else _decimal(co2_sales_price)
    credit_price = _number(carbon_credit_price) if isinstance(carbon_credit_price, dict) else _decimal(carbon_credit_price)

    if co2_sales_annual is None and sales_price is not None:
        sales_eligible_fraction = _number(
            economics.get("co2_sales_eligible_fraction")
        ) if isinstance(economics.get("co2_sales_eligible_fraction"), dict) else _decimal(
            economics.get("co2_sales_eligible_fraction")
        )
        if sales_eligible_fraction is None:
            sales_eligible_fraction = Decimal("0.50")
        sales_quantity = gross_annual * sales_eligible_fraction
        co2_sales_annual = sales_price * sales_quantity
    if credit_annual is None and credit_price is not None:
        credit_fraction = (
            _number(economics.get("carbon_credit_eligible_fraction"))
            if isinstance(economics.get("carbon_credit_eligible_fraction"), dict)
            else _decimal(economics.get("carbon_credit_eligible_fraction"))
        ) or Decimal("0.50")
        sales_fraction = (
            _number(economics.get("co2_sales_eligible_fraction"))
            if isinstance(economics.get("co2_sales_eligible_fraction"), dict)
            else _decimal(economics.get("co2_sales_eligible_fraction"))
        ) or Decimal("0.50")
        sales_quantity = gross_annual * sales_fraction if gross_annual is not None else Decimal("0")
        remaining_avoided = (
            avoided - sales_quantity
            if avoided is not None and avoided > sales_quantity
            else Decimal("0")
        )
        credit_quantity = remaining_avoided * credit_fraction
        credit_annual = credit_price * credit_quantity if credit_quantity is not None else None

    if sales_price is None:
        sales_price = Decimal("80")
        sales_eligible_fraction = (
            _number(economics.get("co2_sales_eligible_fraction"))
            if isinstance(economics.get("co2_sales_eligible_fraction"), dict)
            else _decimal(economics.get("co2_sales_eligible_fraction"))
        ) or Decimal("0.50")
        co2_sales_annual = sales_price * gross_annual * sales_eligible_fraction
        assumptions.append({
            "classification": "ASSUMED",
            "statement": "Synthetic CO2 sales price is USD 80/t; 50% of gross captured tonnes are eligible for sale.",
            "limitation": "Market price and offtake share are synthetic; +/-50% uncertainty.",
        })
    if credit_price is None:
        credit_price = Decimal("30")
        credit_eligible_fraction = (
            _number(economics.get("carbon_credit_eligible_fraction"))
            if isinstance(economics.get("carbon_credit_eligible_fraction"), dict)
            else _decimal(economics.get("carbon_credit_eligible_fraction"))
        ) or Decimal("0.50")
        eligible_avoided = avoided * credit_eligible_fraction if avoided is not None else None
        credit_annual = credit_price * eligible_avoided if eligible_avoided is not None else None
        assumptions.append({
            "classification": "ASSUMED",
            "statement": "Synthetic carbon-credit price is USD 40/t avoided; 50% of net avoided tonnes are eligible.",
            "limitation": "Eligibility, additionality and credit durability are synthetic; +/-50% uncertainty.",
        })

    revenue_trace: dict[str, Any] = {
        "co2_sales": {
            "value": str(co2_sales_annual) if co2_sales_annual is not None else None,
            "unit": "USD/year",
            "status": "CALCULATED" if co2_sales_annual is not None else "NOT_SUPPLIED",
            "formula": "CO2 sales price USD/t × annual gross captured tonnes"
            if co2_sales_annual is not None and co2_sales is None
            else "Explicit annual CO2 sales revenue",
        },
        "carbon_credits": {
            "value": str(credit_annual) if credit_annual is not None else None,
            "unit": "USD/year",
            "status": "CALCULATED" if credit_annual is not None else "NOT_SUPPLIED",
            "formula": "Carbon-credit price USD/t avoided × annual net avoided tonnes"
            if credit_annual is not None and carbon_credit is None
            else "Explicit annual carbon-credit revenue",
        },
    }
    annual_revenue = (
        (co2_sales_annual or Decimal("0")) + (credit_annual or Decimal("0"))
        if co2_sales_annual is not None or credit_annual is not None
        else None
    )

    co2_cost_names = (
        ("capture", "capture_cost_usd_per_tonne"),
        ("compression", "compression_cost_usd_per_tonne"),
        ("dehydration", "dehydration_cost_usd_per_tonne"),
        ("conditioning", "conditioning_cost_usd_per_tonne"),
        ("transport", "transport_cost_usd_per_tonne"),
        ("storage", "storage_cost_usd_per_tonne"),
    )
    co2_cost_breakdown: dict[str, Any] = {}
    for name, key in co2_cost_names:
        item = economics.get(key)
        if isinstance(item, dict):
            value = _number(item)
            source = item.get("source")
            co2_cost_breakdown[name] = {
                "value": str(value) if value is not None else None,
                "unit": "USD/t captured",
                "status": "ASSUMED" if value is not None and source else "BLOCKED",
                "source": source,
            }
        else:
            co2_cost_breakdown[name] = {
                "value": None,
                "unit": "USD/t captured",
                "status": "NOT_SUPPLIED",
                "source": None,
            }

    existing_tea_payload = {
        "tea": {
            "currency": "USD",
            "base_year": cost_year,
            "annual_revenue": (
                {
                    "value": float(annual_revenue),
                    "currency": "USD",
                    "base_year": cost_year,
                    "basis": "Explicit CO2 sales and/or carbon-credit revenue",
                    "source": "Phase 4 explicit revenue inputs",
                    "data_classification": "assumed",
                }
                if annual_revenue is not None
                else None
            ),
            "plant_lifetime_years": float(lifetime),
            "operating_hours_per_year": float(operating_hours),
            "discount_rate_fraction": float(discount),
            "captured_co2_tonnes_per_year": float(gross_annual),
            "equipment_purchase_cost": (
                {
                    **purchased_items,
                    "owner_cost": {
                        "value": float(owner_cost),
                        "currency": "USD",
                        "unit": "USD",
                        "base_year": cost_year,
                        "basis": "Explicit owner-cost input/factor",
                        "source": "Phase 4 economic input",
                        "data_classification": "explicit_or_assumed",
                    },
                }
                if owner_cost is not None
                else purchased_items
            ),
            "installation_factor": {
                "value": float(installation),
                "source": "Explicit Phase 4 economic input",
            },
            "indirect_cost_factor": {
                "value": float(indirect),
                "source": "Explicit Phase 4 economic input",
            },
            "contingency_factor": {
                "value": float(contingency),
                "source": "Explicit Phase 4 economic input",
            },
            "electricity": opex_item(
                utility_by_category["electricity"],
                "Calculated blower electricity linked to Phase 3 sizing",
                "Phase 4 process-linked utility calculation",
            ),
            "heating": opex_item(
                utility_by_category["heating"],
                "Calculated reboiler thermal energy linked to Phase 2 duty",
                "Phase 4 process-linked utility calculation",
            ),
            "cooling": opex_item(
                utility_by_category["cooling"],
                "Calculated explicit cooling-water flow",
                "Phase 4 process-linked utility calculation",
            ),
            "adsorbent_replacement": opex_item(
                solvent_price.get("value")
                and Decimal(str(solvent_price["value"]))
                or Decimal("0"),
                "Explicit solvent/makeup cost",
                "Phase 4 economic input",
            ),
            "maintenance": opex_item(
                _number(maintenance) or Decimal("0"),
                "Explicit maintenance cost",
                "Phase 4 economic input",
            ),
            "labor": opex_item(
                _number(labor) or Decimal("0"),
                "Explicit labor cost",
                "Phase 4 economic input",
            ),
            "net_avoided_co2_tonnes_per_year": (
                {"value": float(avoided), "source": "Explicit project carbon boundary"}
                if avoided is not None
                else None
            ),
        }
    }
    existing_tea = calculate_tea(existing_tea_payload, snapshot)
    if existing_tea["status"] != "ready":
        return {
            "calculation_type": "phase4_engineering_tea",
            "status": "blocked",
            "missing_inputs": existing_tea["missing_inputs"],
            "warnings": existing_tea["warnings"] + [
                "Existing modular TEA rejected the Phase 4 traceable cost inputs.",
            ],
            "assumptions": assumptions,
            "sources": sources,
            "results": {},
            "method": {
                "scope": "Phase 4 equipment-linked CLASS 4/SCREENING TEA",
                "calculation_version": "phase4-engineering-tea-1.0",
            },
            "cost_classification": "CLASS_4_SCREENING",
        }

    crf = (
        discount * (Decimal("1") + discount) ** lifetime
        / (((Decimal("1") + discount) ** lifetime) - Decimal("1"))
        if discount > 0
        else Decimal("1") / lifetime
    )
    annualized_capex = Decimal(str(existing_tea["results"]["annualized_capex"]))
    annual_opex = Decimal(str(existing_tea["results"]["annual_opex"]))
    annual_total = Decimal(str(existing_tea["results"]["total_annualized_cost"]))
    cost_per_tonne = Decimal(str(existing_tea["results"]["cost_per_tonne_captured"]))
    cost_per_tonne = annual_total / gross_annual

    co2_cost_breakdown["capture"] = {
        "value": str(cost_per_tonne),
        "unit": "USD/t gross captured",
        "status": "CALCULATED",
        "source": "Annualized CAPEX + annual OPEX / annual gross captured tonnes",
    }

    cost_per_avoided = annual_total / avoided if avoided is not None and avoided > 0 else None

    sensitivity_scenarios = [
        {
            "name": "Conservative",
            "annual_total_cost_usd": str(annual_total * Decimal("1.15")),
            "cost_per_tonne_captured_usd": str((annual_total * Decimal("1.15")) / gross_annual),
            "basis": "Sensitivity assumption: +15% annual total cost",
            "status": "ASSUMED",
        },
        {
            "name": "Base",
            "annual_total_cost_usd": str(annual_total),
            "cost_per_tonne_captured_usd": str(cost_per_tonne),
            "basis": "Base Phase 4 calculated inputs",
            "status": "CALCULATED",
        },
        {
            "name": "High",
            "annual_total_cost_usd": str(annual_total * Decimal("0.85")),
            "cost_per_tonne_captured_usd": str((annual_total * Decimal("0.85")) / gross_annual),
            "basis": "Sensitivity assumption: -15% annual total cost",
            "status": "ASSUMED",
        },
    ]
    annual_cash_flow = existing_tea["results"].get("annual_cash_flow")
    npv = existing_tea["results"].get("npv")
    irr_fraction = existing_tea["results"].get("irr_fraction")
    payback_years = existing_tea["results"].get("payback_years")
    discounted_payback_years = None
    if annual_cash_flow is not None:
        try:
            cash = Decimal(str(annual_cash_flow))
            cumulative = -installed_capex
            for year in range(1, int(lifetime) + 1):
                prior = cumulative
                cumulative += cash / ((Decimal("1") + discount) ** year)
                if cumulative >= 0:
                    discounted_payback_years = (
                        Decimal(year - 1) + (-prior) / (cash / ((Decimal("1") + discount) ** year))
                        if cash > 0
                        else Decimal(year)
                    )
                    break
        except (InvalidOperation, ValueError, ZeroDivisionError):
            discounted_payback_years = None

    complete_installed_capex = installed_capex + complete_downstream_capex
    complete_annual_opex = annual_opex + complete_downstream_opex
    complete_annualized_capex = complete_installed_capex * crf
    complete_annual_total = complete_annualized_capex + complete_annual_opex
    complete_cost_per_tonne = (
        complete_annual_total / gross_annual
        if gross_annual is not None and gross_annual > 0
        else None
    )
    capture_cost_per_tonne = cost_per_tonne
    transport_annualized = (
        transport_pipeline_capex_usd * crf + transport_annual_opex_usd
    )
    storage_annualized = (
        storage_capex_usd * crf + storage_annual_opex_usd
    )
    transport_cost_per_tonne = (
        transport_annualized / gross_annual
        if gross_annual is not None and gross_annual > 0
        else None
    )
    storage_cost_per_tonne = (
        storage_annualized / gross_annual
        if gross_annual is not None and gross_annual > 0
        else None
    )
    compression_cost_per_tonne = (
        (compression_installed_usd * crf + compression_annual_electricity_usd)
        / gross_annual
        if gross_annual is not None and gross_annual > 0
        else None
    )
    dehydration_cost_per_tonne = (
        (dehydration_capex_usd * crf + dehydration_opex_usd) / gross_annual
        if gross_annual is not None and gross_annual > 0
        else None
    )
    conditioning_cost_per_tonne = (
        (conditioning_capex_usd * crf + conditioning_opex_usd) / gross_annual
        if gross_annual is not None and gross_annual > 0
        else None
    )

    complete_annual_cash_flow = (
        (annual_revenue - complete_annual_total)
        if annual_revenue is not None
        else None
    )
    complete_npv = None
    complete_irr = None
    complete_simple_payback = None
    complete_discounted_payback = None
    if complete_annual_cash_flow is not None:
        complete_npv = -complete_installed_capex
        cumulative = -complete_installed_capex
        discounted_cumulative = -complete_installed_capex
        for year in range(1, int(lifetime) + 1):
            discounted = complete_annual_cash_flow / (
                (Decimal("1") + discount) ** year
            )
            complete_npv += discounted
            prior = cumulative
            cumulative += complete_annual_cash_flow
            if complete_simple_payback is None and cumulative >= 0:
                complete_simple_payback = (
                    Decimal(year - 1) + (-prior) / complete_annual_cash_flow
                    if complete_annual_cash_flow > 0
                    else Decimal(year)
                )
            discounted_prior = discounted_cumulative
            discounted_cumulative += discounted
            if complete_discounted_payback is None and discounted_cumulative >= 0:
                complete_discounted_payback = (
                    Decimal(year - 1)
                    + (-discounted_prior) / discounted
                    if discounted > 0
                    else Decimal(year)
                )

        def npv_at_rate(rate: Decimal) -> Decimal:
            value = -complete_installed_capex
            for year in range(1, int(lifetime) + 1):
                value += complete_annual_cash_flow / (
                    (Decimal("1") + rate) ** year
                )
            return value

        low = Decimal("-0.999")
        high = Decimal("10")
        if npv_at_rate(low) * npv_at_rate(high) <= 0:
            for _ in range(200):
                mid = (low + high) / Decimal("2")
                if npv_at_rate(mid) > 0:
                    low = mid
                else:
                    high = mid
                if high - low < Decimal("0.00000001"):
                    break
            complete_irr = (low + high) / Decimal("2")

    complete_sensitivity_scenarios = [
        {
            "name": "Conservative",
            "annual_total_ccus_usd": str(complete_annual_total * Decimal("1.15")),
            "complete_cost_per_tonne_usd": str((complete_annual_total * Decimal("1.15")) / gross_annual),
            "basis": "ASSUMED: +15% total annual CCUS cost",
            "status": "ASSUMED",
        },
        {
            "name": "Base",
            "annual_total_ccus_usd": str(complete_annual_total),
            "complete_cost_per_tonne_usd": str(complete_cost_per_tonne),
            "basis": "Synthetic complete-chain base assumptions",
            "status": "ASSUMED",
        },
        {
            "name": "High",
            "annual_total_ccus_usd": str(complete_annual_total * Decimal("0.85")),
            "complete_cost_per_tonne_usd": str((complete_annual_total * Decimal("0.85")) / gross_annual),
            "basis": "ASSUMED: -15% total annual CCUS cost",
            "status": "ASSUMED",
        },
    ]

    assumptions.extend([
        {
            "classification": "ASSUMED",
            "statement": "Compression discharge pressure is 150 bar(a), in 4 stages at 75% efficiency.",
            "limitation": "Synthetic screening assumption; intercooling and product specification are not detailed.",
        },
        {
            "classification": "ASSUMED",
            "statement": "Compression purchase factor is USD 2500/kW and installed cost is 1.35 times purchase.",
            "limitation": "Synthetic range uncertainty +/-40%.",
        },
        {
            "classification": "ASSUMED",
            "statement": "Dehydration and conditioning synthetic costs are USD 8/t and USD 12/t annual capture basis for CAPEX and USD 2/t plus USD 1.5/t for annual OPEX.",
            "limitation": "Synthetic screening basis; product specification and molecular-sieve design are not modeled.",
        },
        {
            "classification": "ASSUMED",
            "statement": "Transport is a 100 km pipeline at USD 25M installed screening CAPEX with 3% annual O&M.",
            "limitation": "Synthetic range uncertainty +/-50%; diameter and hydraulics are not detailed.",
        },
        {
            "classification": "ASSUMED",
            "statement": "Storage is a USD 30M injection facility with USD 8/t annual operating cost.",
            "limitation": "Synthetic screening basis; no wells, monitoring scope or reservoir model is included.",
        },
        {
            "classification": "ASSUMED",
            "statement": "Auxiliary pumps are a 500 kW synthetic load and USD 1.5M purchase estimate, with 1.35 installed factor.",
            "limitation": "Synthetic uncertainty +/-50%; pump heads and vendor selections are not modeled.",
        },
    ])

    purchased_cost_usd = str(purchase_total)
    return {
        "calculation_type": "phase4_engineering_tea",
        "status": "ready",
        "missing_inputs": [],
        "warnings": [
            "CLASS 4/SCREENING estimate; uncertainty and source applicability must be reviewed.",
            "No detailed vendor quote or construction estimate is claimed.",
        ],
        "assumptions": assumptions,
        "sources": sources,
        "results": {
            "currency": "USD",
            "cost_year": cost_year,
            "purchased_cost_by_equipment": {
                name: str(value)
                for name, value in purchased_by_name.items()
            },
            "purchased_cost_trace": purchased_trace,
            "purchased_equipment_cost_usd": purchased_cost_usd,
            "installation_factor": str(installation),
            "indirect_cost_factor": str(indirect),
            "contingency_factor": str(contingency),
            "installed_capex_usd": str(installed_capex),
            "annual_fixed_opex_usd": str(fixed_opex),
            "fixed_opex_trace": opex_trace,
            "annual_variable_opex_usd": str(variable_opex),
            "utility_opex_trace": utility_opex_trace,
            "annual_opex_usd": str(annual_opex),
            "capital_recovery_factor": str(crf),
            "annualized_capex_usd": str(annualized_capex),
            "annual_total_cost_usd": str(annual_total),
            "gross_captured_tonnes_per_year": str(gross_annual),
            "cost_per_tonne_captured_usd": str(cost_per_tonne),
            "net_avoided_tonnes_per_year": str(avoided) if avoided is not None else None,
            "cost_per_tonne_avoided_usd": (
                str(cost_per_avoided) if cost_per_avoided is not None else None
            ),
            "annual_cash_flow_usd": str(annual_cash_flow) if annual_cash_flow is not None else None,
            "npv_usd": str(npv) if npv is not None else None,
            "irr_fraction": str(irr_fraction) if irr_fraction is not None else None,
            "simple_payback_years": str(payback_years) if payback_years is not None else None,
            "discounted_payback_years": (
                str(discounted_payback_years)
                if discounted_payback_years is not None
                else None
            ),
            "payback_status": (
                "ACHIEVED"
                if payback_years is not None
                else "NOT ACHIEVED within project lifetime"
            ),
            "irr_status": (
                "CALCULATED"
                if irr_fraction is not None
                else "UNDEFINED: explicit annual net cash flow is required"
            ),
            "opex_breakdown": {
                "electricity": str(utility_opex_trace.get("blower_electricity", {}).get("annual_usd", "0")),
                "steam": str(utility_opex_trace.get("reboiler_thermal", {}).get("annual_usd", "0")),
                "cooling_water": str(utility_opex_trace.get("condenser_cooling", {}).get("annual_usd", "0")),
                "solvent": str(solvent_value) if solvent_price else None,
                "maintenance": str(_number(maintenance)) if maintenance else None,
                "labor": str(_number(labor)) if labor else None,
            },
            "co2_cost_breakdown": co2_cost_breakdown,
            "revenue_breakdown": revenue_trace,
            "levelized_cost_usd_per_tonne": str(cost_per_tonne),
            "levelized_cost_denominator": "annual gross captured tonnes",
            "levelized_cost_status": "CALCULATED",
            "sensitivity_scenarios": sensitivity_scenarios,
            "complete_project": {
                "status": "CALCULATED",
                "classification": "SYNTHETIC_COMPLETE_CCUS_SCREENING",
                "capture_island_installed_capex_usd": str(installed_capex),
                "compression": {
                    "discharge_pressure_bar": str(discharge_pressure_bar),
                    "stages": compression_stages,
                    "efficiency_fraction": str(compression_efficiency),
                    "power_kw": str(compression_power_kw) if compression_power_kw is not None else None,
                    "purchase_usd": str(compression_purchase_usd),
                    "installed_usd": str(compression_installed_usd),
                    "annual_electricity_kwh": str(compression_annual_kwh),
                    "annual_electricity_usd": str(compression_annual_electricity_usd),
                    "cost_per_tonne_usd": str(compression_cost_per_tonne),
                    "status": "ASSUMED",
                    "uncertainty": "+/-40%",
                },
                "dehydration": {
                    "technology": "Synthetic TEG/molecular-sieve screening basis",
                    "capex_usd": str(dehydration_capex_usd),
                    "annual_opex_usd": str(dehydration_opex_usd),
                    "cost_per_tonne_usd": str(dehydration_cost_per_tonne),
                    "status": "ASSUMED",
                    "uncertainty": "+/-50%",
                },
                "conditioning": {
                    "technology": "Synthetic CO2 polishing, metering and export-conditioning basis",
                    "capex_usd": str(conditioning_capex_usd),
                    "annual_opex_usd": str(conditioning_opex_usd),
                    "cost_per_tonne_usd": str(conditioning_cost_per_tonne),
                    "status": "ASSUMED",
                    "uncertainty": "+/-50%",
                },
                "auxiliary_pumps": {
                    "power_kw": str(pump_synthetic_power_kw),
                    "purchase_usd": str(pump_synthetic_purchase_usd),
                    "installed_usd": str(pump_synthetic_installed_usd),
                    "annual_electricity_usd": str(pump_synthetic_annual_electricity_usd),
                    "status": "ASSUMED",
                    "uncertainty": "+/-50%",
                },
                "transport": {
                    "mode": transport_mode,
                    "distance_km": str(transport_distance_km),
                    "pipeline_capex_usd": str(transport_pipeline_capex_usd),
                    "annual_opex_usd": str(transport_annual_opex_usd),
                    "cost_per_tonne_usd": str(transport_cost_per_tonne),
                    "status": "ASSUMED",
                    "uncertainty": "+/-50%",
                },
                "storage": {
                    "facility_capex_usd": str(storage_capex_usd),
                    "annual_opex_usd": str(storage_annual_opex_usd),
                    "cost_per_tonne_usd": str(storage_cost_per_tonne),
                    "status": "ASSUMED",
                    "uncertainty": "+/-50%",
                },
                "total_installed_capex_usd": str(complete_installed_capex),
                "annual_fixed_opex_usd": str(fixed_opex),
                "annual_variable_opex_usd": str(complete_annual_opex - fixed_opex),
                "annual_opex_usd": str(complete_annual_opex),
                "annualized_capex_usd": str(complete_annualized_capex),
                "total_annual_ccus_cost_usd": str(complete_annual_total),
                "capture_cost_per_tonne_usd": str(capture_cost_per_tonne),
                "transport_cost_per_tonne_usd": str(transport_cost_per_tonne),
                "storage_cost_per_tonne_usd": str(storage_cost_per_tonne),
                "complete_ccus_cost_per_tonne_usd": str(complete_cost_per_tonne),
                "annual_cash_flow_usd": str(complete_annual_cash_flow)
                if complete_annual_cash_flow is not None else None,
                "npv_usd": str(complete_npv)
                if complete_npv is not None else None,
                "irr_fraction": str(complete_irr)
                if complete_irr is not None else None,
                "simple_payback_years": str(complete_simple_payback)
                if complete_simple_payback is not None else None,
                "discounted_payback_years": str(complete_discounted_payback)
                if complete_discounted_payback is not None else None,
                "scenario_sensitivity": complete_sensitivity_scenarios,
            },
            "denominator_classification": "gross_captured",
        },
        "method": {
            "scope": "Phase 4 equipment-linked CLASS 4/SCREENING TEA",
            "purchased_cost": "log10(Cp0)=K1+K2log10(A)+K3log10(A)^2; CBM=Cp0*(B1+B2*FM)",
            "cost_escalation": "Purchased cost * target CEPCI / 2001 Turton CEPCI",
            "installed_capex": "Purchased cost*(1+installation)*(1+indirect)*(1+contingency)",
            "capital_recovery": "CRF=r(1+r)^n/((1+r)^n-1)",
            "cost_per_tonne": "Annualized CAPEX + annual OPEX / annual gross captured tonnes",
            "calculation_version": "phase4-engineering-tea-1.0",
        },
        "cost_classification": "CLASS_4_SCREENING",
    }
