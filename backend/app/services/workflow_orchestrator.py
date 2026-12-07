from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.engineering import CalculationRun
from backend.app.models.engineering_model import EngineeringModelRun
from backend.app.models.material_selection import MaterialSelectionAssessment
from backend.app.models.phase3 import MP3CarbonRun, MP3EnergyRun, MP3TEARun
from backend.app.models.pipeline import MaterialPropertyEvidence, MaterialRecord
from backend.app.models.process_design import (
    CCUSPilotRun,
    CaptureTechnologyRegistry,
    GasStream,
    ProcessConfiguration,
    ProcessScenario,
    ProcessSource,
)
from backend.app.models.technology_screening import TechnologyScreeningRun
from backend.app.models.scientific_foundation import EngineeringDesignBasisVersion
from backend.app.services.builtin_equation_catalog import register_builtin_equation_catalog
from backend.app.services.engineering import calculate_engineering
from backend.app.services.engineering_data_access import (
    build_project_engineering_basis,
    eligible_imported_phase3_defaults,
    enrich_scenario_snapshot,
)
from backend.app.services.engineering_equation_catalog import equation_records_for_ids
from backend.app.services.engineering_models import SOURCES as MODEL_SOURCES
from backend.app.services.engineering_phase1 import get_reference_property
from backend.app.services.material_selection import (
    basis_hash,
    material_evidence_fingerprint,
    material_qualification,
    mode_from_scenario,
    technology_family,
)
from backend.app.services.phase3 import (
    calculate_carbon_accounting_phase3,
    calculate_energy_phase3,
    calculate_tea,
)
from backend.app.services.process_synthesis import synthesize_project_process


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, UUID):
        return str(value)
    return value


