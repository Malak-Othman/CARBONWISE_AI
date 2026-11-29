from __future__ import annotations

import hashlib
import json
import math
from copy import deepcopy
from decimal import Decimal
from typing import Any

import numpy as np

from backend.app.services.engineering import calculate_engineering


def input_hash(value: dict[str, Any]) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _provenance_number(container: dict[str, Any], key: str, nonnegative: bool = True) -> tuple[float | None, str | None]:
    item = container.get(key)
    if not isinstance(item, dict):
        return None, f"{key}"
    number = _number(item.get("value"))
    currency = str(item.get("currency") or "").strip()
    basis = str(item.get("basis") or "").strip()
    base_year = str(item.get("base_year") or "").strip()
    source = str(item.get("source") or item.get("source_reference") or "").strip()
    if number is None or (nonnegative and number < 0):
        return None, f"{key}.value"
    if not currency or not basis or not base_year or not source:
        return None, f"{key}.currency/basis/base_year/source"
    return number, None


def calculate_tea(payload: dict[str, Any], scenario_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    snapshot = deepcopy(scenario_snapshot or payload.get("scenario_snapshot") or {})
    analysis = _dict(payload)
    tea = _dict(analysis.get("tea"))
    economics = _dict(tea)
    missing: list[str] = []
    warnings: list[str] = []

    currency = str(economics.get("currency") or "").strip().upper()
    base_year = str(economics.get("base_year") or "").strip()
    plant_lifetime = _number(economics.get("plant_lifetime_years"))
    operating_hours = _number(economics.get("operating_hours_per_year"))
    discount = _number(economics.get("discount_rate_fraction"))
    captured_tonnes = _number(economics.get("captured_co2_tonnes_per_year"))
    if not currency:
        missing.append("tea.currency")
    if not base_year:
        missing.append("tea.base_year")
    if plant_lifetime is None or plant_lifetime <= 0:
        missing.append("tea.plant_lifetime_years")
    if operating_hours is None or operating_hours <= 0 or operating_hours > 8784:
        missing.append("tea.operating_hours_per_year")
    if discount is None or discount < 0 or discount >= 1:
        missing.append("tea.discount_rate_fraction")
    if captured_tonnes is None or captured_tonnes <= 0:
        missing.append("tea.captured_co2_tonnes_per_year")

    equipment_pieces = economics.get("equipment_purchase_cost")
    if not isinstance(equipment_pieces, dict):
        missing.append("tea.equipment_purchase_cost")
        equipment_pieces = {}
    purchase_cost = 0.0
    for name, item in equipment_pieces.items():
        number = _number(item.get("value")) if isinstance(item, dict) else None
        item_currency = str(item.get("currency") or "").strip().upper() if isinstance(item, dict) else ""
        source = str(item.get("source") or item.get("source_reference") or "").strip() if isinstance(item, dict) else ""
        basis = str(item.get("basis") or "").strip() if isinstance(item, dict) else ""
        year = str(item.get("base_year") or "").strip() if isinstance(item, dict) else ""
        if number is None or number < 0 or item_currency != currency or not source or not basis or not year:
            missing.append(f"tea.equipment_purchase_cost.{name}.value/currency/basis/base_year/source")
        elif currency:
            purchase_cost += number

    installation_factor = economics.get("installation_factor")
    contingency_factor = economics.get("contingency_factor")
    installation = _number(installation_factor.get("value")) if isinstance(installation_factor, dict) else None
    contingency = _number(contingency_factor.get("value")) if isinstance(contingency_factor, dict) else None
    installation_source = str(installation_factor.get("source") or installation_factor.get("source_reference") or "").strip() if isinstance(installation_factor, dict) else ""
    contingency_source = str(contingency_factor.get("source") or contingency_factor.get("source_reference") or "").strip() if isinstance(contingency_factor, dict) else ""
    if installation is None or installation < 0 or not installation_source:
        missing.append("tea.installation_factor")
    if contingency is not None and (contingency < 0 or not contingency_source):
        missing.append("tea.contingency_factor.value")
    if contingency is None:
        contingency = 0.0

    opex_categories = [
        "electricity",
        "heating",
        "cooling",
        "adsorbent_replacement",
        "maintenance",
        "labor",
        "other",
    ]
    annual_opex = 0.0
    opex_breakdown: dict[str, float] = {}
    for category in opex_categories:
        item = economics.get(category)
        if item is None:
            if category in {"electricity", "adsorbent_replacement", "maintenance", "labor"}:
                missing.append(f"tea.{category}")
            continue
        number = _number(item.get("value")) if isinstance(item, dict) else None
        item_currency = str(item.get("currency") or "").strip().upper() if isinstance(item, dict) else ""
        source = str(item.get("source") or item.get("source_reference") or "").strip() if isinstance(item, dict) else ""
        basis = str(item.get("basis") or "").strip() if isinstance(item, dict) else ""
        year = str(item.get("base_year") or "").strip() if isinstance(item, dict) else ""
        if number is None or number < 0 or item_currency != currency or not source or not basis or not year:
            missing.append(f"tea.{category}.value/currency/basis/base_year/source")
        else:
            annual_opex += number
            opex_breakdown[category] = number

    if missing:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {
                "scope": "Source-backed modular TEA",
                "calculation_version": "phase3-tea-1.0",
            },
            "results": {},
            "missing_inputs": sorted(set(missing)),
            "warnings": ["TEA remains blocked until all affected cost inputs and provenance are explicit."],
        }

    total_installed = purchase_cost * (1.0 + installation)
    total_installed += total_installed * contingency
    crf = discount * (1.0 + discount) ** plant_lifetime / (((1.0 + discount) ** plant_lifetime) - 1.0) if discount > 0 else 1.0 / plant_lifetime
    annualized_capex = total_installed * crf
    annualized_total = annualized_capex + annual_opex
    cost_per_tonne = annualized_total / captured_tonnes

    annual_cash_flow = economics.get("annual_net_cash_flow")
    cash_flow = _number(annual_cash_flow.get("value")) if isinstance(annual_cash_flow, dict) else None
    cash_valid = cash_flow is not None and isinstance(annual_cash_flow, dict)
    npv: float | None = None
    irr: float | None = None
    payback: float | None = None
    roi: float | None = None
    if cash_valid:
        npv = -total_installed
        cumulative = -total_installed
        for year in range(1, int(plant_lifetime) + 1):
            npv += cash_flow / ((1.0 + discount) ** year)
            prior = cumulative
            cumulative += cash_flow
            if payback is None and cumulative >= 0:
                payback = year - 1 + max(0.0, -prior) / cash_flow if cash_flow > 0 else float(year)
        total_cash_flow = cash_flow * plant_lifetime
        roi = (total_cash_flow - total_installed) / total_installed if total_installed > 0 else None

        def npv_for(rate: float) -> float:
            value = -total_installed
            for year in range(1, int(plant_lifetime) + 1):
                value += cash_flow / ((1.0 + rate) ** year)
            return value

        low, high = -0.999, 10.0
        for _ in range(200):
            mid = (low + high) / 2.0
            if npv_for(mid) > 0:
                low = mid
            else:
                high = mid
            if abs(high - low) < 1e-8:
                break
        irr = (low + high) / 2.0

    carbon = economics.get("net_avoided_co2_tonnes_per_year")
    avoided_tonnes = _number(carbon.get("value")) if isinstance(carbon, dict) else _number(carbon)
    cost_per_avoided = annualized_total / avoided_tonnes if avoided_tonnes is not None and avoided_tonnes > 0 else None
    results: dict[str, Any] = {
        "currency": currency,
        "base_year": base_year,
        "equipment_purchase_cost": purchase_cost,
        "installation_factor": installation,
        "contingency_factor": contingency,
        "total_installed_capex": total_installed,
        "annualized_capex": annualized_capex,
        "annual_opex": annual_opex,
        "opex_breakdown": opex_breakdown,
        "total_annualized_cost": annualized_total,
        "captured_co2_tonnes_per_year": captured_tonnes,
        "cost_per_tonne_captured": cost_per_tonne,
        "cost_per_tonne_avoided": cost_per_avoided,
        "npv": npv,
        "irr_fraction": irr,
        "roi_fraction": roi,
        "payback_years": payback,
    }
    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {
            "scope": "Source-backed modular TEA; constant annual net cash flow when supplied",
            "annualized_capex": "CRF * total installed CAPEX",
            "cost_per_tonne": "total annualized cost / captured tonnes per year",
            "calculation_version": "phase3-tea-1.0",
        },
        "results": results,
        "missing_inputs": [],
        "warnings": [
            "Preliminary TEA only; no equipment-cost correlation or default assumption was used.",
            "Cost-per-tonne-avoided remains unavailable unless explicit net-avoided tonnes are supplied.",
        ],
    }


