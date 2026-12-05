from __future__ import annotations

import hashlib
import json
import math
from copy import deepcopy
from decimal import Decimal
from typing import Any

import numpy as np

from backend.app.services.engineering import calculate_engineering
from backend.app.services.engineering_data_access import eligible_imported_phase3_defaults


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


def _npv(initial_investment: float, annual_cash_flow: float, discount: float, lifetime: int) -> float:
    npv = -initial_investment
    for year in range(1, lifetime + 1):
        npv += annual_cash_flow / ((1.0 + discount) ** year)
    return npv


def _irr(initial_investment: float, annual_cash_flow: float, lifetime: int) -> float | None:
    if initial_investment <= 0 or annual_cash_flow <= 0:
        return None

    def npv_for(rate: float) -> float:
        return _npv(initial_investment, annual_cash_flow, rate, lifetime)

    low, high = -0.999, 10.0
    for _ in range(200):
        mid = (low + high) / 2.0
        if npv_for(mid) > 0:
            low = mid
        else:
            high = mid
        if abs(high - low) < 1e-8:
            break
    return (low + high) / 2.0


def _payback(initial_investment: float, annual_cash_flow: float) -> float | None:
    if annual_cash_flow <= 0:
        return None
    return initial_investment / annual_cash_flow


def _break_even_quantity(
    fixed_annual_cost: float,
    contribution_margin_per_tonne: float | None,
) -> float | None:
    if contribution_margin_per_tonne is None or contribution_margin_per_tonne <= 0:
        return None
    return fixed_annual_cost / contribution_margin_per_tonne

def _allows_project_assumptions(snapshot: dict[str, Any]) -> bool:
    if not isinstance(snapshot, dict):
        return False
    if "project_engineering_basis" not in snapshot and "project_id" not in snapshot:
        return False
    source = snapshot.get("source")
    if not isinstance(source, dict):
        return True
    metadata = source.get("metadata_values")
    if not isinstance(metadata, dict):
        return True
    return "annual_co2_emissions" in metadata or "annual_operating_hours" in metadata


def _phase3_defaults(snapshot: dict[str, Any], phase: str) -> dict[str, Any]:
    imported = _dict(snapshot.get("imported_workbook_inputs"))
    imported_defaults = eligible_imported_phase3_defaults(imported)
    project_basis = _dict(snapshot.get("project_engineering_basis"))
    project_defaults = _dict(_dict(project_basis.get("phase3_defaults")).get(phase))
    assumptions: dict[str, Any] = {}
    allow_project_assumptions = _allows_project_assumptions(snapshot)
    if phase == "energy" and allow_project_assumptions:
        assumptions = {
            "operating_hours_per_year": 8000,
            "specific_electricity_kwh_per_tonne_captured": {
                "value": 100.0,
                "unit": "kWh/t CO2 captured",
                "source": "Engineering assumption for preliminary TSA capture-island screening",
                "source_reference": "Engineering assumption for preliminary TSA capture-island screening",
                "data_classification": "engineering_assumption",
                "basis": "Preliminary TSA blower and product-compression electricity",
            },
            "specific_thermal_mj_per_tonne_captured": {
                "value": 3500.0,
                "unit": "MJ/t CO2 captured",
                "source": "Engineering assumption for preliminary TSA thermal regeneration",
                "source_reference": "Engineering assumption for preliminary TSA thermal regeneration",
                "data_classification": "engineering_assumption",
                "basis": "Preliminary TSA desorption duty",
            },
            "electricity_price": {
                "value": 0.10,
                "unit": "USD/kWh",
                "currency": "USD",
                "source": "Engineering assumption for preliminary cement-industry screening",
                "source_reference": "Engineering assumption for preliminary cement-industry screening",
                "data_classification": "engineering_assumption",
                "basis": "Representative industrial electricity tariff",
            },
            "heating_price": {
                "value": 5.0,
                "unit": "USD/GJ",
                "currency": "USD",
                "source": "Engineering assumption for preliminary cement-industry screening",
                "source_reference": "Engineering assumption for preliminary cement-industry screening",
                "data_classification": "engineering_assumption",
                "basis": "Representative industrial heat tariff",
            },
            "electricity_emission_factor": {
                "value": 0.386,
                "unit": "kg CO2/kWh",
                "source": "Engineering assumption pending a project-specific grid factor",
                "source_reference": "Engineering assumption pending a project-specific grid factor",
                "source_title": "Representative grid electricity emission factor",
                "geography": "Project default, unspecified grid",
                "reference_year": "2026",
                "data_classification": "engineering_assumption",
            },
        }
    elif phase == "tea" and allow_project_assumptions:
        assumptions = {
            "currency": "USD",
            "base_year": "2026",
            "plant_lifetime_years": 20,
            "operating_hours_per_year": 8000,
            "discount_rate_fraction": 0.08,
            "total_installed_capex": {
                "value": 150_000_000.0,
                "unit": "USD",
                "currency": "USD",
                "base_year": "2026",
                "basis": "Preliminary equipment-scaled Cement Benchmark capture-island estimate",
                "source": "Engineering assumption pending vendor/equipment quotations",
                "source_reference": "Engineering assumption pending vendor/equipment quotations",
                "data_classification": "engineering_assumption",
            },
            "annual_fixed_opex": {
                "value": 6_000_000.0,
                "unit": "USD/year",
                "currency": "USD",
                "base_year": "2026",
                "basis": "Preliminary fixed OPEX equal to 4 percent of installed CAPEX",
                "source": "Engineering assumption pending site operating estimates",
                "source_reference": "Engineering assumption pending site operating estimates",
                "data_classification": "engineering_assumption",
            },
        }
    elif phase == "carbon":
        assumptions = {}
    return {
        **assumptions,
        **_dict(imported_defaults.get(phase)),
        **project_defaults,
    }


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


