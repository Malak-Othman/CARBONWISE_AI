from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.services.engineering import calculate_co2_capture, calculate_molar_balance


SOURCE_CLASSIFICATIONS = {"USER_PROVIDED", "ASSUMED", "REFERENCE_DATA"}
OUTPUT_STATUSES = {
    "CALCULATED",
    "ASSUMED_INPUT",
    "REFERENCE_VERIFIED",
    "PRELIMINARY",
    "MISSING_INPUT",
    "MISSING_REFERENCE",
    "OUT_OF_RANGE",
    "INVALID",
}


def _decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        return None
    return number if number.is_finite() else None


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def create_engineering_input(
    input_id: str,
    name: str,
    description: str,
    value: Any,
    unit: str,
    *,
    source_classification: str,
    source_reference: str | None = None,
    temperature_range: dict[str, Any] | None = None,
    pressure_range: dict[str, Any] | None = None,
    composition_basis: str | None = None,
    material_basis: str | None = None,
    uncertainty: dict[str, Any] | None = None,
    validation_status: str = "PENDING",
) -> dict[str, Any]:
    classification = source_classification.strip().upper()
    if classification not in SOURCE_CLASSIFICATIONS:
        raise ValueError(
            f"Unsupported source classification: {source_classification}"
        )
    if source_classification == "REFERENCE_DATA" and not source_reference:
        raise ValueError("REFERENCE_DATA inputs require a source/reference identifier.")
    return {
        "input_id": input_id,
        "name": name,
        "description": description,
        "value": value,
        "unit": unit,
        "source_classification": classification,
        "source_reference": source_reference,
        "temperature_range": temperature_range,
        "pressure_range": pressure_range,
        "composition_basis": composition_basis,
        "material_basis": material_basis,
        "uncertainty": uncertainty,
        "validation_status": validation_status,
    }