def calculate_carbon_accounting_phase3(payload: dict[str, Any], scenario_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    snapshot = deepcopy(scenario_snapshot or payload.get("scenario_snapshot") or {})
    carbon = _dict(_dict(payload).get("carbon_accounting"))
    missing: list[str] = []
    capture = calculate_engineering("co2_capture", snapshot)
    if capture["status"] != "ready":
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"scope": "Boundary-explicit carbon accounting", "calculation_version": "phase3-carbon-1.0"},
            "results": {},
            "missing_inputs": sorted(set(capture["missing_inputs"] + ["carbon_accounting.boundary"])),
            "warnings": ["Carbon accounting requires the steady-state process capture calculation and an explicit system boundary."],
        }
    boundary = str(carbon.get("boundary") or "").strip()
    if not boundary:
        missing.append("carbon_accounting.boundary")

    captured_kg_s = _number(capture["results"]["captured_co2_mass_flow_kg_s"])
    capture_result = calculate_engineering("co2_capture", snapshot)
    entered_kg_s = _number(capture_result["results"]["inlet_co2_mass_flow_kg_s"])
    residual_kg_s = _number(capture_result["results"]["outlet_co2_mass_flow_kg_s"])

    source_categories = ["energy_related", "transport"]
    emissions_kg_s = 0.0
    breakdown: dict[str, float] = {}
    for category in source_categories:
        item = carbon.get(category)
        if item is None:
            if category == "transport":
                continue
            missing.append(f"carbon_accounting.{category}")
            continue
        number = _number(item.get("value")) if isinstance(item, dict) else None
        unit = str(item.get("unit") or "").strip().casefold()
        source = str(item.get("source") or item.get("source_reference") or "").strip()
        if number is None or number < 0 or unit not in {"kg co2/s", "kg_co2/s"} or not source:
            missing.append(f"carbon_accounting.{category}.value/unit/source")
        else:
            emissions_kg_s += number
            breakdown[category] = number

    baseline = carbon.get("baseline")
    baseline_kg_s = _number(baseline.get("value")) if isinstance(baseline, dict) else None
    baseline_source = str(baseline.get("source") or baseline.get("source_reference") or "").strip() if isinstance(baseline, dict) else ""
    baseline_unit = str(baseline.get("unit") or "").strip().casefold() if isinstance(baseline, dict) else ""
    if baseline_kg_s is None or baseline_kg_s < 0 or baseline_unit not in {"kg co2/s", "kg_co2/s"} or baseline_source == "":
        missing.append("carbon_accounting.baseline.value/unit/source")

    storage = carbon.get("storage_or_utilization_fraction")
    storage_fraction = _number(storage.get("value")) if isinstance(storage, dict) else None
    storage_source = str(storage.get("source") or storage.get("source_reference") or "").strip() if isinstance(storage, dict) else ""
    if storage_fraction is None or storage_fraction < 0 or storage_fraction > 1 or storage_source == "":
        missing.append("carbon_accounting.storage_or_utilization_fraction.value/source")

    if missing:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"scope": boundary or "unspecified", "calculation_version": "phase3-carbon-1.0"},
            "results": {},
            "missing_inputs": sorted(set(missing)),
            "warnings": ["Captured CO2 is not assumed to be avoided until boundary allocations and baseline emissions are explicit."],
        }

    stored_or_utilized = captured_kg_s * storage_fraction
    net_avoided = baseline_kg_s - residual_kg_s - emissions_kg_s
    captured_tonne_h = captured_kg_s * 3600.0 / 1000.0
    avoided_tonne_h = net_avoided * 3600.0 / 1000.0
    specific_captured = (emissions_kg_s / captured_kg_s * 1000.0) if captured_kg_s > 0 else None
    specific_avoided = (emissions_kg_s / max(net_avoided, 1e-12) * 1000.0) if net_avoided > 0 else None
    attributable_emissions = emissions_kg_s
    net_avoidance_ratio = (net_avoided / captured_kg_s) if captured_kg_s > 0 else None
    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {
            "scope": boundary,
            "equation": "net_avoided = baseline - residual direct emissions - processing and transport emissions",
            "calculation_version": "phase3-carbon-1.0",
        },
        "results": {
            "gross_co2_captured_kg_s": captured_kg_s,
            "direct_process_emissions_kg_s": residual_kg_s,
            "indirect_electricity_emissions_kg_s": breakdown.get("energy_related", 0.0),
            "thermal_utility_emissions_kg_s": breakdown.get("thermal", 0.0),
            "other_attributable_emissions_kg_s": breakdown.get("other", 0.0),
            "co2_entering_kg_s": entered_kg_s,
            "co2_captured_kg_s": captured_kg_s,
            "co2_recovered_or_utilized_kg_s": stored_or_utilized,
            "co2_residual_kg_s": residual_kg_s,
            "emissions_kg_s": emissions_kg_s,
            "emissions_breakdown": breakdown,
            "net_avoided_co2_kg_s": net_avoided,
            "net_avoidance_ratio": net_avoidance_ratio,
            "captured_co2_tonne_h": captured_tonne_h,
            "net_avoided_co2_tonne_h": avoided_tonne_h,
            "specific_emissions_per_tonne_captured": specific_captured,
            "specific_emissions_per_tonne_avoided": specific_avoided,
        },
        "missing_inputs": [],
        "warnings": [
            "Lifecycle assessment is not claimed unless the full lifecycle boundary and upstream/downstream factors are supplied.",
            "Negative net avoided emissions require review and are not reset to zero.",
        ],
    }