def _hash_payload(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _phase3_inputs_for_snapshot(
    snapshot: dict[str, Any],
    phase: str,
) -> dict[str, Any]:
    imported = snapshot.get("imported_workbook_inputs")
    imported = imported if isinstance(imported, dict) else {}
    defaults = eligible_imported_phase3_defaults(imported)
    phase_defaults = defaults.get(phase)
    phase_defaults = phase_defaults if isinstance(phase_defaults, dict) else {}
    project_basis = snapshot.get("project_engineering_basis")
    project_defaults = (
        project_basis.get("phase3_defaults", {}).get(phase, {})
        if isinstance(project_basis, dict)
        else {}
    )
    project_defaults = project_defaults if isinstance(project_defaults, dict) else {}
    return {**phase_defaults, **project_defaults}


def _material_prop_float(material: MaterialRecord | None, *keys: str) -> float | None:
    if material is None or not isinstance(material.properties, list):
        return None
    wanted = {k.casefold() for k in keys}
    for prop in material.properties:
        if not isinstance(prop, dict):
            continue
        label = str(prop.get("label") or "").strip().casefold()
        if label in wanted:
            val = prop.get("mapped_value") if prop.get("mapped_value") is not None else prop.get("value")
            try:
                return float(str(val))
            except (TypeError, ValueError):
                continue
    return None


def _ensure_screening_run(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario: ProcessScenario | None,
) -> TechnologyScreeningRun:
    from backend.app.api.process_design import (
        _screen_project_technologies,
        _technology_screening_payload,
    )

    scen_obj, source, stream, candidates, basis = _screen_project_technologies(
        session, project_id, owner_id, scenario.id if scenario else None
    )
    result = _technology_screening_payload(
        project_id, scen_obj, source, stream, candidates, basis
    )
    input_hash = hashlib.sha256(
        json.dumps(
            result,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    existing = session.scalar(
        select(TechnologyScreeningRun).where(
            TechnologyScreeningRun.project_id == project_id,
            TechnologyScreeningRun.owner_id == owner_id,
            TechnologyScreeningRun.input_hash == input_hash,
        )
    )
    if existing is None:
        existing = TechnologyScreeningRun(
            project_id=project_id,
            owner_id=owner_id,
            scenario_id=scen_obj.id if scen_obj else None,
            basis_revision=basis["revision"],
            input_hash=input_hash,
            status=result["status"],
            is_stale=False,
            result=result,
        )
        session.add(existing)
        session.flush()
    else:
        existing.is_stale = False
        existing.stale_reason = None
    return existing


def _ensure_material_assessment(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario: ProcessScenario,
    basis: dict[str, Any],
) -> MaterialSelectionAssessment | None:
    if scenario.material_id is None:
        return None
    material = session.scalar(
        select(MaterialRecord).where(
            MaterialRecord.id == scenario.material_id,
            MaterialRecord.project_id == project_id,
            MaterialRecord.owner_id == owner_id,
        )
    )
    technology = session.get(CaptureTechnologyRegistry, scenario.technology_code)
    if material is None or technology is None:
        return None
    evidence = list(
        session.scalars(
            select(MaterialPropertyEvidence).where(
                MaterialPropertyEvidence.material_id == material.id
            )
        )
    )
    mode_name = mode_from_scenario(session, scenario, technology)
    family, mode, model_id = technology_family(mode_name)
    qualification = material_qualification(
        session,
        material,
        family,
        mode,
    )
    fingerprint = material_evidence_fingerprint(material.id, qualification)
    b_hash = basis_hash(scenario, technology, material)
    assess_hash = _hash_payload({
        "basis": b_hash,
        "fingerprint": fingerprint,
        "basis_revision": basis["revision"],
    })
    existing = session.scalar(
        select(MaterialSelectionAssessment)
        .where(
            MaterialSelectionAssessment.project_id == project_id,
            MaterialSelectionAssessment.owner_id == owner_id,
            MaterialSelectionAssessment.scenario_id == scenario.id,
            MaterialSelectionAssessment.selected_material_id == material.id,
            MaterialSelectionAssessment.input_hash == assess_hash,
        )
        .order_by(MaterialSelectionAssessment.created_at.desc())
        .limit(1)
    )
    if existing is not None:
        existing.is_stale = False
        existing.stale_reason = None
        return existing

    required_props = qualification.get("required_properties") or []
    available_props = qualification.get("available_accepted_properties") or []
    completeness = (
        len(available_props) / len(required_props)
        if required_props
        else (1.0 if available_props else 0.0)
    )
    row = MaterialSelectionAssessment(
        project_id=project_id,
        owner_id=owner_id,
        scenario_id=scenario.id,
        basis_revision=basis["revision"],
        reference_revision=basis["revision"],
        model_id=model_id,
        technology_id=str(scenario.technology_code),
        input_hash=assess_hash,
        selected_material_id=material.id,
        result={
            "material_name": material.name,
            "material_version": material.version,
            "technology_name": mode_name,
            "selection_status": qualification["status"],
            "qualification_status": qualification["status"],
            "evidence_completeness": completeness,
            "qualification": qualification,
        },
        is_stale=False,
    )
    session.add(row)
    session.flush()
    return row


def _run_calculation_suite(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario: ProcessScenario,
    snapshot: dict[str, Any],
) -> list[dict[str, Any]]:
    design_basis = session.scalar(
        select(EngineeringDesignBasisVersion)
        .where(
            EngineeringDesignBasisVersion.project_id == project_id,
            EngineeringDesignBasisVersion.owner_id == owner_id,
        )
        .order_by(EngineeringDesignBasisVersion.version.desc())
        .limit(1)
    )
    tea_inputs = _phase3_inputs_for_snapshot(snapshot, "tea")
    energy_inputs = _phase3_inputs_for_snapshot(snapshot, "energy")
    carbon_inputs = _phase3_inputs_for_snapshot(snapshot, "carbon")
    merged_analysis_inputs: dict[str, Any] = {}
    if tea_inputs:
        merged_analysis_inputs["tea"] = tea_inputs
    if energy_inputs:
        merged_analysis_inputs["energy"] = energy_inputs
    if carbon_inputs:
        merged_analysis_inputs["carbon_accounting"] = carbon_inputs

    calc_snapshot = {
        **snapshot,
        "analysis_inputs": merged_analysis_inputs,
        "engineering_design_basis": (
            {"version": design_basis.version, "sections": design_basis.sections}
            if design_basis
            else {"version": None, "sections": {}}
        ),
    }
    calc_types = [
        "phase1_integrity_chain",
        "process_basis",
        "molar_balance",
        "mass_balance",
        "co2_capture",
        "adsorbent_working_capacity",
        "adsorbent_inventory",
        "equipment_sizing",
        "energy_balance",
        "carbon_accounting",
        "economics",
    ]
    executed: list[dict[str, Any]] = []
    for calc_type in calc_types:
        response = calculate_engineering(
            calc_type,
            calc_snapshot,
            reference_property_resolver=(
                lambda **kwargs: get_reference_property(session, **kwargs)
                if calc_type == "phase1_integrity_chain"
                else None
            ),
        )
        equation_ids = response.get("method", {}).get("equation_ids", [])
        if equation_ids:
            response["method"]["equations"] = equation_records_for_ids(
                session, equation_ids
            )
        existing = session.scalar(
            select(CalculationRun).where(
                CalculationRun.project_id == project_id,
                CalculationRun.owner_id == owner_id,
                CalculationRun.scenario_id == scenario.id,
                CalculationRun.calculation_type == calc_type,
                CalculationRun.input_hash == response["input_hash"],
            )
        )
        if existing is None:
            existing = CalculationRun(
                project_id=project_id,
                owner_id=owner_id,
                scenario_id=scenario.id,
                calculation_type=calc_type,
                status=response["status"],
                calculation_version=response["calculation_version"],
                input_hash=response["input_hash"],
                input_snapshot=calc_snapshot,
                method=response["method"],
                assumptions=response["assumptions"],
                sources=response["sources"],
                warnings=response["warnings"],
                missing_inputs=response["missing_inputs"],
                results=response["results"],
            )
            session.add(existing)
            session.flush()
        executed.append({
            "calculation_type": calc_type,
            "status": existing.status,
            "missing_inputs": existing.missing_inputs,
        })
    return executed


def _run_scenario_engineering_model(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    user: Any,
    scenario: ProcessScenario,
    snapshot: dict[str, Any],
    basis: dict[str, Any],
) -> dict[str, Any] | None:
    from backend.app.api.engineering_models import run_engineering_model

    technology = session.get(CaptureTechnologyRegistry, scenario.technology_code)
    if technology is None:
        return None
    mode_name = mode_from_scenario(session, scenario, technology)
    _family, _mode, model_id = technology_family(mode_name)
    if not model_id or model_id in {"PHYS-ABSORPTION-1", "CAL-LOOP-IECM-2017-1"}:
        return {
            "model_id": model_id or "none",
            "status": "blocked",
            "missing_inputs": [
                f"Model '{model_id}' is not supported for automatic steady-state execution."
                if model_id
                else f"No registered engineering model matches '{mode_name}'."
            ],
        }

    material = (
        session.scalar(
            select(MaterialRecord).where(
                MaterialRecord.id == scenario.material_id,
                MaterialRecord.project_id == project_id,
                MaterialRecord.owner_id == owner_id,
            )
        )
        if scenario.material_id
        else None
    )

    model_payload: dict[str, Any] = {}
    override = (snapshot.get("operating_overrides") or {}).get("co2_capture_fraction")
    if isinstance(override, dict) and override.get("value") is not None:
        try:
            frac = float(str(override["value"]))
            if str(override.get("unit") or "").strip().casefold() in {"%", "percent"}:
                frac /= 100.0
            model_payload["target_capture_fraction"] = frac
        except (TypeError, ValueError):
            pass

    hours_override = (snapshot.get("operating_overrides") or {}).get("operating_hours_per_year")
    if isinstance(hours_override, dict) and hours_override.get("value") is not None:
        try:
            model_payload["operating_hours_per_year"] = float(str(hours_override["value"]))
        except (TypeError, ValueError):
            pass

    if model_id == "MEA-IECM-2019-1":
        lean = _material_prop_float(material, "lean_loading_mol_mol", "lean_loading")
        rich = _material_prop_float(material, "rich_loading_mol_mol", "rich_loading")
        if lean is not None:
            model_payload["lean_loading"] = lean
        if rich is not None:
            model_payload["rich_loading"] = rich
        if "operating_hours_per_year" not in model_payload:
            energy_defaults = _phase3_inputs_for_snapshot(snapshot, "energy")
            if energy_defaults.get("operating_hours_per_year") is not None:
                model_payload["operating_hours_per_year"] = float(energy_defaults["operating_hours_per_year"])

    try:
        return run_engineering_model(
            project_id=project_id,
            scenario_id=scenario.id,
            model_id=model_id,
            payload=model_payload,
            session=session,
            user=user,
        )
    except HTTPException as error:
        reason = str(error.detail)
        fallback_hash = _hash_payload({
            "basis_revision": basis["revision"],
            "scenario_id": str(scenario.id),
            "model_id": model_id,
            "blocked": reason,
        })
        existing = session.scalar(
            select(EngineeringModelRun).where(
                EngineeringModelRun.project_id == project_id,
                EngineeringModelRun.owner_id == owner_id,
                EngineeringModelRun.scenario_id == scenario.id,
                EngineeringModelRun.model_id == model_id,
                EngineeringModelRun.input_hash == fallback_hash,
            )
        )
        if existing is None:
            existing = EngineeringModelRun(
                project_id=project_id,
                owner_id=owner_id,
                scenario_id=scenario.id,
                engineering_basis_version=basis["revision"],
                basis_revision=basis["revision"],
                model_id=model_id,
                model_version="1.0.0",
                technology_id=str(scenario.technology_code),
                material_id=scenario.material_id,
                input_hash=fallback_hash,
                input_values=model_payload,
                input_units={},
                input_source_ids=[],
                assumptions=[],
                output_values={},
                output_units={},
                balance_errors={},
                warnings=[reason],
                missing_inputs=[reason],
                limitations=[],
                evidence_references=[MODEL_SOURCES.get("IECM-AMINE-2019", {})] if model_id.startswith("MEA") else [],
                status="blocked",
                is_stale=False,
                stale_reason=None,
            )
            session.add(existing)
            session.flush()
        return {"model_id": model_id, "status": "blocked", "missing_inputs": [reason]}


def _run_phase3_suite(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario: ProcessScenario,
    snapshot: dict[str, Any],
) -> None:
    energy_req = {"energy": _phase3_inputs_for_snapshot(snapshot, "energy")}
    energy_res = calculate_energy_phase3(energy_req, snapshot)
    existing_energy = session.scalar(
        select(MP3EnergyRun).where(
            MP3EnergyRun.project_id == project_id,
            MP3EnergyRun.owner_id == owner_id,
            MP3EnergyRun.scenario_id == scenario.id,
            MP3EnergyRun.input_hash == energy_res["input_hash"],
        )
    )
    if existing_energy is None:
        session.add(MP3EnergyRun(
            project_id=project_id,
            owner_id=owner_id,
            scenario_id=scenario.id,
            status=energy_res["status"],
            input_snapshot=_json_safe({"analysis_inputs": energy_req, "scenario_snapshot": snapshot}),
            input_hash=energy_res["input_hash"],
            method=energy_res["method"],
            results=energy_res["results"],
            missing_inputs=energy_res["missing_inputs"],
            warnings=energy_res["warnings"],
        ))

    carbon_req = {"carbon_accounting": _phase3_inputs_for_snapshot(snapshot, "carbon")}
    carbon_res = calculate_carbon_accounting_phase3(carbon_req, snapshot)
    existing_carbon = session.scalar(
        select(MP3CarbonRun).where(
            MP3CarbonRun.project_id == project_id,
            MP3CarbonRun.owner_id == owner_id,
            MP3CarbonRun.scenario_id == scenario.id,
            MP3CarbonRun.input_hash == carbon_res["input_hash"],
        )
    )
    if existing_carbon is None:
        session.add(MP3CarbonRun(
            project_id=project_id,
            owner_id=owner_id,
            scenario_id=scenario.id,
            status=carbon_res["status"],
            input_snapshot=_json_safe({"analysis_inputs": carbon_req, "scenario_snapshot": snapshot}),
            input_hash=carbon_res["input_hash"],
            method=carbon_res["method"],
            results=carbon_res["results"],
            missing_inputs=carbon_res["missing_inputs"],
            warnings=carbon_res["warnings"],
        ))

    tea_inputs = _phase3_inputs_for_snapshot(snapshot, "tea")
    if energy_req["energy"]:
        tea_inputs = {**tea_inputs, "energy": {**energy_req["energy"], **(tea_inputs.get("energy") if isinstance(tea_inputs.get("energy"), dict) else {})}}
    if carbon_res.get("status") == "ready" and isinstance(carbon_res.get("results"), dict):
        avoided_kg_s = carbon_res["results"].get("net_avoided_co2_kg_s")
        op_h = tea_inputs.get("operating_hours_per_year") or energy_req["energy"].get("operating_hours_per_year")
        if avoided_kg_s is not None and op_h is not None:
            try:
                tea_inputs.setdefault(
                    "net_avoided_co2_tonnes_per_year",
                    float(avoided_kg_s) * 3600.0 * float(op_h) / 1000.0,
                )
            except (TypeError, ValueError):
                pass
    tea_req = {"tea": tea_inputs}
    tea_res = calculate_tea(tea_req, snapshot)
    existing_tea = session.scalar(
        select(MP3TEARun).where(
            MP3TEARun.project_id == project_id,
            MP3TEARun.owner_id == owner_id,
            MP3TEARun.scenario_id == scenario.id,
            MP3TEARun.input_hash == tea_res["input_hash"],
        )
    )
    if existing_tea is None:
        session.add(MP3TEARun(
            project_id=project_id,
            owner_id=owner_id,
            scenario_id=scenario.id,
            status=tea_res["status"],
            input_snapshot=_json_safe({"analysis_inputs": tea_req, "scenario_snapshot": snapshot}),
            input_hash=tea_res["input_hash"],
            method=tea_res["method"],
            results=tea_res["results"],
            missing_inputs=tea_res["missing_inputs"],
            warnings=tea_res["warnings"],
        ))
    session.flush()


def _hydrate_scenario_snapshot(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    scenario: ProcessScenario,
) -> dict[str, Any]:
    snapshot = dict(scenario.input_snapshot) if isinstance(scenario.input_snapshot, dict) else {}
    if scenario.source_id is not None and not isinstance(snapshot.get("source"), dict):
        source = session.scalar(
            select(ProcessSource).where(
                ProcessSource.id == scenario.source_id,
                ProcessSource.project_id == project_id,
                ProcessSource.owner_id == owner_id,
            )
        )
        if source is not None:
            snapshot["source"] = {
                "id": str(source.id),
                "industry_code": source.industry_code,
                "name": source.name,
                "source_category": source.source_category,
                "metadata_values": source.metadata_values,
                "data_classification": source.data_classification,
                "verification_status": source.verification_status,
                "source_reference": source.source_reference,
            }
    if scenario.gas_stream_id is not None and not isinstance(snapshot.get("gas_stream"), dict):
        stream = session.scalar(
            select(GasStream).where(
                GasStream.id == scenario.gas_stream_id,
                GasStream.project_id == project_id,
                GasStream.owner_id == owner_id,
            )
        )
        if stream is not None:
            snapshot["gas_stream"] = {
                "id": str(stream.id),
                "name": stream.name,
                "industry_code": stream.industry_code,
                "source_id": str(stream.source_id) if stream.source_id else None,
                "composition_basis": stream.composition_basis,
                "components": stream.components,
                "conditions": stream.conditions,
                "data_classification": stream.data_classification,
                "verification_status": stream.verification_status,
                "source_reference": stream.source_reference,
            }
    if scenario.technology_code and not isinstance(snapshot.get("capture_technology"), dict):
        technology = session.get(CaptureTechnologyRegistry, scenario.technology_code)
        if technology is not None:
            snapshot["capture_technology"] = {
                "code": technology.code,
                "name": technology.name,
                "description": technology.description,
                "is_builtin": technology.is_builtin,
            }
    if scenario.configuration_id is not None and not isinstance(snapshot.get("process_configuration"), dict):
        configuration = session.scalar(
            select(ProcessConfiguration).where(
                ProcessConfiguration.id == scenario.configuration_id,
                ProcessConfiguration.project_id == project_id,
                ProcessConfiguration.owner_id == owner_id,
            )
        )
        if configuration is not None:
            snapshot["process_configuration"] = {
                "id": str(configuration.id),
                "technology_code": configuration.technology_code,
                "name": configuration.name,
                "adsorber_type": configuration.adsorber_type,
                "cycle_metadata": configuration.cycle_metadata,
                "operating_conditions": configuration.operating_conditions,
                "data_classification": configuration.data_classification,
            }
    if scenario.material_id is not None and not isinstance(snapshot.get("material"), dict):
        material = session.scalar(
            select(MaterialRecord).where(
                MaterialRecord.id == scenario.material_id,
                MaterialRecord.project_id == project_id,
                MaterialRecord.owner_id == owner_id,
            )
        )
        if material is not None:
            snapshot["material"] = {
                "id": str(material.id),
                "name": material.name,
                "material_family": material.material_family,
                "supported_technologies": material.supported_technologies or [],
                "properties": material.properties,
                "source_reference": material.source_reference,
            }
    return snapshot


def execute_full_project_workflow(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    user: Any,
    scenario_id: UUID | None = None,
) -> dict[str, Any]:
    from backend.app.api.workflow import run_pilot_assessment

    register_builtin_equation_catalog(session)
    basis = build_project_engineering_basis(session, project_id, owner_id)

    if scenario_id is not None:
        target_scenarios = list(
            session.scalars(
                select(ProcessScenario).where(
                    ProcessScenario.id == scenario_id,
                    ProcessScenario.project_id == project_id,
                    ProcessScenario.owner_id == owner_id,
                )
            )
        )
    else:
        target_scenarios = list(
            session.scalars(
                select(ProcessScenario)
                .where(
                    ProcessScenario.project_id == project_id,
                    ProcessScenario.owner_id == owner_id,
                )
                .order_by(ProcessScenario.created_at.asc())
                .limit(10)
            )
        )

    _ensure_screening_run(
        session,
        project_id,
        owner_id,
        target_scenarios[0] if target_scenarios else None,
    )

    executed_scenarios: list[dict[str, Any]] = []
    for scenario in target_scenarios:
        base_snapshot = _hydrate_scenario_snapshot(session, project_id, owner_id, scenario)
        snapshot = enrich_scenario_snapshot(base_snapshot, basis)
        _ensure_material_assessment(session, project_id, owner_id, scenario, basis)
        calcs = _run_calculation_suite(session, project_id, owner_id, scenario, snapshot)
        model_result = _run_scenario_engineering_model(
            session, project_id, owner_id, user, scenario, snapshot, basis
        )
        synth = synthesize_project_process(session, project_id, owner_id, scenario)
        _run_phase3_suite(session, project_id, owner_id, scenario, snapshot)
        pilot_result = run_pilot_assessment(
            project_id=project_id,
            scenario_id=scenario.id,
            session=session,
            user=user,
        )
        executed_scenarios.append({
            "scenario_id": str(scenario.id),
            "scenario_name": scenario.name,
            "model_status": (model_result or {}).get("status"),
            "synthesis_status": synth.status,
            "pilot_status": pilot_result.get("status"),
            "calculations": calcs,
        })

    session.commit()
    return {
        "basis_revision": basis["revision"],
        "scenarios_executed": executed_scenarios,
    }