def _calculate_aggregate_tea(
    payload: dict[str, Any],
    snapshot: dict[str, Any],
    economics: dict[str, Any],
) -> dict[str, Any]:
    missing: list[str] = []
    warnings: list[str] = []
    currency = str(economics.get("currency") or "").strip().upper()
    base_year = str(economics.get("base_year") or "").strip()
    plant_lifetime = _number(economics.get("plant_lifetime_years"))
    operating_hours = _number(economics.get("operating_hours_per_year"))
    discount = _number(economics.get("discount_rate_fraction"))
    allow_project_assumptions = _allows_project_assumptions(snapshot)

    capture = calculate_engineering("co2_capture", snapshot)
    captured_rate_kg_s = (
        _number(capture["results"].get("captured_co2_mass_flow_kg_s"))
        if capture["status"] == "ready"
        else None
    )
    capture_hours = operating_hours or 8000.0
    annual_captured_tonnes = (
        captured_rate_kg_s * 3600.0 * capture_hours / 1000.0
        if captured_rate_kg_s is not None
        else 0.0
    )
    if allow_project_assumptions:
        if not economics.get("currency"):
            economics["currency"] = "USD"
        if not economics.get("base_year"):
            economics["base_year"] = "2026"
        if plant_lifetime is None:
            economics["plant_lifetime_years"] = 20.0
            plant_lifetime = 20.0
        if operating_hours is None:
            economics["operating_hours_per_year"] = 8000.0
            operating_hours = 8000.0
        if discount is None:
            economics["discount_rate_fraction"] = 0.08
            discount = 0.08
        estimated_capex = max(25_000_000.0, annual_captured_tonnes * 150.0)
        economics.setdefault("total_installed_capex", {
            "value": estimated_capex,
            "unit": "USD",
            "currency": "USD",
            "base_year": "2026",
            "basis": "Equipment-scaled conceptual estimate: 150 USD per annual tonne captured with a 25M USD minimum",
            "source": "Engineering assumption with preliminary equipment-based scaling",
            "source_reference": "Engineering assumption with preliminary equipment-based scaling",
            "data_classification": "engineering_assumption",
        })
        economics.setdefault("annual_fixed_opex", {
            "value": estimated_capex * 0.04,
            "unit": "USD/year",
            "currency": "USD",
            "base_year": "2026",
            "basis": "Preliminary fixed OPEX equal to 4 percent of installed CAPEX per year",
            "source": "Engineering assumption for preliminary cement-industry screening",
            "source_reference": "Engineering assumption for preliminary cement-industry screening",
            "data_classification": "engineering_assumption",
        })
        currency = str(economics.get("currency") or "").strip().upper()
        base_year = str(economics.get("base_year") or "").strip()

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

    costs: dict[str, float] = {}
    cost_provenance: dict[str, dict[str, Any]] = {}
    for key in ("total_installed_capex", "annual_fixed_opex"):
        item = economics.get(key)
        if not isinstance(item, dict):
            missing.append(f"tea.{key}")
            continue
        value = _number(item.get("value"))
        item_currency = str(item.get("currency") or currency).strip().upper()
        item_year = str(item.get("base_year") or base_year).strip()
        basis = str(item.get("basis") or "").strip()
        source = str(item.get("source") or item.get("source_reference") or "").strip()
        unit = str(item.get("unit") or "").strip().casefold().replace(" ", "")
        currency_units = {currency.casefold(), "$" if currency == "USD" else ""}
        expected_units = (
            currency_units
            if key == "total_installed_capex"
            else {f"{currency.casefold()}/year", f"{currency.casefold()}/yr"}
            | ({"$/year", "$/yr"} if currency == "USD" else set())
        )
        if value is None or value < 0:
            missing.append(f"tea.{key}.value")
        if not currency or item_currency != currency:
            missing.append(f"tea.{key}.currency")
        if not item_year:
            missing.append(f"tea.{key}.base_year")
        if not basis:
            missing.append(f"tea.{key}.basis")
        if not source:
            missing.append(f"tea.{key}.source")
        if not unit or unit not in expected_units:
            missing.append(f"tea.{key}.unit")
        if value is not None and value >= 0:
            costs[key] = value
            cost_provenance[key] = {
                "currency": item_currency,
                "base_year": item_year or None,
                "basis": basis or None,
                "source": source or None,
                "data_classification": item.get("data_classification"),
                "data_status": item.get("data_status"),
            }

    capture = calculate_engineering("co2_capture", snapshot)
    if capture["status"] != "ready":
        missing.extend(f"co2_capture.{item}" for item in capture["missing_inputs"])
        warnings.extend(capture["warnings"])
    captured_rate_kg_s = (
        _number(capture["results"].get("captured_co2_mass_flow_kg_s"))
        if capture["status"] == "ready"
        else None
    )
    if captured_rate_kg_s is None or captured_rate_kg_s <= 0:
        missing.append("tea.captured_co2_tonnes_per_year.requires_calculable_co2_capture")

    energy_inputs = {
        **_phase3_defaults(snapshot, "energy"),
        **_dict(economics.get("energy")),
    }
    if operating_hours is not None:
        energy_inputs.setdefault("operating_hours_per_year", operating_hours)
    energy_result = calculate_energy_phase3(
        {"energy": energy_inputs},
        snapshot,
    )
    energy_results = _dict(energy_result.get("results"))
    price_conversions = _dict(energy_results.get("utility_price_conversions"))
    required_utility_prices = {"electricity_price", "heating_price"}
    for price_name in sorted(required_utility_prices - set(price_conversions)):
        missing.append(f"tea.energy.{price_name}")
    for price_name in required_utility_prices & set(price_conversions):
        price = _dict(energy_inputs.get(price_name))
        price_currency = str(price.get("currency") or "").strip().upper()
        if not currency or price_currency != currency:
            missing.append(f"tea.energy.{price_name}.currency_must_match_tea_currency")
    if energy_result.get("status") != "ready":
        missing.extend(
            f"energy.{item}" for item in energy_result.get("missing_inputs", [])
        )
        warnings.extend(energy_result.get("warnings", []))
    if missing:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {
                "scope": "Aggregate installed-CAPEX, fixed-OPEX, and explicit utility TEA",
                "calculation_version": "phase3-aggregate-tea-1.0",
            },
            "results": {},
            "missing_inputs": sorted(set(missing)),
            "warnings": list(dict.fromkeys(
                warnings
                + [
                    "Aggregate TEA requires explicit cost units, currency, basis, source, base year, and calculable utility costs."
                ]
            )),
        }

    assert plant_lifetime is not None
    assert operating_hours is not None
    assert discount is not None
    annual_fixed_opex = costs["annual_fixed_opex"]
    utility_costs = _dict(energy_results.get("annual_utility_cost"))
    annual_utility_cost = sum(
        _number(utility_costs.get(name)) or 0.0
        for name in ("electricity", "heating")
    )
    annual_opex = annual_fixed_opex + annual_utility_cost
    captured_tonnes = (
        captured_rate_kg_s * 3600.0 * operating_hours / 1000.0
    )
    if captured_tonnes <= 0:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {
                "scope": "Aggregate installed-CAPEX, fixed-OPEX, and explicit utility TEA",
                "calculation_version": "phase3-aggregate-tea-1.0",
            },
            "results": {},
            "missing_inputs": ["tea.captured_co2_tonnes_per_year"],
            "warnings": ["Annual captured CO2 must be positive."],
        }

    capex = costs["total_installed_capex"]
    crf = (
        discount * (1.0 + discount) ** plant_lifetime
        / (((1.0 + discount) ** plant_lifetime) - 1.0)
        if discount > 0
        else 1.0 / plant_lifetime
    )
    annualized_capex = capex * crf
    annualized_total = annualized_capex + annual_opex
    classifications = {
        key: value.get("data_classification")
        for key, value in cost_provenance.items()
    }

    annual_revenue = _number(economics.get("annual_revenue"))
    annual_revenue_item = economics.get("annual_revenue")
    product_price = _number(economics.get("product_price_usd_per_tonne"))
    if annual_revenue is None and product_price is not None:
        annual_revenue = product_price * captured_tonnes
        annual_revenue_item = {
            "value": annual_revenue,
            "currency": currency,
            "base_year": base_year,
            "basis": "Captured tonnes times explicitly supplied product price",
            "source": "User/economic input or scenario assumption",
            "data_classification": (
                economics.get("product_price_data_classification")
                or "engineering_assumption"
            ),
        }
    annual_cash_flow = None
    npv = None
    irr = None
    payback = None
    discounted_payback = None
    roi = None
    break_even_tonnes = None
    if annual_revenue is not None:
        annual_cash_flow = annual_revenue - annual_opex
        npv = _npv(capex, annual_cash_flow, discount, int(plant_lifetime))
        irr = _irr(capex, annual_cash_flow, int(plant_lifetime))
        payback = _payback(capex, annual_cash_flow)
        discounted_cumulative = -capex
        for year in range(1, int(plant_lifetime) + 1):
            prior = discounted_cumulative
            discounted_increment = annual_cash_flow / ((1.0 + discount) ** year)
            discounted_cumulative += discounted_increment
            if discounted_payback is None and discounted_cumulative >= 0:
                discounted_payback = (
                    year - 1 + max(0.0, -prior) / discounted_increment
                    if discounted_increment > 0
                    else float(year)
                )
        roi = (
            ((annual_cash_flow * int(plant_lifetime)) - capex) / capex
            if capex > 0
            else None
        )
        break_even_tonnes = _break_even_quantity(
            annual_fixed_opex,
            product_price,
        )

    equipment_costs = economics.get("equipment_purchase_cost")
    equipment_breakdown = {}
    if isinstance(equipment_costs, dict):
        for name, item in equipment_costs.items():
            if isinstance(item, dict):
                value = _number(item.get("value"))
                if value is not None:
                    equipment_breakdown[str(name)] = value
    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {
            "scope": "Aggregate installed CAPEX plus fixed OPEX and explicitly priced electricity/heating",
            "annualized_capex": "CRF * total installed CAPEX; no additional installation factor is applied",
            "annual_utility_cost": "Existing Phase 3 energy calculation using scenario capture rate and explicit utility prices",
            "cost_per_tonne": "annualized total cost / scenario-derived annual captured CO2",
            "calculation_version": "phase3-aggregate-tea-1.0",
        },
        "results": {
            "currency": currency,
            "base_year": base_year,
            "total_installed_capex": capex,
            "annual_fixed_opex": annual_fixed_opex,
            "annual_utility_cost": annual_utility_cost,
            "annual_opex": annual_opex,
            "annualized_capex": annualized_capex,
            "total_annualized_cost": annualized_total,
            "captured_co2_tonnes_per_year": captured_tonnes,
            "cost_per_tonne_captured": annualized_total / captured_tonnes,
            "discount_rate_fraction": discount,
            "project_lifetime_years": plant_lifetime,
            "opex_breakdown": {
                "fixed": annual_fixed_opex,
                "electricity": _number(utility_costs.get("electricity")) or 0.0,
                "heating": _number(utility_costs.get("heating")) or 0.0,
            },
            "equipment_purchase_cost_breakdown": equipment_breakdown,
            "annual_revenue": annual_revenue,
            "annual_cash_flow": annual_cash_flow,
            "npv": npv,
            "irr_fraction": irr,
            "roi_fraction": roi,
            "payback_years": payback,
            "discounted_payback_years": discounted_payback,
            "break_even_captured_tonnes_per_year": break_even_tonnes,
            "break_even_status": (
                "calculated"
                if break_even_tonnes is not None
                else "requires_product_price_and_fixed_opex"
            ),
            "revenue_assumption": annual_revenue_item if annual_revenue is not None else None,
            "cost_provenance": cost_provenance,
            "cost_data_classifications": classifications,
            "energy_calculation": {
                "status": energy_result["status"],
                "results": energy_results,
                "missing_inputs": energy_result["missing_inputs"],
            },
        },
        "missing_inputs": [],
        "warnings": list(dict.fromkeys([
            "Preliminary aggregate TEA only; no cost escalation, equipment-cost correlation, or additional installation factor is applied.",
            "Workbook values retain their original classification and are not independently validated by this calculation.",
            *energy_result.get("warnings", []),
        ])),
    }


