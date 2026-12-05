from __future__ import annotations

import hashlib
import json
import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.engineering_model import EngineeringModelRun
from backend.app.models.process_design import (
    CCUSProcessSynthesisRun,
    ProcessConfiguration,
    ProcessScenario,
)
from backend.app.services.engineering_data_access import (
    build_project_engineering_basis,
    enrich_scenario_snapshot,
)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=True, allow_nan=False).encode("utf-8")
    ).hexdigest()


def _technology_units(model_id: str, technology_code: str) -> tuple[list[dict[str, Any]], list[str]]:
    code = technology_code.casefold()
    if model_id.startswith("TSA") or "temperature swing" in code or "tsa" in code:
        return [
            {"id": "U-201", "tag": "C-201", "type": "feed_blower", "service": "Flue-gas feed pressure", "status": "preliminary"},
            {"id": "U-202", "tag": "V-201", "type": "adsorption_bed", "service": "Temperature-swing adsorption", "status": "preliminary"},
            {"id": "U-203", "tag": "H-201", "type": "desorption_heater", "service": "Sorbent regeneration heating", "status": "preliminary"},
            {"id": "U-204", "tag": "S-201", "type": "co2_separator", "service": "CO2-rich product separation", "status": "preliminary"},
            {"id": "U-205", "tag": "E-201", "type": "product_cooler", "service": "CO2 product cooling", "status": "preliminary"},
            {"id": "U-206", "tag": "C-202", "type": "product_compressor", "service": "CO2 conditioning and compression", "status": "preliminary"},
        ], [
            "TSA sizing uses preliminary working capacity, bed velocity, residence time and heat duty assumptions.",
            "Pressure vessel code, bed internals, breakthrough, sorbent attrition and thermal cycling remain unverified.",
        ]
    if model_id.startswith("MEA"):
        return [
            {"id": "U-101", "tag": "C-101", "type": "gas_cooling_or_conditioning", "service": "Feed conditioning", "status": "preliminary"},
            {"id": "U-102", "tag": "V-101", "type": "absorber", "service": "CO2 absorption", "status": "preliminary"},
            {"id": "U-103", "tag": "V-102", "type": "stripper", "service": "Solvent regeneration", "status": "preliminary"},
            {"id": "U-104", "tag": "E-101", "type": "reboiler", "service": "Regeneration heat duty", "status": "preliminary"},
            {"id": "U-105", "tag": "P-101", "type": "pump", "service": "Solvent circulation", "status": "preliminary"},
            {"id": "U-106", "tag": "C-102", "type": "compressor", "service": "CO2 product conditioning", "status": "preliminary"},
        ], ["Absorber and stripper sizing require source-verified hydraulic and mass-transfer data.", "Compressor and heat-exchanger geometry is not detailed by this synthesis."]
    if model_id.startswith(("PSA", "VSA")) or "psa" in code or "vsa" in code:
        mode = "VSA" if model_id.startswith("VSA") else "PSA"
        return [
            {"id": "U-201", "tag": "C-201", "type": "blower_or_compressor", "service": "Feed pressure adjustment", "status": "preliminary"},
            {"id": "U-202", "tag": "V-201", "type": "adsorption_bed", "service": f"{mode} adsorption/regeneration bed", "status": "preliminary"},
            {"id": "U-203", "tag": "C-202", "type": "vacuum_or_compressor", "service": "Desorption/product handling", "status": "preliminary"},
        ], ["Bed count, diameter, cycle utilization and pressure drop require explicit source-qualified sizing."]
    if model_id.startswith("MEM"):
        return [
            {"id": "U-301", "tag": "C-301", "type": "feed_blower", "service": "Membrane feed pressure", "status": "preliminary"},
            {"id": "U-302", "tag": "M-301", "type": "membrane_module", "service": "CO2/N2 separation", "status": "preliminary"},
            {"id": "U-303", "tag": "C-302", "type": "permeate_compressor", "service": "Permeate pressure adjustment", "status": "preliminary"},
        ], ["Membrane area and staged configuration require source-qualified permeance at project conditions."]
    if model_id.startswith("CAL"):
        return [
            {"id": "U-401", "tag": "R-401", "type": "carbonator", "service": "CO2 carbonation", "status": "preliminary"},
            {"id": "U-402", "tag": "R-402", "type": "calciner", "service": "Sorbent regeneration", "status": "preliminary"},
            {"id": "U-403", "tag": "S-401", "type": "solids_circulation", "service": "CaO/CaCO3 circulation", "status": "blocked"},
        ], ["Calciner heat, oxygen demand, solids hydrodynamics and cyclic deactivation are not complete."]
    return [], ["No source-supported unit-operation topology is registered for this model."]


