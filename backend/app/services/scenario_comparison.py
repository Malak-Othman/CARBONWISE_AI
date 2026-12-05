from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.services.engineering import calculate_engineering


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


def _basis_fields(snapshot: dict[str, Any]) -> dict[str, Any]:
    overrides = snapshot.get("operating_overrides")
    overrides = overrides if isinstance(overrides, dict) else {}
    analysis = snapshot.get("analysis_inputs")
    analysis = analysis if isinstance(analysis, dict) else {}
    economics = analysis.get("economics")
    economics = economics if isinstance(economics, dict) else {}
    stream = snapshot.get("gas_stream")
    stream = stream if isinstance(stream, dict) else {}
    conditions = stream.get("conditions")
    conditions = conditions if isinstance(conditions, dict) else {}
    flow = conditions.get("gas_flow_rate")
    flow = flow if isinstance(flow, dict) else {}
    hours = _item(overrides, "operating_hours_per_year")
    return {
        "feed_flow": _decimal(flow.get("value")),
        "feed_unit": str(flow.get("unit") or "").strip(),
        "operating_hours": _decimal(hours.get("value")),
        "operating_hours_unit": str(hours.get("unit") or "h/year").strip(),
        "currency": str(economics.get("currency") or "").strip().upper(),
        "cost_year": str(economics.get("cost_year") or economics.get("base_year") or "").strip(),
        "capture_boundary": str(
            economics.get("capture_boundary")
            or snapshot.get("capture_boundary")
            or "gross_captured"
        ).strip(),
        "composition_basis": str(stream.get("composition_basis") or "").strip().casefold(),
    }


def _common_basis(scenarios: list[dict[str, Any]]) -> dict[str, Any]:
    invalid: list[str] = []
    warnings: list[str] = []
    if len(scenarios) < 2:
        invalid.append("At least two scenarios are required.")
        return {"valid": False, "invalid": invalid, "warnings": warnings}

    keys = (
        "feed_flow",
        "feed_unit",
        "operating_hours",
        "operating_hours_unit",
        "currency",
        "cost_year",
        "capture_boundary",
        "composition_basis",
    )
    labels = {
        "feed_flow": "feed flow",
        "feed_unit": "feed-flow unit",
        "operating_hours": "operating hours",
        "operating_hours_unit": "operating-hours unit",
        "currency": "currency",
        "cost_year": "cost year",
        "capture_boundary": "capture boundary",
        "composition_basis": "composition basis",
    }
    for key in keys:
        values = {str(scenario["basis"].get(key) or "") for scenario in scenarios}
        if len(values) > 1:
            invalid.append(
                f"Inconsistent {labels[key]}: " + ", ".join(sorted(values))
            )

    for scenario in scenarios:
        basis = scenario["basis"]
        if basis["feed_flow"] is None or not basis["feed_unit"]:
            invalid.append(
                f"{scenario['name']}: feed flow/unit is missing."
            )
        if basis["operating_hours"] is None:
            invalid.append(
                f"{scenario['name']}: operating hours are missing."
            )
        if basis["composition_basis"] not in {"wet", "dry"}:
            invalid.append(
                f"{scenario['name']}: wet/dry composition basis is missing."
            )

    return {
        "valid": not invalid,
        "invalid": invalid,
        "warnings": warnings,
    }


METRIC_RULES = (
    ("co2_feed_molar_flow_kmol_s", "CO2 feed molar flow", "kmol/s", "context"),
    ("co2_feed_mass_flow_kg_s", "CO2 feed mass flow", "kg/s", "context"),
    ("captured_co2_tonne_h", "Gross captured CO2", "t/h", "max"),
    ("residual_co2_tonne_h", "Residual CO2", "t/h", "min"),
    ("reboiler_duty_gj_h", "Reboiler duty", "GJ/h", "min"),
    ("thermal_power_mw", "Thermal power", "MWth", "min"),
    ("specific_regeneration_duty_gj_per_tonne", "Specific regeneration duty", "GJ/t CO2", "min"),
    ("annual_gross_capture_tonnes", "Annual gross captured CO2", "t/year", "max"),
    ("annual_residual_co2_tonnes", "Annual residual CO2", "t/year", "min"),
)


def _equipment_metric(
    equipment: dict[str, Any],
    equipment_name: str,
    result_key: str,
    unit: str,
) -> tuple[Decimal | None, str | None]:
    block = equipment.get(equipment_name)
    if not isinstance(block, dict) or block.get("status") != "ready":
        return None, block.get("missing_inputs") if isinstance(block, dict) else ["equipment.sizing.not_run"]
    value = _decimal(block.get("results", {}).get(result_key))
    return value, None