def calculate_tea(payload: dict[str, Any], scenario_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    snapshot = deepcopy(scenario_snapshot or payload.get("scenario_snapshot") or {})
    analysis = _dict(payload)
    tea = {
        **_phase3_defaults(snapshot, "tea"),
        **_dict(analysis.get("tea")),
    }
    economics = _dict(tea)
    if (
        "total_installed_capex" in economics
        or "annual_fixed_opex" in economics
    ):
        return _calculate_aggregate_tea(payload, snapshot, economics)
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
    indirect_factor = economics.get("indirect_cost_factor")
    indirect = _number(indirect_factor.get("value")) if isinstance(indirect_factor, dict) else None
    installation_source = str(installation_factor.get("source") or installation_factor.get("source_reference") or "").strip() if isinstance(installation_factor, dict) else ""
    contingency_source = str(contingency_factor.get("source") or contingency_factor.get("source_reference") or "").strip() if isinstance(contingency_factor, dict) else ""
    if installation is None or installation < 0 or not installation_source:
        missing.append("tea.installation_factor")
    if contingency is not None and (contingency < 0 or not contingency_source):
        missing.append("tea.contingency_factor.value")
    if contingency is None:
        contingency = 0.0
    indirect_source = str(indirect_factor.get("source") or indirect_factor.get("source_reference") or "").strip() if isinstance(indirect_factor, dict) else ""
    if indirect is None:
        indirect = 0.0
    elif indirect < 0 or not indirect_source:
        missing.append("tea.indirect_cost_factor")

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
    total_installed += total_installed * indirect
    total_installed += total_installed * contingency
    crf = discount * (1.0 + discount) ** plant_lifetime / (((1.0 + discount) ** plant_lifetime) - 1.0) if discount > 0 else 1.0 / plant_lifetime
    annualized_capex = total_installed * crf
    annualized_total = annualized_capex + annual_opex
    cost_per_tonne = annualized_total / captured_tonnes

    annual_cash_flow = economics.get("annual_net_cash_flow")
    cash_flow = _number(annual_cash_flow.get("value")) if isinstance(annual_cash_flow, dict) else None
    if cash_flow is None:
        annual_revenue = _number(economics.get("annual_revenue"))
        if annual_revenue is None:
            product_price = _number(economics.get("product_price_usd_per_tonne"))
            if product_price is not None:
                annual_revenue = product_price * captured_tonnes
        if annual_revenue is not None:
            cash_flow = annual_revenue - annual_opex
            annual_cash_flow = {
                "value": cash_flow,
                "currency": currency,
                "base_year": base_year,
                "basis": "Annual revenue minus annual OPEX",
                "source": "Derived TEA result",
                "data_classification": "calculated",
            }
    cash_valid = cash_flow is not None and isinstance(annual_cash_flow, dict)
    npv: float | None = None
    irr: float | None = None
    payback: float | None = None
    discounted_payback: float | None = None
    roi: float | None = None
    if cash_valid:
        npv = -total_installed
        cumulative = -total_installed
        discounted_cumulative = -total_installed
        for year in range(1, int(plant_lifetime) + 1):
            npv += cash_flow / ((1.0 + discount) ** year)
            prior = cumulative
            cumulative += cash_flow
            if payback is None and cumulative >= 0:
                payback = year - 1 + max(0.0, -prior) / cash_flow if cash_flow > 0 else float(year)
            discounted_prior = discounted_cumulative
            discounted_cumulative += cash_flow / ((1.0 + discount) ** year)
            if discounted_payback is None and discounted_cumulative >= 0:
                discounted_increment = cash_flow / ((1.0 + discount) ** year)
                discounted_payback = year - 1 + max(0.0, -discounted_prior) / discounted_increment if discounted_increment > 0 else float(year)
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
    product_price = _number(economics.get("product_price_usd_per_tonne"))
    fixed_opex = opex_breakdown.get("maintenance", 0.0) + opex_breakdown.get("labor", 0.0) + opex_breakdown.get("adsorbent_replacement", 0.0)
    break_even_tonnes = _break_even_quantity(fixed_opex, product_price)
    results: dict[str, Any] = {
        "currency": currency,
        "base_year": base_year,
        "equipment_purchase_cost": purchase_cost,
        "installation_factor": installation,
        "indirect_cost_factor": indirect,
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
        "discounted_payback_years": discounted_payback,
        "annual_cash_flow": cash_flow,
        "break_even_captured_tonnes_per_year": break_even_tonnes,
        "break_even_status": (
            "calculated"
            if break_even_tonnes is not None
            else "requires_product_price_and_fixed_opex"
        ),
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
    carbon = dict(carbon)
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
    allow_project_assumptions = _allows_project_assumptions(snapshot)
    if allow_project_assumptions:
        carbon.setdefault("boundary", "capture island plus attributable electricity and direct process emissions")
    if allow_project_assumptions and "baseline" not in carbon:
        source = snapshot.get("source") if isinstance(snapshot.get("source"), dict) else {}
        metadata = source.get("metadata_values") if isinstance(source.get("metadata_values"), dict) else {}
        annual = metadata.get("annual_co2_emissions") if isinstance(metadata.get("annual_co2_emissions"), dict) else None
        baseline_value = _number(annual.get("value")) if isinstance(annual, dict) else None
        unit = str(annual.get("unit") or "").strip().lower() if isinstance(annual, dict) else ""
        if baseline_value is not None and "ton" in unit:
            baseline_kg_s = baseline_value * 1000.0 / (8000.0 * 3600.0)
        elif baseline_value is not None and "kg" in unit:
            baseline_kg_s = baseline_value / (8000.0 * 3600.0)
        else:
            inlet_fallback = _number(capture["results"].get("inlet_co2_mass_flow_kg_s"))
            baseline_kg_s = inlet_fallback if inlet_fallback is not None else 0.0
        carbon["baseline"] = {
            "value": baseline_kg_s,
            "unit": "kg CO2/s",
            "source": "Uploaded cement benchmark annual CO2 emissions or preliminary inlet CO2 fallback",
            "source_reference": "Uploaded cement benchmark annual CO2 emissions or preliminary inlet CO2 fallback",
            "data_classification": "calculated" if baseline_value is not None else "engineering_assumption",
        }
    if allow_project_assumptions:
        carbon.setdefault("storage_or_utilization_fraction", {
            "value": 1.0,
            "source": "Engineering assumption: captured CO2 is accounted as recovered or utilized within the stated capture-island boundary",
            "source_reference": "Engineering assumption: captured CO2 is accounted as recovered or utilized within the stated capture-island boundary",
            "data_classification": "engineering_assumption",
        })
    energy_related_missing: str | None = None
    if "energy_related" not in carbon:
        energy_inputs = {
            **_phase3_defaults(snapshot, "energy"),
            **_dict(carbon.get("energy")),
        }
        factor = _dict(energy_inputs.get("electricity_emission_factor"))
        if energy_inputs:
            energy_result = calculate_energy_phase3(
                {"energy": energy_inputs},
                snapshot,
            )
            energy_results = _dict(energy_result.get("results"))
            annual_emissions = _number(
                energy_results.get("annual_electricity_emissions_kg_co2")
            )
            operating_hours = _number(energy_inputs.get("operating_hours_per_year"))
            factor_status = _dict(energy_results.get("electricity_emission_factor"))
            if (
                energy_result.get("status") == "ready"
                and annual_emissions is not None
                and annual_emissions >= 0
                and operating_hours is not None
                and operating_hours > 0
                and factor_status.get("status") == "source_verified"
            ):
                carbon["energy_related"] = {
                    "value": annual_emissions / (operating_hours * 3600.0),
                    "unit": "kg CO2/s",
                    "source": factor.get("source") or factor.get("source_reference"),
                    "data_classification": factor.get("data_classification"),
                    "calculation": "Annual electricity CO2 emissions / stated operating seconds per year",
                }
            elif str(factor.get("unit") or "").strip().casefold().replace(" ", "") in {
                "kgco2e/kwh",
                "kgco₂e/kwh",
            }:
                energy_related_missing = (
                    "carbon_accounting.energy_related.requires_co2_factor_not_co2e"
                )
            elif factor:
                energy_related_missing = (
                    "carbon_accounting.energy_related.requires_source_verified_electricity_factor"
                )

    boundary = str(carbon.get("boundary") or "").strip()
    if not boundary:
        missing.append("carbon_accounting.boundary")

    captured_kg_s = _number(capture["results"]["captured_co2_mass_flow_kg_s"])
    capture_result = calculate_engineering("co2_capture", snapshot)
    entered_kg_s = _number(capture_result["results"]["inlet_co2_mass_flow_kg_s"])
    residual_kg_s = _number(capture_result["results"]["outlet_co2_mass_flow_kg_s"])

    source_categories = [
        "energy_related",
        "thermal",
        "fuel",
        "auxiliary",
        "transport",
        "storage",
        "utilization",
        "other",
    ]
    emissions_kg_s = 0.0
    breakdown: dict[str, float] = {}
    for category in source_categories:
        item = carbon.get(category)
        if item is None:
            if category in {"transport", "thermal", "fuel", "auxiliary", "storage", "utilization", "other"}:
                continue
            missing.append(
                energy_related_missing
                if category == "energy_related" and energy_related_missing
                else f"carbon_accounting.{category}"
            )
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
            "fuel_emissions_kg_s": breakdown.get("fuel", 0.0),
            "auxiliary_utility_emissions_kg_s": breakdown.get("auxiliary", 0.0),
            "transport_emissions_kg_s": breakdown.get("transport", 0.0),
            "storage_emissions_kg_s": breakdown.get("storage", 0.0),
            "utilization_emissions_kg_s": breakdown.get("utilization", 0.0),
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
    energy = {
        **_phase3_defaults(snapshot, "energy"),
        **_dict(_dict(payload).get("energy")),
    }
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
    specific_conversions: dict[str, dict[str, Any]] = {}
    specific_inputs = {
        "specific_electricity_kwh_per_tonne_captured": (
            "electricity_kwh",
            "electricity_kwh",
            {
                "kwh/t co2 captured": 1.0,
                "kwh/t co2": 1.0,
                "kwh/tonne co2 captured": 1.0,
                "mwh/t co2 captured": 1000.0,
            },
        ),
        "specific_thermal_mj_per_tonne_captured": (
            "thermal_mj",
            "thermal_mj",
            {
                "mj/t co2 captured": 1.0,
                "gj/t co2 captured": 1000.0,
                "mj/tonne co2 captured": 1.0,
                "gj/tonne co2 captured": 1000.0,
                "kwh/t co2 captured": 3.6,
            },
        ),
    }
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

    captured_tonne_h = captured * 3.6 if captured is not None else None
    for input_name, (output_name, direct_name, unit_factors) in specific_inputs.items():
        item = energy.get(input_name)
        if item is None:
            continue
        if energy.get(direct_name) is not None:
            missing.append(f"energy.{direct_name}_or_{input_name}.exclusive")
            continue
        number = _number(item.get("value")) if isinstance(item, dict) else None
        unit = str(item.get("unit") or "").strip().lower() if isinstance(item, dict) else ""
        factor = unit_factors.get(unit)
        if number is None or number < 0 or factor is None:
            missing.append(f"energy.{input_name}.value/unit")
            continue
        if captured_tonne_h is None or captured_tonne_h <= 0:
            missing.append(f"energy.{input_name}.requires_calculable_captured_co2_rate")
            continue
        specific_value = number * factor
        hourly_value = specific_value * captured_tonne_h
        converted[output_name] = hourly_value
        specific_conversions[input_name] = {
            "original_value": item.get("value"),
            "original_unit": item.get("unit"),
            "converted_value": specific_value,
            "converted_unit": (
                "kWh/t CO2 captured"
                if output_name == "electricity_kwh"
                else "MJ/t CO2 captured"
            ),
            "captured_co2_tonne_h": captured_tonne_h,
            "derived_hourly_value": hourly_value,
            "derived_hourly_unit": (
                "kWh/h" if output_name == "electricity_kwh" else "MJ/h"
            ),
            "source": item.get("source") or item.get("source_reference"),
            "data_classification": item.get("data_classification"),
        }

    if "thermal_mj" in converted:
        if energy.get("heating_duty_kw") is None:
            converted["heating_duty_kw"] = converted["thermal_mj"] / 3.6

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
    price_conversions: dict[str, dict[str, Any]] = {}
    for name in ("electricity_price", "heating_price", "cooling_price"):
        item = energy.get(name)
        if item is not None:
            number = _number(item.get("value")) if isinstance(item, dict) else None
            currency = str(item.get("currency") or "").strip().upper() if isinstance(item, dict) else ""
            unit = str(item.get("unit") or "").strip().lower() if isinstance(item, dict) else ""
            source = str(item.get("source") or item.get("source_reference") or "").strip() if isinstance(item, dict) else ""
            normalized_unit = unit.replace(" ", "")
            unit_currency, separator, denominator = normalized_unit.partition("/")
            price_factors = {"kwh": 1.0, "mwh": 0.001, "gj": 0.0036}
            factor = price_factors.get(denominator)
            unit_currency = "usd" if unit_currency == "$" and currency == "USD" else unit_currency
            if (
                number is None
                or number < 0
                or not currency
                or not source
                or not separator
                or unit_currency.upper() != currency
                or factor is None
            ):
                missing.append(f"energy.{name}.value/currency/unit/source")
            else:
                prices[name] = number * factor
                price_conversions[name] = {
                    "original_value": item.get("value"),
                    "original_unit": item.get("unit"),
                    "converted_value": prices[name],
                    "converted_unit": f"{currency}/kWh",
                    "source": source,
                    "data_classification": item.get("data_classification"),
                }

    if missing:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"scope": "Explicit utility accounting", "calculation_version": "phase3-energy-1.1"},
            "results": {},
            "missing_inputs": sorted(set(missing)),
            "warnings": ["No unsupported thermodynamic or utility correlation was used."],
        }

    electricity_kwh = converted.get("electricity_kwh", 0.0)
    thermal_mj = converted.get("thermal_mj", 0.0)
    heating_kw = converted.get("heating_duty_kw", 0.0)
    cooling_kw = converted.get("cooling_duty_kw", 0.0)
    specific_electricity = (electricity_kwh / captured_tonne_h) if captured_tonne_h and captured_tonne_h > 0 else None
    specific_thermal = (thermal_mj / captured_tonne_h) if captured_tonne_h and captured_tonne_h > 0 else None
    annual_electricity = electricity_kwh * operating_hours
    annual_thermal = thermal_mj * operating_hours
    annual_heating_cost = heating_kw * operating_hours * prices.get("heating_price", 0.0)
    annual_cooling_cost = cooling_kw * operating_hours * prices.get("cooling_price", 0.0)
    annual_electricity_cost = annual_electricity * prices.get("electricity_price", 0.0)
    electricity_consumption_supplied = "electricity_kwh" in converted
    annual_emissions = (
        annual_electricity * ef_value
        if ef_complete and electricity_consumption_supplied
        else None
    )

    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {
            "scope": "Explicit utility and process-duty accounting",
            "annual_consumption": "rated/flow quantity * operating hours",
            "calculation_version": "phase3-energy-1.1",
        },
        "results": {
            "electricity_kwh_per_hour": electricity_kwh,
            "thermal_mj_per_hour": thermal_mj,
            "heating_duty_kw": heating_kw,
            "cooling_duty_kw": cooling_kw,
            "specific_electricity_kwh_per_tonne_captured": specific_electricity,
            "specific_thermal_mj_per_tonne_captured": specific_thermal,
            "specific_energy_conversions": specific_conversions,
            "annual_electricity_kwh": annual_electricity,
            "annual_thermal_mj": annual_thermal,
            "utility_price_conversions": price_conversions,
            "annual_electricity_emissions_kg_co2": annual_emissions,
            "electricity_emissions_status": (
                "ready"
                if annual_emissions is not None
                else "missing_electricity_consumption"
                if ef_complete and not electricity_consumption_supplied
                else "missing_source_verified_factor"
            ),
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
            "Electricity emissions require both explicit electricity consumption and a source-backed CO2 emission factor.",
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
                aggregate_capex = tea.get("total_installed_capex")
                equipment = tea.get("equipment_purchase_cost")
                if isinstance(aggregate_capex, dict):
                    aggregate_capex["value"] = str(point)
                elif isinstance(equipment, dict) and equipment:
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