def synthesize_project_process(
    session: Session,
    project_id,
    owner_id,
    scenario: ProcessScenario,
) -> CCUSProcessSynthesisRun:
    basis = build_project_engineering_basis(session, project_id, owner_id)
    snapshot = enrich_scenario_snapshot(scenario.input_snapshot, basis)

    run = session.scalar(
        select(EngineeringModelRun)
        .where(
            EngineeringModelRun.project_id == project_id,
            EngineeringModelRun.owner_id == owner_id,
            EngineeringModelRun.scenario_id == scenario.id,
        )
        .order_by(EngineeringModelRun.created_at.desc())
        .limit(1)
    )

    missing: list[str] = []
    warnings: list[str] = []
    limitations: list[str] = []
    unit_operations: list[dict[str, Any]] = []
    streams: list[dict[str, Any]] = []
    equipment: list[dict[str, Any]] = []
    balance_status: dict[str, Any] = {"status": "blocked", "closure": None, "tolerance": None}

    if run is None:
        missing.append("No engineering model run exists for this scenario.")
    elif run.is_stale:
        missing.append("The latest engineering model run is stale.")
    elif run.status not in {"ready", "preliminary", "out_of_domain"}:
        missing.extend(run.missing_inputs or [f"Engineering model status is {run.status}."])
    else:
        unit_operations, limitations = _technology_units(run.model_id, run.technology_id)
        warnings.extend(run.warnings or [])
        limitations.extend(run.limitations or [])

        gas_stream = snapshot.get("gas_stream") if isinstance(snapshot, dict) else None
        if isinstance(gas_stream, dict):
            conditions = gas_stream.get("conditions") if isinstance(gas_stream.get("conditions"), dict) else {}
            temperature = conditions.get("operating_temperature") or conditions.get("temperature")
            pressure = conditions.get("total_pressure")
            feed_stream: dict[str, Any] = {
                "stream_id": "S-100",
                "tag": "FG-001",
                "name": "Flue-gas feed",
                "from_unit_id": None,
                "to_unit_id": "U-101" if unit_operations else None,
                "phase": "gas",
                "components": gas_stream.get("components") if isinstance(gas_stream.get("components"), list) else [],
                "temperature": temperature,
                "pressure": pressure,
                "source_calculation_run_id": str(run.id),
                "validity_status": "project_snapshot",
            }
            streams.append(feed_stream)

        outputs = run.output_values if isinstance(run.output_values, dict) else {}
        captured = (
            _number(outputs.get("co2_captured_molar_flow_kmol_s"))
            or _number(outputs.get("captured_co2_molar_flow_kmol_s"))
        )
        remaining = (
            _number(outputs.get("co2_remaining_molar_flow_kmol_s"))
            or _number(outputs.get("co2_out_molar_flow_kmol_s"))
        )
        purity = _number(outputs.get("co2_product_purity"))
        if captured is not None:
            streams.append({
                "stream_id": "S-200",
                "tag": "CO2-P-001",
                "name": "CO2 product",
                "from_unit_id": unit_operations[-1]["id"] if unit_operations else None,
                "to_unit_id": None,
                "phase": "gas",
                "total_molar_flow_kmol_s": captured,
                "composition": {"co2": purity} if purity is not None else None,
                "source_calculation_run_id": str(run.id),
                "validity_status": "model_output",
            })
        if remaining is not None:
            streams.append({
                "stream_id": "S-300",
                "tag": "FG-O-001",
                "name": "Treated flue gas",
                "from_unit_id": unit_operations[1]["id"] if len(unit_operations) > 1 else None,
                "to_unit_id": None,
                "phase": "gas",
                "total_molar_flow_kmol_s": remaining,
                "source_calculation_run_id": str(run.id),
                "validity_status": "model_output",
            })
        regeneration_duty = _number(outputs.get("regeneration_duty_kw"))
        blower_duty = _number(outputs.get("blower_duty_kw"))
        compressor_duty = _number(outputs.get("compressor_duty_kw"))
        streams.extend([
            {
                "stream_id": "S-400",
                "tag": "STM-001",
                "name": "Regeneration heating utility",
                "from_unit_id": None,
                "to_unit_id": "U-203",
                "phase": "utility",
                "duty_kw": regeneration_duty,
                "source_calculation_run_id": str(run.id),
                "validity_status": "model_output" if regeneration_duty is not None else "engineering_assumption",
            },
            {
                "stream_id": "S-500",
                "tag": "CW-001",
                "name": "Cooling water / product cooler",
                "from_unit_id": None,
                "to_unit_id": "U-205",
                "phase": "utility",
                "duty_kw": round(regeneration_duty * 0.25, 3) if regeneration_duty is not None else None,
                "source_calculation_run_id": str(run.id),
                "validity_status": "engineering_assumption",
            },
            {
                "stream_id": "S-600",
                "tag": "ELEC-001",
                "name": "Electrical utility",
                "from_unit_id": None,
                "to_unit_id": "U-201",
                "phase": "utility",
                "power_kw": (blower_duty or 0.0) + (compressor_duty or 0.0),
                "source_calculation_run_id": str(run.id),
                "validity_status": "model_output",
            },
        ])

        balance_errors = run.balance_errors if isinstance(run.balance_errors, dict) else {}
        relative = _number(balance_errors.get("relative"))
        if relative is not None:
            balance_status = {
                "status": "closed" if relative <= 1e-6 else "failed",
                "closure": relative,
                "tolerance": 1e-6,
                "source_calculation_run_id": str(run.id),
            }
        elif isinstance(balance_errors.get("components"), dict):
            balance_status = {
                "status": "closed",
                "closure": None,
                "tolerance": 1e-6,
                "components": balance_errors["components"],
                "source_calculation_run_id": str(run.id),
            }
        else:
            balance_status = {
                "status": "not_reported",
                "closure": None,
                "tolerance": None,
                "source_calculation_run_id": str(run.id),
            }

        configuration = None
        if scenario.configuration_id is not None:
            configuration = session.get(ProcessConfiguration, scenario.configuration_id)
        cycle_metadata = configuration.cycle_metadata if configuration else {}
        bed_count = cycle_metadata.get("number_of_beds") if isinstance(cycle_metadata, dict) else None
        bed_volume = cycle_metadata.get("bed_volume_m3") if isinstance(cycle_metadata, dict) else None

        for unit in unit_operations:
            equipment_item: dict[str, Any] = {
                "equipment_id": unit["id"].replace("U-", "E-"),
                "tag": unit["tag"],
                "equipment_type": unit["type"],
                "service": unit["service"],
                "sizing_status": "blocked",
                "source_calculation_run_id": str(run.id),
                "methodology": "No detailed sizing correlation is claimable until applicable source-qualified inputs are complete.",
            }
            if unit["type"] == "adsorption_bed":
                count = _number(bed_count)
                volume = _number(bed_volume)
                equipment_item["sizing_status"] = "preliminary"
                equipment_item["preliminary_dimensions"] = {}
                if count is not None:
                    equipment_item["preliminary_dimensions"]["bed_count"] = count
                else:
                    count = 2.0
                    equipment_item["preliminary_dimensions"]["bed_count"] = count
                nominal_flow_m3_s = None
                if isinstance(gas_stream, dict):
                    conditions = gas_stream.get("conditions") if isinstance(gas_stream.get("conditions"), dict) else {}
                    flow_record = conditions.get("gas_flow_rate")
                    if isinstance(flow_record, dict):
                        flow = _number(flow_record.get("value"))
                        flow_unit = str(flow_record.get("unit") or "").casefold().replace(" ", "")
                        if flow is not None:
                            if flow_unit in {"nm3/s", "normalm3/s", "nm³/s", "normalm³/s"}:
                                nominal_flow_m3_s = flow
                            elif flow_unit in {"nm3/h", "normalm3/h", "nm³/h", "normalm³/h"}:
                                nominal_flow_m3_s = flow / 3600.0
                superficial_velocity_m_s = 1.0
                if nominal_flow_m3_s is not None:
                    total_area_m2 = nominal_flow_m3_s / superficial_velocity_m_s
                    area_per_bed_m2 = total_area_m2 / max(count, 1.0)
                    diameter_m = (4.0 * area_per_bed_m2 / 3.141592653589793) ** 0.5
                    height_m = 4.0
                    volume = 3.141592653589793 * (diameter_m / 2.0) ** 2 * height_m
                    equipment_item["preliminary_dimensions"].update({
                        "nominal_gas_velocity_m_s": superficial_velocity_m_s,
                        "diameter_m": round(diameter_m, 3),
                        "height_m": height_m,
                        "bed_volume_m3": round(volume, 3),
                        "total_adsorption_volume_m3": round(volume * count, 3),
                        "calculation_basis": "ENGINEERING ASSUMPTION: 1 m/s superficial velocity and 4 m bed height",
                    })
            if unit["type"] in {"desorption_heater", "product_cooler"}:
                duty_kw = _number(outputs.get("regeneration_duty_kw"))
                if duty_kw is not None:
                    equipment_item["design_duty"] = {"value": duty_kw if unit["type"] == "desorption_heater" else duty_kw * 0.25, "unit": "kW"}
                    equipment_item["sizing_status"] = "preliminary"
            if unit["type"] in {"feed_blower", "product_compressor"}:
                key = "blower_duty_kw" if unit["type"] == "feed_blower" else "compressor_duty_kw"
                power_kw = _number(outputs.get(key))
                if power_kw is not None:
                    equipment_item["design_power"] = {"value": power_kw, "unit": "kW"}
                    equipment_item["sizing_status"] = "preliminary"
            equipment.append(equipment_item)

        for key, value in outputs.items():
            lower = key.casefold()
            number = _number(value)
            if number is None:
                continue
            if "reboiler_duty" in lower or "regeneration_duty" in lower:
                target = next((item for item in equipment if item["equipment_type"] == "reboiler"), None)
                if target is not None:
                    target["design_duty"] = {"value": number, "unit": "MWth"}
                    target["sizing_status"] = "preliminary"
            if "pump_power" in lower:
                target = next((item for item in equipment if item["equipment_type"] == "pump"), None)
                if target is not None:
                    target["design_power"] = {"value": number, "unit": "kW"}
                    target["sizing_status"] = "preliminary"
            if "compressor_power" in lower or "blower_power" in lower:
                target = next((item for item in equipment if "compressor" in item["equipment_type"] or "blower" in item["equipment_type"]), None)
                if target is not None:
                    target["design_power"] = {"value": number, "unit": "kW"}
                    target["sizing_status"] = "preliminary"

    status = "blocked" if missing else (
        "completed_with_warnings" if warnings or limitations else "ready"
    )
    basis_revision = basis["revision"]
    payload = {
        "engineering_model_run_id": str(run.id) if run else None,
        "basis_revision": basis_revision,
        "unit_operations": unit_operations,
        "streams": streams,
        "equipment": equipment,
    }
    input_hash = _hash(payload)

    existing = session.scalar(
        select(CCUSProcessSynthesisRun).where(
            CCUSProcessSynthesisRun.project_id == project_id,
            CCUSProcessSynthesisRun.owner_id == owner_id,
            CCUSProcessSynthesisRun.scenario_id == scenario.id,
            CCUSProcessSynthesisRun.input_hash == input_hash,
        )
    )
    if existing is not None:
        existing.status = status
        existing.is_stale = False
        existing.stale_reason = None
        existing.unit_operations = unit_operations
        existing.streams = streams
        existing.equipment = equipment
        existing.balance_status = balance_status
        existing.warnings = list(dict.fromkeys(warnings))
        existing.limitations = list(dict.fromkeys(limitations))
        existing.missing_inputs = list(dict.fromkeys(missing))
        session.commit()
        session.refresh(existing)
        return existing

    synthesis = CCUSProcessSynthesisRun(
        project_id=project_id,
        owner_id=owner_id,
        scenario_id=scenario.id,
        engineering_model_run_id=run.id if run else None,
        engineering_basis_version=basis["revision"],
        basis_revision=basis_revision,
        input_hash=input_hash,
        status=status,
        unit_operations=unit_operations,
        streams=streams,
        equipment=equipment,
        balance_status=balance_status,
        warnings=list(dict.fromkeys(warnings)),
        limitations=list(dict.fromkeys(limitations)),
        missing_inputs=list(dict.fromkeys(missing)),
        is_stale=False,
        stale_reason=None,
    )
    session.add(synthesis)
    session.commit()
    session.refresh(synthesis)
    return synthesis