def _input_from_snapshot(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    stream = snapshot.get("gas_stream") if isinstance(snapshot.get("gas_stream"), dict) else {}
    conditions = stream.get("conditions") if isinstance(stream.get("conditions"), dict) else {}
    overrides = snapshot.get("operating_overrides") if isinstance(snapshot.get("operating_overrides"), dict) else {}
    analysis = snapshot.get("analysis_inputs") if isinstance(snapshot.get("analysis_inputs"), dict) else {}

    flow = conditions.get("gas_flow_rate")
    capture = overrides.get("co2_capture_fraction")
    operating_hours = overrides.get("operating_hours_per_year")
    specific_duty = overrides.get("specific_regeneration_duty_gj_per_tonne")
    reference_temperature = conditions.get("flow_reference_temperature") or analysis.get("flow_reference_temperature")
    reference_pressure = conditions.get("flow_reference_pressure") or analysis.get("flow_reference_pressure")
    economics = analysis.get("economics") if isinstance(analysis.get("economics"), dict) else {}
    net_avoided = economics.get("net_avoided_co2_tonnes_per_year")
    process_streams = snapshot.get("process_streams")

    return {
        "flue_gas_flow": flow if isinstance(flow, dict) else {},
        "capture_fraction": capture if isinstance(capture, dict) else {},
        "operating_hours": operating_hours if isinstance(operating_hours, dict) else {},
        "specific_regeneration_duty": (
            specific_duty if isinstance(specific_duty, dict) else {}
        ),
        "normal_temperature": (
            reference_temperature if isinstance(reference_temperature, dict) else {}
        ),
        "normal_pressure": (
            reference_pressure if isinstance(reference_pressure, dict) else {}
        ),
        "composition_basis": {"value": stream.get("composition_basis", "unknown")},
        "net_avoided": net_avoided if isinstance(net_avoided, dict) else {},
        "process_streams": process_streams if isinstance(process_streams, list) else [],
        "components": {
            "value": stream.get("components", [])
        },
    }


def _classification(item: dict[str, Any], fallback: str = "ASSUMED") -> str:
    value = str(item.get("source_classification") or item.get("data_classification") or fallback)
    value = value.strip().upper().replace(" ", "_")
    if value in {"ENGINEERING_ASSUMPTION", "SCENARIO_ASSUMPTION", "ASSUMED_SYNTHETIC"}:
        return "ASSUMED"
    if value in {"USER_INPUT", "USER_PROVIDED", "INDUSTRIAL_MEASURED"}:
        return "USER_PROVIDED"
    if value in {"REFERENCE_DATA", "EXPERIMENTAL_LITERATURE", "SOURCE_VERIFIED"}:
        return "REFERENCE_DATA"
    return fallback


def get_reference_property(
    session: Any,
    *,
    reference_domain: str,
    search: str,
) -> dict[str, Any] | None:
    from backend.app.models.engineering_reference import EngineeringReferenceRecord
    from sqlalchemy import select

    record = session.scalar(
        select(EngineeringReferenceRecord)
        .where(
            EngineeringReferenceRecord.is_current.is_(True),
            EngineeringReferenceRecord.reference_domain == reference_domain,
            EngineeringReferenceRecord.search_text.ilike(f"%{search}%"),
        )
        .order_by(
            EngineeringReferenceRecord.review_status.desc(),
            EngineeringReferenceRecord.source_filename,
            EngineeringReferenceRecord.worksheet_name,
            EngineeringReferenceRecord.source_row_number,
        )
        .limit(1)
    )
    if record is None:
        return None
    return {
        "record_id": str(record.id),
        "source_filename": record.source_filename,
        "workbook_sha256": record.workbook_sha256,
        "worksheet_name": record.worksheet_name,
        "source_row_number": record.source_row_number,
        "column_names": record.column_names,
        "raw_values": record.raw_values,
        "review_status": record.review_status,
    }


def calculate_phase1_integrity_chain(
    snapshot: dict[str, Any],
    *,
    reference_property_resolver: Any | None = None,
) -> dict[str, Any]:
    raw = _input_from_snapshot(snapshot)
    missing: list[str] = []
    warnings: list[str] = []
    assumptions: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []

    if not raw["flue_gas_flow"].get("value"):
        missing.append("gas_stream.conditions.gas_flow_rate")
    if not raw["capture_fraction"].get("value"):
        missing.append("operating_overrides.co2_capture_fraction")
    if not raw["operating_hours"].get("value"):
        missing.append("operating_overrides.operating_hours_per_year")
    if not raw["specific_regeneration_duty"].get("value"):
        missing.append("operating_overrides.specific_regeneration_duty_gj_per_tonne")
    for stream in raw["process_streams"]:
        if not isinstance(stream, dict):
            missing.append("process_streams.invalid_stream_record")
            continue
        stream_id = str(stream.get("id") or "UNKNOWN")
        pressure = str(stream.get("pressure") or "").strip()
        pressure_basis = str(stream.get("pressure_basis") or "")
        temperature = str(stream.get("temperature") or "").strip()
        phase = str(stream.get("phase") or "").strip()
        composition = str(stream.get("composition") or "").strip()
        if not pressure:
            missing.append(f"process_streams.{stream_id}.pressure")
        if pressure_basis and pressure_basis not in {"absolute", "bar(a)", "absolute pressure"}:
            missing.append(f"process_streams.{stream_id}.pressure_basis")
        if not temperature:
            missing.append(f"process_streams.{stream_id}.temperature")
        if not phase:
            missing.append(f"process_streams.{stream_id}.phase")
        if phase not in {"liquid", "gas", "vapor", "saturated vapor", "two-phase"}:
            warnings.append(f"Process stream {stream_id} uses an uncommon phase label; review consistency.")
        if not composition:
            missing.append(f"process_streams.{stream_id}.composition")

    composition_basis = str(raw["composition_basis"]["value"]).casefold()
    if composition_basis not in {"wet", "dry"}:
        missing.append("gas_stream.composition_basis")
        warnings.append("Gas composition basis must be explicitly wet or dry.")

    molar = calculate_molar_balance(snapshot)
    capture = calculate_co2_capture(snapshot)
    if molar["status"] != "ready":
        missing.extend(molar["missing_inputs"])
        warnings.extend(molar["warnings"])
    if capture["status"] != "ready":
        missing.extend(capture["missing_inputs"])
        warnings.extend(capture["warnings"])

    co2_molar_mass = create_engineering_input(
        "property.co2.molar_mass",
        "Carbon dioxide molar mass",
        "Molar mass used to convert CO2 amount of substance to mass.",
        "44.0095",
        "g/mol",
        source_classification="REFERENCE_DATA",
        source_reference="NIST Chemistry WebBook SRD 69, CAS 124-38-9",
        uncertainty={"type": "rounded_source_value", "tolerance": "Not stated"},
        validation_status="REFERENCE_VERIFIED",
    )

    capture_fraction = _decimal(raw["capture_fraction"].get("value"))
    capture_unit = str(raw["capture_fraction"].get("unit") or "").casefold()
    fraction = None
    if capture_fraction is not None:
        fraction = capture_fraction if capture_unit in {"fraction", "kg/kg", "mol/mol"} else capture_fraction / Decimal("100")

    duty = _decimal(raw["specific_regeneration_duty"].get("value"))
    duty_unit = str(raw["specific_regeneration_duty"].get("unit") or "").strip().casefold().replace(" ", "")
    operating_hours = _decimal(raw["operating_hours"].get("value"))
    operating_hours_unit = str(raw["operating_hours"].get("unit") or "h/year").strip().casefold().replace(" ", "")
    captured_kg_s = _decimal(capture["results"].get("captured_co2_mass_flow_kg_s")) if capture["status"] == "ready" else None
    residual_kg_s = _decimal(capture["results"].get("outlet_co2_mass_flow_kg_s")) if capture["status"] == "ready" else None

    co2_molar_flow = None
    if molar["status"] == "ready":
        co2_molar_flow = next(
            (
                _decimal(row["molar_flow_kmol_s"])
                for row in molar["results"].get("component_molar_flows", [])
                if row.get("component_code") == "co2"
            ),
            None,
        )

    captured_tonne_h = captured_kg_s * Decimal("3600") / Decimal("1000") if captured_kg_s is not None else None
    residual_tonne_h = residual_kg_s * Decimal("3600") / Decimal("1000") if residual_kg_s is not None else None
    reboiler_gj_h = captured_tonne_h * duty if captured_tonne_h is not None and duty is not None else None
    thermal_mw = reboiler_gj_h / Decimal("3.6") if reboiler_gj_h is not None else None
    annual_capture_tonnes = captured_tonne_h * operating_hours if captured_tonne_h is not None and operating_hours is not None else None
    net_avoided = _decimal(raw["net_avoided"].get("value"))
    if net_avoided is not None and net_avoided < 0:
        missing.append("analysis_inputs.economics.net_avoided_co2_tonnes_per_year.positive")

    if fraction is not None and (fraction < 0 or fraction > 1):
        missing.append("operating_overrides.co2_capture_fraction.range")
        warnings.append("Capture fraction must be between 0 and 1.")
    if duty is not None and duty < 0:
        missing.append("operating_overrides.specific_regeneration_duty_gj_per_tonne.positive")
    if duty is not None and duty_unit not in {"gj/t", "gj/tco2", "gj/tco₂", "mj/kg"}:
        missing.append("operating_overrides.specific_regeneration_duty_gj_per_tonne.unit")
        warnings.append("Specific regeneration duty must use GJ/t CO2 or equivalent MJ/kg.")
    if duty is not None and duty_unit in {"mj/kg"}:
        duty = duty
    if operating_hours is not None and operating_hours <= 0:
        missing.append("operating_overrides.operating_hours_per_year.positive")
    if operating_hours is not None and operating_hours_unit not in {"h/year", "h/yr", "hours/year", "hours/yr"}:
        missing.append("operating_overrides.operating_hours_per_year.unit")
        warnings.append("Operating time must use h/year or h/yr.")

    dependency_entries = [
        create_engineering_input(
            "input.composition_basis",
            "Gas composition basis",
            "Basis for all gas-stream component mole fractions.",
            composition_basis,
            "basis",
            source_classification=_classification(raw["composition_basis"]),
            source_reference=raw["composition_basis"].get("source_reference"),
            composition_basis=composition_basis,
            validation_status=str(raw["composition_basis"].get("validation_status") or "PENDING"),
        ),
        create_engineering_input(
            "input.normal_reference_temperature",
            "Normal reference temperature",
            "Absolute temperature used to define normal volumetric flow.",
            raw["normal_temperature"].get("value"),
            raw["normal_temperature"].get("unit"),
            source_classification=_classification(raw["normal_temperature"]),
            source_reference=raw["normal_temperature"].get("source_reference") or raw["normal_temperature"].get("source"),
            temperature_range={"minimum": "absolute zero", "maximum": "none", "unit": "K"},
            validation_status=str(raw["normal_temperature"].get("validation_status") or "PENDING"),
        ),
        create_engineering_input(
            "input.normal_reference_pressure",
            "Normal reference pressure",
            "Absolute pressure used to define normal volumetric flow.",
            raw["normal_pressure"].get("value"),
            raw["normal_pressure"].get("unit"),
            source_classification=_classification(raw["normal_pressure"]),
            source_reference=raw["normal_pressure"].get("source_reference") or raw["normal_pressure"].get("source"),
            pressure_range={"minimum": "0", "maximum": "none", "unit": "Pa(a)"},
            validation_status=str(raw["normal_pressure"].get("validation_status") or "PENDING"),
        ),
        create_engineering_input(
            "input.flue_gas_flow",
            "Flue gas flow",
            "Gas volumetric flow at the declared normal reference state.",
            raw["flue_gas_flow"].get("value"),
            raw["flue_gas_flow"].get("unit"),
            source_classification=_classification(raw["flue_gas_flow"]),
            source_reference=raw["flue_gas_flow"].get("source_reference") or raw["flue_gas_flow"].get("source"),
            composition_basis=composition_basis,
            uncertainty=raw["flue_gas_flow"].get("uncertainty"),
            validation_status=str(raw["flue_gas_flow"].get("validation_status") or "PENDING"),
        ),
        create_engineering_input(
            "input.capture_fraction",
            "CO2 capture fraction",
            "Fraction of inlet CO2 transferred to the product.",
            raw["capture_fraction"].get("value"),
            raw["capture_fraction"].get("unit"),
            source_classification=_classification(raw["capture_fraction"]),
            source_reference=raw["capture_fraction"].get("source_reference") or raw["capture_fraction"].get("source"),
            validation_status=str(raw["capture_fraction"].get("validation_status") or "PENDING"),
        ),
        create_engineering_input(
            "input.specific_regeneration_duty",
            "Specific regeneration duty",
            "Thermal duty assigned to CO2 captured.",
            raw["specific_regeneration_duty"].get("value"),
            raw["specific_regeneration_duty"].get("unit"),
            source_classification=_classification(raw["specific_regeneration_duty"]),
            source_reference=raw["specific_regeneration_duty"].get("source_reference") or raw["specific_regeneration_duty"].get("source"),
            validation_status=str(raw["specific_regeneration_duty"].get("validation_status") or "PENDING"),
        ),
        create_engineering_input(
            "input.operating_hours",
            "Annual operating time",
            "Capture-island operating time used for gross annualization.",
            raw["operating_hours"].get("value"),
            raw["operating_hours"].get("unit") or "h/year",
            source_classification=_classification(raw["operating_hours"]),
            source_reference=raw["operating_hours"].get("source_reference") or raw["operating_hours"].get("source"),
            validation_status=str(raw["operating_hours"].get("validation_status") or "PENDING"),
        ),
        co2_molar_mass,
    ]

    if reference_property_resolver is not None:
        try:
            record = reference_property_resolver(
                reference_domain="physical_properties",
                search="CO2",
            )
        except TypeError:
            record = None
        if record is not None:
            sources.append({
                "reference": "Existing engineering reference library",
                "source_id": record.get("record_id"),
                "source_filename": record.get("source_filename"),
                "worksheet_name": record.get("worksheet_name"),
                "source_row_number": record.get("source_row_number"),
                "review_status": record.get("review_status"),
            })

    missing = list(dict.fromkeys(missing))
    status = "blocked" if missing else "ready"
    invalid_basis = (
        molar["status"] == "blocked"
        or capture["status"] == "blocked"
        or missing
    )

    if reboiler_gj_h is not None and captured_tonne_h is not None:
        assumptions.append({
            "classification": (
                "engineering_assumption"
                if _classification(raw["specific_regeneration_duty"]) == "ASSUMED"
                else "source_basis"
            ),
            "statement": "Specific regeneration duty is applied directly to gross captured CO2.",
            "limitation": "No solvent/VLE/reboiler simulation is represented.",
        })

    results = {
        "co2_feed_molar_flow_kmol_s": (
            _text(co2_molar_flow) if co2_molar_flow is not None else None
        ),
        "co2_feed_mass_flow_kg_s": (
            molar["results"].get("co2_mass_flow_kg_s")
            if molar["status"] == "ready"
            else None
        ),
        "captured_co2_kg_s": (
            _text(captured_kg_s) if captured_kg_s is not None else None
        ),
        "captured_co2_tonne_h": (
            _text(captured_tonne_h) if captured_tonne_h is not None else None
        ),
        "residual_co2_kg_s": (
            _text(residual_kg_s) if residual_kg_s is not None else None
        ),
        "residual_co2_tonne_h": (
            _text(residual_tonne_h) if residual_tonne_h is not None else None
        ),
        "specific_regeneration_duty_gj_per_tonne": (
            _text(duty) if duty is not None else None
        ),
        "reboiler_duty_gj_h": (
            _text(reboiler_gj_h) if reboiler_gj_h is not None else None
        ),
        "thermal_power_mw": (
            _text(thermal_mw) if thermal_mw is not None else None
        ),
        "annual_gross_capture_tonnes": (
            _text(annual_capture_tonnes) if annual_capture_tonnes is not None else None
        ),
        "annual_residual_co2_tonnes": (
            _text(residual_tonne_h * operating_hours)
            if residual_tonne_h is not None and operating_hours is not None
            else None
        ),
        "annual_net_avoided_co2_tonnes": (
            _text(net_avoided) if net_avoided is not None else None
        ),
        "net_avoided_status": (
            "CALCULATED"
            if net_avoided is not None
            else "MISSING_INPUT"
        ),
    }

    return {
        "calculation_type": "phase1_integrity_chain",
        "status": status,
        "missing_inputs": missing,
        "warnings": list(dict.fromkeys(warnings)),
        "assumptions": assumptions,
        "sources": [
            {
                "reference": co2_molar_mass["source_reference"],
                "source_id": "NIST-SRD-69-CO2-MW",
                "purpose": "CO2 molar-mass conversion",
                "limitations": "Pure-component molar mass; does not replace mixture-property models.",
            },
            *sources,
        ],
        "results": results,
        "result_units": {
            "co2_feed_molar_flow_kmol_s": "kmol/s",
            "co2_feed_mass_flow_kg_s": "kg/s",
            "captured_co2_kg_s": "kg/s",
            "captured_co2_tonne_h": "t/h",
            "residual_co2_kg_s": "kg/s",
            "residual_co2_tonne_h": "t/h",
            "specific_regeneration_duty_gj_per_tonne": "GJ/t CO2",
            "reboiler_duty_gj_h": "GJ/h",
            "thermal_power_mw": "MWth",
            "annual_gross_capture_tonnes": "t/year",
            "annual_residual_co2_tonnes": "t/year",
            "annual_net_avoided_co2_tonnes": "t/year",
        },
        "input_registry": dependency_entries,
        "output_classifications": (
            {
                key: (
                    "INVALID"
                    if invalid_basis
                    else (
                        "ASSUMED_INPUT"
                        if key in {
                            "specific_regeneration_duty_gj_per_tonne",
                        } and _classification(raw["specific_regeneration_duty"]) == "ASSUMED"
                        else "CALCULATED"
                    )
                )
                for key in results
                if key not in {"annual_net_avoided_co2_tonnes", "net_avoided_status"}
            }
            | {
                "annual_net_avoided_co2_tonnes": (
                    "ASSUMED_INPUT"
                    if net_avoided is not None
                    else "MISSING_INPUT"
                ),
                "net_avoided_status": (
                    "ASSUMED_INPUT"
                    if net_avoided is not None
                    else "MISSING_INPUT"
                ),
            }
        ),
        "dependency_trace": {
            "flue_gas_flow": ["input.flue_gas_flow", "property.co2.molar_mass"],
            "co2_feed_molar_flow": ["normal-volume ideal-gas relation", "EQ-GAS-IDEAL-001"],
            "co2_feed_mass_flow": ["co2_feed_molar_flow", "property.co2.molar_mass"],
            "captured_co2": ["co2_feed_mass_flow", "input.capture_fraction"],
            "residual_co2": ["co2_feed_mass_flow", "input.capture_fraction"],
            "reboiler_duty": ["captured_co2_tonne_h", "input.specific_regeneration_duty"],
            "thermal_power": ["reboiler_duty_gj_h", "GJ/h divided by 3.6 GJ/MWh conversion"],
            "annual_gross_capture": ["captured_co2_tonne_h", "input.operating_hours"],
            "annual_residual_co2": ["residual_co2_tonne_h", "input.operating_hours"],
            "annual_net_avoided_co2": (
                ["analysis_inputs.economics.net_avoided_co2_tonnes_per_year"]
                if net_avoided is not None
                else ["MISSING: net avoided boundary, residual emissions and utility emissions"]
            ),
        },
        "method": {
            "scope": "Phase 2 gross-capture, residual-capture, reboiler-duty, thermal-power and annualization chain",
            "equations": {
                "normal_volume_molar_flow": "n_dot = V_dot_norm * P_ref / (R * T_ref)",
                "co2_mass_flow": "m_dot_CO2 = n_dot_CO2 * M_CO2",
                "capture": "captured = inlet_CO2 * capture_fraction",
                "reboiler_duty": "Q_GJ/h = captured_tonne/h * specific_duty_GJ/t",
                "thermal_power": "P_MW = Q_GJ/h / 3.6",
                "annual_capture": "annual_t = captured_tonne/h * operating_h/year",
                "annual_residual": "annual_residual_t = residual_tonne/h * operating_h/year",
            },
            "calculation_function": "calculate_phase1_integrity_chain",
            "intermediate_source_results": {
                "molar_balance": molar,
                "co2_capture": capture,
            },
            "intermediate_values": {
                "co2_feed_molar_flow_kmol_s": results["co2_feed_molar_flow_kmol_s"],
                "co2_feed_mass_flow_kg_s": results["co2_feed_mass_flow_kg_s"],
                "captured_co2_kg_s": results["captured_co2_kg_s"],
                "captured_co2_tonne_h": results["captured_co2_tonne_h"],
                "residual_co2_tonne_h": results["residual_co2_tonne_h"],
                "specific_regeneration_duty_gj_per_tonne": results["specific_regeneration_duty_gj_per_tonne"],
                "reboiler_duty_gj_h": results["reboiler_duty_gj_h"],
                "thermal_power_mw": results["thermal_power_mw"],
                "annual_gross_capture_tonnes": results["annual_gross_capture_tonnes"],
                "annual_residual_co2_tonnes": results["annual_residual_co2_tonnes"],
            },
        },
        "calculation_version": "phase2-energy-annualization-1.0",
    }