def calculate_phase3_mass_balance(payload: dict[str, Any], scenario_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    snapshot = deepcopy(scenario_snapshot or payload.get("scenario_snapshot") or {})
    capture = calculate_engineering("co2_capture", snapshot)
    carbon = _dict(_dict(payload).get("carbon_accounting"))
    missing: list[str] = []
    if capture["status"] != "ready":
        missing.extend(capture["missing_inputs"])

    inlet = _number(carbon.get("inlet_co2_mass_flow_kg_s"))
    captured = _number(carbon.get("captured_co2_mass_flow_kg_s"))
    product = _number(carbon.get("product_co2_mass_flow_kg_s"))
    capture_fraction = _number(carbon.get("capture_fraction"))

    if capture["status"] == "ready":
        inlet = inlet if inlet is not None else _number(capture["results"]["inlet_co2_mass_flow_kg_s"])
        captured = captured if captured is not None else _number(capture["results"]["captured_co2_mass_flow_kg_s"])
        capture_fraction = capture_fraction if capture_fraction is not None else _number(capture["results"]["capture_fraction"])
    if capture_fraction is not None and inlet is not None:
        captured = inlet * capture_fraction
    if product is None:
        product = captured

    if inlet is None or inlet <= 0:
        missing.append("carbon_accounting.inlet_co2_mass_flow_kg_s")
    if capture_fraction is not None and not math.isfinite(capture_fraction):
        missing.append("carbon_accounting.capture_fraction")
    elif capture_fraction is not None and (capture_fraction < 0 or capture_fraction > 1):
        missing.append("carbon_accounting.capture_fraction.out_of_range")
    if captured is not None and captured < 0:
        missing.append("carbon_accounting.captured_co2_mass_flow_kg_s")
    if product is not None and product < 0:
        missing.append("carbon_accounting.product_co2_mass_flow_kg_s")
    if inlet is not None and captured is not None and captured > inlet:
        missing.append("carbon_accounting.captured_co2_mass_flow_exceeds_inlet")
    if inlet is not None and product is not None and product > captured if captured is not None else False:
        missing.append("carbon_accounting.product_co2_mass_flow_exceeds_captured")

    if missing:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"scope": "CO2 mass balance", "calculation_version": "phase3-mass-balance-1.0"},
            "results": {},
            "missing_inputs": sorted(set(missing)),
            "warnings": ["No invalid flow or fraction was clipped."],
        }

    if captured is None:
        missing.append("carbon_accounting.captured_co2_mass_flow")
    uncaptured = inlet - captured
    product = captured if product is None else product
    recovery = product / inlet if inlet > 0 else None
    residual = abs(captured + uncaptured - inlet)
    closure = ((captured + uncaptured) / inlet * 100.0) if inlet > 0 else None
    if residual > 1e-9:
        missing.append("carbon_accounting.mass_balance_closure")
    if missing:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"scope": "CO2 mass balance", "calculation_version": "phase3-mass-balance-1.0"},
            "results": {},
            "missing_inputs": sorted(set(missing)),
            "warnings": ["Mass balance did not close within 1e-9 kg/s."],
        }
    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {
            "scope": "Steady-state single-pass CO2 mass balance",
            "capture_equation": "captured_CO2 = inlet_CO2 * capture_fraction",
            "recovery_equation": "recovery_fraction = product_CO2 / inlet_CO2",
            "calculation_version": "phase3-mass-balance-1.0",
        },
        "results": {
            "inlet_co2_mass_flow_kg_s": inlet,
            "captured_co2_mass_flow_kg_s": captured,
            "uncaptured_co2_mass_flow_kg_s": uncaptured,
            "product_co2_mass_flow_kg_s": product,
            "capture_fraction": capture_fraction,
            "recovery_fraction": recovery,
            "mass_balance_residual_kg_s": residual,
            "balance_closure_percent": closure,
        },
        "missing_inputs": [],
        "warnings": ["Capture fraction and recovery fraction are distinct: recovery uses product flow divided by inlet flow."],
    }