def compare_engineering_scenarios(
    scenarios: list[dict[str, Any]],
) -> dict[str, Any]:
    evaluated: list[dict[str, Any]] = []

    for scenario in scenarios:
        scenario_id = str(scenario["id"])
        name = str(scenario["name"])
        snapshot = deepcopy(scenario["snapshot"])
        basis = _basis_fields(snapshot)

        phase2 = calculate_engineering("phase1_integrity_chain", snapshot)
        phase3 = calculate_engineering("equipment_sizing", snapshot)
        phase4 = calculate_engineering("phase4_engineering_tea", snapshot)

        phase2_results = phase2.get("results", {})
        phase3_results = phase3.get("results", {})
        equipment = (
            phase3_results.get("equipment", {})
            if isinstance(phase3_results.get("equipment"), dict)
            else {}
        )
        phase4_results = phase4.get("results", {})

        metrics: dict[str, Any] = {}
        for key, label, unit, direction in METRIC_RULES:
            value = _decimal(phase2_results.get(key))
            metrics[key] = {
                "label": label,
                "unit": unit,
                "direction": direction,
                "value": str(value) if value is not None else None,
                "status": (
                    "CALCULATED"
                    if value is not None
                    else "MISSING_INPUT"
                ),
            }

        equipment_metrics = (
            ("absorber", "diameter_m_preliminary", "Absorber diameter", "m"),
            ("stripper", "diameter_m_preliminary", "Stripper diameter", "m"),
            ("lean_rich_heat_exchanger", "heat_transfer_area_m2", "Lean/rich exchanger area", "m2"),
            ("reboiler", "heat_transfer_area_m2", "Reboiler area", "m2"),
            ("condenser", "heat_transfer_area_m2", "Condenser area", "m2"),
            ("flue_gas_blower", "shaft_power_kw_preliminary", "Blower shaft power", "kW"),
        )
        for equipment_name, key, label, unit in equipment_metrics:
            value, missing = _equipment_metric(
                equipment,
                equipment_name,
                key,
                unit,
            )
            metrics[f"{equipment_name}.{key}"] = {
                "label": label,
                "unit": unit,
                "direction": "context",
                "value": str(value) if value is not None else None,
                "status": "CALCULATED" if value is not None else "MISSING_INPUT",
                "missing_inputs": missing,
            }

        cost_metrics = (
            ("purchased_equipment_cost_usd", "Purchased equipment cost", "USD", "min"),
            ("installed_capex_usd", "Installed CAPEX", "USD", "min"),
            ("annual_fixed_opex_usd", "Annual fixed OPEX", "USD", "min"),
            ("annual_variable_opex_usd", "Annual variable OPEX", "USD", "min"),
            ("annual_opex_usd", "Annual OPEX", "USD", "min"),
            ("annualized_capex_usd", "Annualized CAPEX", "USD", "min"),
            ("cost_per_tonne_captured_usd", "Cost per tonne captured", "USD/t gross CO2", "min"),
        )
        for key, label, unit, direction in cost_metrics:
            value = _decimal(phase4_results.get(key))
            metrics[key] = {
                "label": label,
                "unit": unit,
                "direction": direction,
                "value": str(value) if value is not None else None,
                "status": "CALCULATED" if value is not None else "MISSING_INPUT",
            }

        avoided = _decimal(phase4_results.get("net_avoided_tonnes_per_year"))
        avoided_cost = _decimal(phase4_results.get("cost_per_tonne_avoided_usd"))
        metrics["net_avoided_co2_tonnes"] = {
            "label": "Net avoided CO2",
            "unit": "t/year",
            "direction": "max",
            "value": str(avoided) if avoided is not None else None,
            "status": "CALCULATED" if avoided is not None else "MISSING_INPUT",
        }
        metrics["cost_per_tonne_avoided_usd"] = {
            "label": "Cost per tonne avoided",
            "unit": "USD/t avoided",
            "direction": "min",
            "value": str(avoided_cost) if avoided_cost is not None else None,
            "status": "CALCULATED" if avoided_cost is not None else "MISSING_INPUT",
        }

        evaluated.append({
            "scenario_id": scenario_id,
            "name": name,
            "basis": basis,
            "status": "ready" if (
                phase2.get("status") == "ready"
                and phase4.get("status") in {"ready", "blocked"}
            ) else "blocked",
            "phase2": {
                "status": phase2["status"],
                "missing_inputs": phase2.get("missing_inputs", []),
                "assumptions": phase2.get("assumptions", []),
                "sources": phase2.get("sources", []),
            },
            "phase3": {
                "status": phase3["status"],
                "missing_inputs": phase3.get("missing_inputs", []),
                "assumptions": phase3.get("assumptions", []),
                "sources": phase3.get("sources", []),
            },
            "phase4": {
                "status": phase4["status"],
                "missing_inputs": phase4.get("missing_inputs", []),
                "warnings": phase4.get("warnings", []),
                "assumptions": phase4.get("assumptions", []),
                "sources": phase4.get("sources", []),
            },
            "metrics": metrics,
            "input_snapshot": snapshot,
        })

    common_basis = _common_basis(evaluated)
    best_by_metric: dict[str, Any] = {}
    if common_basis["valid"]:
        for metric_key in {
            key
            for scenario in evaluated
            for key, metric in scenario["metrics"].items()
            if metric["direction"] in {"min", "max"}
        }:
            metric_values: list[tuple[str, str, Decimal]] = []
            metric_meta: dict[str, Any] | None = None
            for scenario in evaluated:
                metric = scenario["metrics"].get(metric_key)
                if metric is None:
                    continue
                metric_meta = metric
                value = _decimal(metric.get("value"))
                if value is not None:
                    metric_values.append((scenario["scenario_id"], scenario["name"], value))
            if metric_meta is not None and len(metric_values) == len(evaluated):
                selected = (
                    min(metric_values, key=lambda row: row[2])
                    if metric_meta["direction"] == "min"
                    else max(metric_values, key=lambda row: row[2])
                )
                best_by_metric[metric_key] = {
                    "scenario_id": selected[0],
                    "name": selected[1],
                    "value": str(selected[2]),
                    "unit": metric_meta["unit"],
                    "direction": metric_meta["direction"],
                }

    return {
        "comparison_type": "independent_engineering_scenarios",
        "common_basis": common_basis,
        "scenarios": evaluated,
        "best_by_metric": best_by_metric,
        "limitations": [
            "Per-metric winners require every scenario to have a comparable valid value.",
            "No universal winner is claimed.",
            "Optimizer outputs are not imported as scenarios.",
        ],
    }