def calculate_energy_phase3(payload: dict[str, Any], scenario_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    snapshot = deepcopy(scenario_snapshot or payload.get("scenario_snapshot") or {})
    energy = _dict(_dict(payload).get("energy"))
    missing: list[str] = []
    capture = calculate_engineering("co2_capture", snapshot)
    if capture["status"] != "ready":
        missing.extend(capture["missing_inputs"])
        captured = None
    else:
        captured = _number(capture["results"]["captured_co2_mass_flow_kg_s"])

    operating_hours = _number(energy.get("operating_hours_per_year"))
    if operating_hours is None or operating_hours <= 0 or operating_hours > 8784:
        missing.append("energy.operating_hours_per_year")

    converted: dict[str, float] = {}
    for name in ("electricity_kwh", "thermal_mj", "heating_duty_kw", "cooling_duty_kw", "regeneration_energy_gj"):
        item = energy.get(name)
        number = _number(item.get("value")) if isinstance(item, dict) else None
        unit = str(item.get("unit") or "").strip().lower() if isinstance(item, dict) else ""
        if item is not None:
            factors = {
                "electricity_kwh": {"kwh": 1.0, "mwh": 1000.0},
                "thermal_mj": {"mj": 1.0, "gj": 1000.0, "kwh": 3.6},
                "heating_duty_kw": {"kw": 1.0, "mw": 1000.0},
                "cooling_duty_kw": {"kw": 1.0, "mw": 1000.0},
                "regeneration_energy_gj": {"gj": 1.0, "mj": 0.001, "kwh": 0.0036},
            }
            factor = factors[name].get(unit)
            if number is None or number < 0 or factor is None:
                missing.append(f"energy.{name}.value/unit")
            else:
                converted[name] = number * factor

    emission_factor = _dict(energy.get("electricity_emission_factor"))
    ef_value = _number(emission_factor.get("value")) if isinstance(emission_factor, dict) else None
    ef_unit = str(emission_factor.get("unit") or "").strip().lower() if isinstance(emission_factor, dict) else ""
    ef_source = str(emission_factor.get("source") or emission_factor.get("source_reference") or "").strip() if isinstance(emission_factor, dict) else ""
    ef_geography = str(emission_factor.get("geography") or "").strip() if isinstance(emission_factor, dict) else ""
    ef_year = str(emission_factor.get("reference_year") or "").strip() if isinstance(emission_factor, dict) else ""
    ef_title = str(emission_factor.get("source_title") or emission_factor.get("source_identifier") or "").strip() if isinstance(emission_factor, dict) else ""
    ef_complete = (
        ef_value is not None
        and ef_value >= 0
        and ef_unit in {"kg_co2/kwh", "kg co2/kwh"}
        and ef_source
        and ef_geography
        and ef_year
        and ef_title
    )

    prices: dict[str, float] = {}
    for name in ("electricity_price", "heating_price", "cooling_price"):
        item = energy.get(name)
        if item is not None:
            number = _number(item.get("value")) if isinstance(item, dict) else None
            currency = str(item.get("currency") or "").strip().upper() if isinstance(item, dict) else ""
            unit = str(item.get("unit") or "").strip().lower() if isinstance(item, dict) else ""
            source = str(item.get("source") or item.get("source_reference") or "").strip() if isinstance(item, dict) else ""
            if number is None or number < 0 or not currency or not unit or not source:
                missing.append(f"energy.{name}.value/currency/unit/source")
            else:
                prices[name] = number

    if missing:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"scope": "Explicit utility accounting", "calculation_version": "phase3-energy-1.0"},
            "results": {},
            "missing_inputs": sorted(set(missing)),
            "warnings": ["No unsupported thermodynamic or utility correlation was used."],
        }

    electricity_kwh = converted.get("electricity_kwh", 0.0)
    thermal_mj = converted.get("thermal_mj", 0.0)
    heating_kw = converted.get("heating_duty_kw", 0.0)
    cooling_kw = converted.get("cooling_duty_kw", 0.0)
    captured_tonne_h = captured * 3.6 if captured is not None else None
    specific_electricity = (electricity_kwh / captured_tonne_h) if captured_tonne_h and captured_tonne_h > 0 else None
    specific_thermal = (thermal_mj / captured_tonne_h) if captured_tonne_h and captured_tonne_h > 0 else None
    annual_electricity = electricity_kwh * operating_hours
    annual_thermal = thermal_mj * operating_hours
    annual_heating_cost = heating_kw * operating_hours * prices.get("heating_price", 0.0) / 1000.0
    annual_cooling_cost = cooling_kw * operating_hours * prices.get("cooling_price", 0.0) / 1000.0
    annual_electricity_cost = annual_electricity * prices.get("electricity_price", 0.0)
    annual_emissions = annual_electricity * ef_value if ef_complete else None

    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {
            "scope": "Explicit utility and process-duty accounting",
            "annual_consumption": "rated/flow quantity * operating hours",
            "calculation_version": "phase3-energy-1.0",
        },
        "results": {
            "electricity_kwh_per_hour": electricity_kwh,
            "thermal_mj_per_hour": thermal_mj,
            "heating_duty_kw": heating_kw,
            "cooling_duty_kw": cooling_kw,
            "specific_electricity_kwh_per_tonne_captured": specific_electricity,
            "specific_thermal_mj_per_tonne_captured": specific_thermal,
            "annual_electricity_kwh": annual_electricity,
            "annual_thermal_mj": annual_thermal,
            "annual_electricity_emissions_kg_co2": annual_emissions,
            "electricity_emission_factor": {
                "status": "source_verified" if ef_complete else "missing",
                "value": ef_value,
                "unit": ef_unit or None,
                "geography": ef_geography or None,
                "reference_year": ef_year or None,
                "source_title": ef_title or None,
                "source_url_or_doi": str(emission_factor.get("source_url") or emission_factor.get("doi") or "").strip() or None,
                "user_supplied": bool(emission_factor and not ef_complete),
            },
            "annual_utility_cost": {
                "electricity": annual_electricity_cost,
                "heating": annual_heating_cost,
                "cooling": annual_cooling_cost,
                "total": annual_electricity_cost + annual_heating_cost + annual_cooling_cost,
            },
            "captured_co2_tonne_h": captured_tonne_h,
        },
        "missing_inputs": [],
        "warnings": [
            "Electricity emissions remain unavailable unless an explicit, source-backed factor is supplied.",
            "Utility rates and units are not converted across currencies.",
        ],
    }


def calculate_phase3_sensitivity(payload: dict[str, Any], scenario_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    base_payload = deepcopy(payload)
    perturbations = _dict(payload.get("perturbations"))
    supported = {
        "electricity_price", "thermal_energy_price", "operating_hours",
        "capture_fraction", "co2_inlet_flow", "adsorbent_replacement_cost",
        "capex", "discount_rate", "project_lifetime",
    }
    unsupported = sorted(set(perturbations) - supported)
    if unsupported:
        return {"status": "blocked", "input_hash": input_hash(payload), "method": {"type": "one-at-a-time", "calculation_version": "phase3-sensitivity-1.0"}, "results": {}, "missing_inputs": [f"perturbations.{name}.unsupported" for name in unsupported], "warnings": ["Only supported Phase 3 variables can be perturbed."]}

    baseline = calculate_tea(base_payload)
    baseline_carbon = calculate_carbon_accounting_phase3(base_payload, scenario_snapshot)
    baseline_energy = calculate_energy_phase3(base_payload, scenario_snapshot)
    if baseline["status"] != "ready" or baseline_carbon["status"] != "ready" or baseline_energy["status"] != "ready":
        missing = baseline["missing_inputs"] + baseline_carbon["missing_inputs"] + baseline_energy["missing_inputs"]
        return {"status": "blocked", "input_hash": input_hash(payload), "method": {"type": "one-at-a-time", "calculation_version": "phase3-sensitivity-1.0"}, "results": {}, "missing_inputs": sorted(set(missing)), "warnings": ["Sensitivity requires complete baseline carbon, energy, and TEA inputs."]}

    rows: list[dict[str, Any]] = []
    for variable, range_value in perturbations.items():
        if not isinstance(range_value, dict):
            rows.append({"parameter": variable, "status": "blocked", "missing_inputs": ["perturbations.<variable>.low/high"]})
            continue
        low = _number(range_value.get("low"))
        high = _number(range_value.get("high"))
        if low is None or high is None or low > high:
            rows.append({"parameter": variable, "status": "blocked", "missing_inputs": ["finite low/high range"]})
            continue
        evaluated: dict[str, Any] = {}
        for case_name, point in (("low", low), ("baseline", _number(range_value.get("baseline"))), ("high", high)):
            candidate = deepcopy(base_payload)
            if point is None:
                point = low if case_name == "low" else high
            tea = _dict(candidate.get("tea"))
            energy = _dict(candidate.get("energy"))
            carbon = _dict(candidate.get("carbon_accounting"))
            if variable == "electricity_price":
                tea["electricity"] = {"value": point, "currency": tea.get("currency"), "basis": "annual utility cost", "base_year": tea.get("base_year"), "source": "Sensitivity perturbation"}
            elif variable == "thermal_energy_price":
                tea["heating"] = {"value": point, "currency": tea.get("currency"), "basis": "annual utility cost", "base_year": tea.get("base_year"), "source": "Sensitivity perturbation"}
            elif variable == "operating_hours":
                tea["operating_hours_per_year"] = point
                energy["operating_hours_per_year"] = point
            elif variable == "capture_fraction":
                candidate_snapshot = deepcopy(scenario_snapshot or {})
                candidate_snapshot.setdefault("operating_overrides", {})["co2_capture_fraction"] = {"value": str(point), "unit": "fraction"}
            elif variable == "co2_inlet_flow":
                candidate_snapshot = deepcopy(scenario_snapshot or {})
                candidate_snapshot.setdefault("gas_stream", {}).setdefault("conditions", {})["gas_flow_rate"] = {"value": str(point), "unit": "kg/s"}
            elif variable == "adsorbent_replacement_cost":
                tea["adsorbent_replacement"] = {"value": point, "currency": tea.get("currency"), "basis": "annual cost", "base_year": tea.get("base_year"), "source": "Sensitivity perturbation"}
            elif variable == "capex":
                equipment = tea.get("equipment_purchase_cost")
                if isinstance(equipment, dict) and equipment:
                    first = next(iter(equipment))
                    equipment[first]["value"] = str(point)
                else:
                    tea["equipment_purchase_cost"] = {"equipment": {"value": str(point), "currency": tea.get("currency"), "basis": "installed equipment", "base_year": tea.get("base_year"), "source": "Sensitivity perturbation"}}
            elif variable == "discount_rate":
                tea["discount_rate_fraction"] = point
            elif variable == "project_lifetime":
                tea["plant_lifetime_years"] = point

            candidate_snapshot = deepcopy(scenario_snapshot or {})
            if variable == "capture_fraction":
                candidate_snapshot.setdefault("operating_overrides", {})["co2_capture_fraction"] = {"value": str(point), "unit": "fraction"}
            if variable == "co2_inlet_flow":
                candidate_snapshot.setdefault("gas_stream", {}).setdefault("conditions", {})["gas_flow_rate"] = {"value": str(point), "unit": "kg/s"}
            carbon_result = calculate_carbon_accounting_phase3(candidate, candidate_snapshot)
            energy_result = calculate_energy_phase3(candidate, candidate_snapshot)
            tea_result = calculate_tea(candidate, candidate_snapshot)
            evaluated[case_name] = {
                "status": "ready" if tea_result["status"] == "ready" and carbon_result["status"] == "ready" and energy_result["status"] == "ready" else "blocked",
                "carbon": carbon_result["results"],
                "energy": energy_result["results"],
                "tea": tea_result["results"],
                "missing_inputs": sorted(set(tea_result["missing_inputs"] + carbon_result["missing_inputs"] + energy_result["missing_inputs"])),
            }
        rows.append({"parameter": variable, "low": low, "high": high, "baseline": range_value.get("baseline"), "unit": range_value.get("unit"), "percentage_low": ((low / _number(range_value.get("baseline"))) - 1) * 100 if _number(range_value.get("baseline")) not in (None, 0) else None, "percentage_high": ((high / _number(range_value.get("baseline"))) - 1) * 100 if _number(range_value.get("baseline")) not in (None, 0) else None, "cases": evaluated})

    return {"status": "ready", "input_hash": input_hash(payload), "method": {"type": "one-at-a-time", "scope": "Complete carbon-energy-TEA recalculation", "calculation_version": "phase3-sensitivity-1.0"}, "results": {"baseline": {"carbon": baseline_carbon["results"], "energy": baseline_energy["results"], "tea": baseline["results"]}, "parameters": rows}, "missing_inputs": [], "warnings": ["OAT sensitivity does not claim global optimization or correlated-parameter effects."]}
