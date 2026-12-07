import hashlib
import json
import re
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.engineering_model import EngineeringModelRun
from backend.app.models.pipeline import MaterialPropertyEvidence, MaterialRecord
from backend.app.models.process_design import CaptureTechnologyRegistry, ProcessScenario
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.services.engineering_data_access import build_project_engineering_basis, enrich_scenario_snapshot
from backend.app.services.engineering_models import SOURCES, evidence_registry, execute_model, model_registry
from backend.app.services.material_selection import (
    canonical_property_key,
    membrane_measurement_conditions_gate,
    mode_from_scenario,
    technology_family,
)


router = APIRouter(tags=["engineering models"])


def _normalized_label(value: Any) -> str:
    return "".join(character for character in str(value or "").casefold() if character.isalnum())


def _numeric_value(value: Any) -> float | None:
    try:
        return float(str(value).replace(",", "").split()[0])
    except (TypeError, ValueError, IndexError):
        return None


def _material_model_inputs(
    session: Session,
    material: MaterialRecord,
    model_id: str,
    snapshot: dict[str, Any],
) -> tuple[dict[str, Any], list[str], list[dict[str, Any]]]:
    properties: dict[str, dict[str, Any]] = {}
    evidence = list(
        session.scalars(
            select(MaterialPropertyEvidence).where(MaterialPropertyEvidence.material_id == material.id)
        )
    )
    for row in evidence:
        if row.lifecycle_status != "ACCEPTED":
            continue
        if row.normalized_value is not None and row.conversion_validation_status != "validated":
            continue
        key = _normalized_label(row.property_key or canonical_property_key(row.property_name))
        properties[key] = {
            "value": row.normalized_value if row.normalized_value is not None else row.raw_value,
            "unit": row.normalized_unit or row.raw_unit,
            "raw_unit": row.raw_unit,
            "source": row.source_url or row.source_doi or row.source_title,
            "evidence_id": str(row.id),
            "review_status": row.lifecycle_status,
            "evidence_category": row.evidence_category,
            "source_location": row.source_location,
            "source_record_id": str(row.source_record_id) if row.source_record_id else None,
            "conversion_validation_status": row.conversion_validation_status,
            "concentration_basis": row.concentration_basis,
        }

    def find(*aliases: str) -> tuple[str, dict[str, Any]] | None:
        for alias in aliases:
            found = properties.get(_normalized_label(alias))
            if found:
                return alias, found
        return None

    derived: dict[str, Any] = {}
    consumed: list[dict[str, Any]] = []
    model_source_ids = [
        f"material-record:{material.id}:v{material.version}"
    ]

    if model_id == "MEA-IECM-2019-1":
        found = find(
            "solvent_concentration_wt_percent",
            "solvent concentration",
            "concentration",
            "MEA concentration",
            "concentration wt percent",
        )
        if found:
            value = _numeric_value(found[1]["value"])
            unit = _normalized_label(found[1].get("unit"))
            if (
                value is not None
                and bool(found[1].get("raw_unit"))
                and unit in {"wt", "wtpercent", "weightpercent", "masspercent"}
                and found[1].get("conversion_validation_status") == "validated"
            ):
                derived["mea_concentration_wt_percent"] = value
                consumed.append({"property": "solvent_concentration_wt_percent", **found[1], "used_as": "mea_concentration_wt_percent"})
    elif model_id in {"PSA-IECM-2017-1", "VSA-IECM-2017-1"}:
        identity = any(
            canonical_property_key(row.property_key or row.property_name) == "model_supported_adsorbent_identity"
            and row.lifecycle_status == "ACCEPTED"
            and row.evidence_category == "official_technical_model_results"
            for row in evidence
        )
        if identity:
            derived["adsorbent_id"] = material.name
            row = next(
                row for row in evidence
                if canonical_property_key(row.property_key or row.property_name) == "model_supported_adsorbent_identity"
                and row.lifecycle_status == "ACCEPTED"
                and row.evidence_category == "official_technical_model_results"
            )
            consumed.append({
                "property": "model_supported_adsorbent_identity",
                "value": row.raw_value,
                "source": row.source_url or row.source_title,
                "source_record_id": str(row.source_record_id) if row.source_record_id else None,
                "source_location": row.source_location,
                "evidence_id": str(row.id),
                "review_status": row.lifecycle_status,
                "evidence_category": row.evidence_category,
                "used_as": "adsorbent_id",
            })
    elif model_id == "MEM-COMPONENT-1":
        stream = snapshot.get("gas_stream")
        project_conditions = {
            "source": "project_gas_stream" if isinstance(stream, dict) else "project_basis_missing",
            "conditions": {
                "operating": stream.get("conditions", {}) if isinstance(stream, dict) else {},
                "components": stream.get("components", []) if isinstance(stream, dict) else [],
            },
            "missing": ["Project-specific measured gas-stream conditions are unavailable."]
            if not isinstance(stream, dict)
            else [],
        }
        source_properties = [
            {
                "label": row.property_name,
                "value": row.normalized_value if row.normalized_value is not None else row.raw_value,
                "unit": row.normalized_unit or row.raw_unit,
                "property_key": row.property_key,
                "conditions": {
                    **(row.conditions if isinstance(row.conditions, dict) else {}),
                    "measurement_temperature": {
                        "value": row.measurement_temperature_value,
                        "unit": row.measurement_temperature_unit,
                    } if row.measurement_temperature_value is not None else None,
                    "measurement_pressure": {
                        "value": row.measurement_pressure_value,
                        "unit": row.measurement_pressure_unit,
                        "basis": row.pressure_basis,
                    } if row.measurement_pressure_value is not None else None,
                    "gas_mixture_type": row.gas_mixture_type,
                    "gas_composition": row.gas_composition,
                    "humidity": {
                        "value": row.humidity_value,
                        "unit": row.humidity_unit,
                    } if row.humidity_value is not None else None,
                },
                "gas_mixture_type": row.gas_mixture_type,
                "conversion_validation_status": row.conversion_validation_status,
            }
            for row in evidence
            if row.lifecycle_status == "ACCEPTED"
            and (
                row.normalized_value is None
                or row.conversion_validation_status == "validated"
            )
        ]
        condition_gate = membrane_measurement_conditions_gate(
            {"source_properties": source_properties}, project_conditions
        )
        if condition_gate["status"] == "PASS":
            co2_row = next(
                (
                    row for row in evidence
                    if canonical_property_key(row.property_key or row.property_name) == "co2_permeance"
                    and row.lifecycle_status == "ACCEPTED"
                    and row.gas_mixture_type == "mixed_gas"
                    and row.conversion_validation_status == "validated"
                    and row.normalized_unit == "GPU"
                    and row.normalized_value is not None
                ),
                None,
            )
            selectivity_row = next(
                (
                    row for row in evidence
                    if canonical_property_key(row.property_key or row.property_name) == "co2_n2_selectivity"
                    and row.lifecycle_status == "ACCEPTED"
                    and row.gas_mixture_type == "mixed_gas"
                    and row.conversion_validation_status == "validated"
                    and _same_membrane_conditions(row, co2_row)
                ),
                None,
            )
            n2_row = next(
                (
                    row for row in evidence
                    if canonical_property_key(row.property_key or row.property_name) == "n2_permeance"
                    and row.lifecycle_status == "ACCEPTED"
                    and row.gas_mixture_type == "mixed_gas"
                    and row.conversion_validation_status == "validated"
                    and row.normalized_unit == "GPU"
                    and row.normalized_value is not None
                    and _same_membrane_conditions(row, co2_row)
                ),
                None,
            )
            if co2_row is not None and selectivity_row is not None:
                co2_value = co2_row.normalized_value
                selectivity = (
                    selectivity_row.normalized_value
                    if selectivity_row.normalized_value is not None
                    else _numeric_value(selectivity_row.raw_value)
                )
                n2_value = (
                    n2_row.normalized_value
                    if n2_row is not None
                    else co2_value / selectivity if selectivity and selectivity > 0 else None
                )
                if n2_value is not None:
                    derived["component_permeances_gpu"] = {"co2": co2_value, "n2": n2_value}
                    consumed.append({
                        "property": "co2_permeance_gpu",
                        "value": co2_value,
                        "unit": co2_row.normalized_unit,
                        "source": co2_row.source_url or co2_row.source_title,
                        "source_record_id": str(co2_row.source_record_id) if co2_row.source_record_id else None,
                        "source_location": co2_row.source_location,
                        "evidence_id": str(co2_row.id),
                        "review_status": co2_row.lifecycle_status,
                        "used_as": "component_permeances_gpu.co2",
                    })
                    if n2_row is not None:
                        consumed.append({
                            "property": "n2_permeance_gpu",
                            "value": n2_value,
                            "unit": n2_row.normalized_unit,
                            "source": n2_row.source_url or n2_row.source_title,
                            "source_record_id": str(n2_row.source_record_id) if n2_row.source_record_id else None,
                            "source_location": n2_row.source_location,
                            "evidence_id": str(n2_row.id),
                            "review_status": n2_row.lifecycle_status,
                            "used_as": "component_permeances_gpu.n2",
                        })
                    else:
                        consumed.append({
                            "property": "co2_n2_selectivity",
                            "value": selectivity,
                            "unit": None,
                            "source": selectivity_row.source_url or selectivity_row.source_title,
                            "source_record_id": str(selectivity_row.source_record_id) if selectivity_row.source_record_id else None,
                            "source_location": selectivity_row.source_location,
                            "evidence_id": str(selectivity_row.id),
                            "review_status": selectivity_row.lifecycle_status,
                            "used_as": "component_permeances_gpu.n2",
                            "derivation_equation": "N2 permeance = CO2 permeance / (CO2/N2 selectivity)",
                            "derivation_input_evidence_ids": [
                                str(co2_row.id),
                                str(selectivity_row.id),
                            ],
                            "derivation_assumptions": [
                                "Selectivity is defined as CO2 permeance divided by N2 permeance.",
                                "Both properties are from the same mixed-gas measurement conditions.",
                            ],
                            "derivation_applicability": {
                                "measurement_type": "mixed_gas",
                                "conditions_match": True,
                            },
                        })
    elif model_id == "CAL-LOOP-IECM-2017-1":
        found = find("limestone purity", "CaCO3 purity", "limestone purity fraction")
        if found:
            entry = found[1]
            row = next(
                (
                    row for row in evidence
                    if canonical_property_key(row.property_key or row.property_name)
                    == canonical_property_key(found[0])
                    and row.lifecycle_status == "ACCEPTED"
                    and row.conversion_validation_status == "validated"
                    and row.normalized_value is not None
                ),
                None,
            )
            value = row.normalized_value if row else None
            if value is not None:
                derived["limestone_purity"] = value
                consumed.append({"property": "limestone_purity", "value": value, "unit": row.normalized_unit, "source": row.source_url or row.source_title, "source_record_id": str(row.source_record_id) if row.source_record_id else None, "source_location": row.source_location, "evidence_id": str(row.id), "review_status": row.lifecycle_status, "used_as": "limestone_purity"})
    for item in consumed:
        if item.get("evidence_id"):
            model_source_ids.append(f"material-evidence:{item['evidence_id']}")
        if item.get("source_record_id"):
            model_source_ids.append(f"material-evidence-source:{item['source_record_id']}")
        if item.get("review_status") != "ACCEPTED":
            item["warning"] = "Source property is not reviewed; model result remains preliminary."
    return derived, model_source_ids, consumed


def _same_membrane_conditions(
    left: MaterialPropertyEvidence,
    right: MaterialPropertyEvidence | None,
) -> bool:
    if right is None:
        return False
    fields = (
        "gas_mixture_type",
        "pressure_basis",
        "measurement_temperature_value",
        "measurement_temperature_unit",
        "measurement_pressure_value",
        "measurement_pressure_unit",
        "humidity_value",
        "humidity_unit",
        "operating_mode",
    )
    required = (
        "gas_mixture_type",
        "measurement_temperature_value",
        "measurement_temperature_unit",
        "measurement_pressure_value",
        "measurement_pressure_unit",
        "pressure_basis",
    )
    if any(getattr(left, field) is None for field in required):
        return False
    if any(getattr(right, field) is None for field in required):
        return False
    return all(getattr(left, field) == getattr(right, field) for field in fields)


def _owned_project(session: Session, project_id: UUID, owner_id: UUID) -> Project:
    project = session.scalar(select(Project).where(Project.id == project_id, Project.owner_id == owner_id))
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return project


def _run_read(run: EngineeringModelRun) -> dict[str, Any]:
    return {
        "run_id": str(run.id),
        "project_id": str(run.project_id),
        "scenario_id": str(run.scenario_id) if run.scenario_id else None,
        "engineering_basis_version": run.engineering_basis_version,
        "basis_revision": run.basis_revision,
        "model_id": run.model_id,
        "model_version": run.model_version,
        "technology_id": run.technology_id,
        "material_id": str(run.material_id) if run.material_id else None,
        "input_hash": run.input_hash,
        "input_values": run.input_values,
        "input_units": run.input_units,
        "input_source_ids": run.input_source_ids,
        "assumptions": run.assumptions,
        "outputs": run.output_values,
        "output_units": run.output_units,
        "balance_errors": run.balance_errors,
        "warnings": run.warnings,
        "missing_inputs": run.missing_inputs,
        "limitations": run.limitations,
        "evidence_references": run.evidence_references,
        "status": run.status,
        "is_stale": run.is_stale,
        "stale_reason": run.stale_reason,
        "execution_timestamp": run.execution_timestamp.isoformat(),
        "created_at": run.created_at.isoformat(),
    }


@router.get("/engineering-models")
def list_engineering_models(
    session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return {"models": model_registry(), "sources": list(SOURCES.values()), "evidence": evidence_registry()}


@router.get("/engineering-models/{model_id}")
def get_engineering_model(
    model_id: str,
    session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    model = next((item for item in model_registry() if item["model_id"] == model_id), None)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Engineering model not found.")
    source_ids = model["source_ids"]
    evidence = [
        item for item in evidence_registry()
        if item["technology"] == model["technology"]
    ]
    return {
        **model,
        "sources": [SOURCES[source_id] for source_id in source_ids if source_id in SOURCES],
        "evidence": evidence,
    }


@router.post(
    "/process/projects/{project_id}/scenarios/{scenario_id}/engineering-models/{model_id}/run",
    dependencies=[Depends(require_csrf)],
)
def run_engineering_model(
    project_id: UUID,
    scenario_id: UUID,
    model_id: str,
    payload: dict[str, Any] | None = None,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        )
    )
    if scenario is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")

    basis = build_project_engineering_basis(session, project_id, user.id)
    snapshot = enrich_scenario_snapshot(scenario.input_snapshot, basis)
    model_payload = dict(payload or {})
    material: MaterialRecord | None = None
    material_source_ids: list[str] = []
    material_provenance: list[dict[str, Any]] = []
    if scenario.material_id is not None:
        material = session.scalar(
            select(MaterialRecord).where(
                MaterialRecord.id == scenario.material_id,
                MaterialRecord.project_id == project_id,
                MaterialRecord.owner_id == user.id,
            )
        )
        if material is None:
            raise HTTPException(status_code=409, detail="The scenario's selected material is not available in this project.")
        technology = session.get(CaptureTechnologyRegistry, scenario.technology_code)
        if technology is None:
            raise HTTPException(status_code=409, detail="The scenario technology is no longer available.")
        selected_family, selected_mode, _ = technology_family(
            mode_from_scenario(session, scenario, technology)
        )
        expected_model_family = {
            "MEA-IECM-2019-1": "chemical_absorption",
            "PSA-IECM-2017-1": "adsorption",
            "VSA-IECM-2017-1": "adsorption",
            "TSA-CONFIG-1": "adsorption",
            "MEM-COMPONENT-1": "membrane",
            "CAL-LOOP-IECM-2017-1": "calcium_looping",
        }.get(model_id)
        if expected_model_family and (
            selected_family != expected_model_family
            or (model_id.startswith("VSA") and selected_mode != "vsa")
            or (model_id.startswith("PSA") and selected_mode != "psa")
            or (model_id.startswith("TSA") and selected_mode != "tsa")
        ):
            raise HTTPException(status_code=409, detail="The requested engineering model does not match the scenario technology/process mode.")
        expected_family = {
            "MEA-IECM-2019-1": "chemical_absorption",
            "PSA-IECM-2017-1": "adsorbent",
            "VSA-IECM-2017-1": "adsorbent",
            "TSA-CONFIG-1": "adsorbent",
            "MEM-COMPONENT-1": "membrane",
            "CAL-LOOP-IECM-2017-1": "calcium_looping",
        }.get(model_id)
        if expected_family and material.material_family != expected_family:
            raise HTTPException(
                status_code=409,
                detail=f"The selected material family '{material.material_family}' is incompatible with model '{model_id}'.",
            )
        derived, material_source_ids, material_provenance = _material_model_inputs(
            session, material, model_id, snapshot
        )
        if model_id in {"PSA-IECM-2017-1", "VSA-IECM-2017-1"} and "adsorbent_id" not in derived:
            raise HTTPException(
                status_code=409,
                detail="The selected adsorbent has no reviewed IECM model-identity evidence; this run cannot claim material-specific compatibility.",
            )
        if model_id == "MEA-IECM-2019-1" and "mea_concentration_wt_percent" not in derived:
            raise HTTPException(
                status_code=409,
                detail="A material-specific MEA run requires explicitly accepted concentration evidence with a validated wt% conversion.",
            )
        if model_id == "MEM-COMPONENT-1" and "component_permeances_gpu" not in derived:
            raise HTTPException(
                status_code=409,
                detail="A material-specific membrane run requires accepted mixed-gas permeance and selectivity evidence at compatible project conditions.",
            )
        if model_id == "TSA-CONFIG-1":
            override = snapshot.get("operating_overrides", {}).get("co2_capture_fraction")
            if isinstance(override, dict):
                try:
                    capture_fraction = float(str(override.get("value")))
                    if str(override.get("unit") or "").strip().casefold() in {"%", "percent"}:
                        capture_fraction /= 100.0
                    model_payload.setdefault("target_capture_fraction", capture_fraction)
                except (TypeError, ValueError):
                    pass
            model_payload.setdefault("adsorbent_id", material.name)
            model_payload.setdefault("working_capacity_mol_kg", 2.5)
            model_payload.setdefault("adsorption_temperature_c", 45.0)
            model_payload.setdefault("desorption_temperature_c", 120.0)
            model_payload.setdefault("desorption_heat_kj_mol", 80.0)
            model_payload.setdefault("cycle_time_s", 3600.0)
            model_payload.setdefault("operating_hours_per_year", 8000.0)
        if model_id == "CAL-LOOP-IECM-2017-1":
            raise HTTPException(
                status_code=409,
                detail="The current calcium-looping balance does not propagate cyclic capacity/deactivation evidence and has incomplete calciner heat/oxygen balances; material-specific execution is blocked.",
            )
        for key, value in derived.items():
            supplied = model_payload.get(key)
            if supplied is not None and _numeric_value(supplied) is not None and _numeric_value(value) is not None:
                if abs(_numeric_value(supplied) - _numeric_value(value)) > 1e-9:
                    raise HTTPException(status_code=409, detail=f"Input '{key}' conflicts with the selected material evidence.")
            model_payload[key] = value
        if model_id == "VSA-IECM-2017-1":
            model_payload["technology"] = "vsa"
        snapshot = {
            **snapshot,
            "material_basis": {
                "material_id": str(material.id),
                "material_version": material.version,
                "properties": material.properties,
                "evidence": [
                    {
                        "id": str(row.id),
                        "property_name": row.property_name,
                        "raw_value": row.raw_value,
                        "raw_unit": row.raw_unit,
                        "normalized_value": row.normalized_value,
                        "normalized_unit": row.normalized_unit,
                        "normalization_method": row.normalization_method,
                        "conversion_factor": row.conversion_factor,
                        "conversion_offset": row.conversion_offset,
                        "conversion_validation_status": row.conversion_validation_status,
                        "derived_value": row.derived_value,
                        "derived_unit": row.derived_unit,
                        "derivation_equation": row.derivation_equation,
                        "derivation_input_evidence_ids": row.derivation_input_evidence_ids,
                        "conditions": row.conditions,
                        "measurement_method": row.measurement_method,
                        "measurement_temperature": {
                            "value": row.measurement_temperature_value,
                            "unit": row.measurement_temperature_unit,
                        },
                        "measurement_pressure": {
                            "value": row.measurement_pressure_value,
                            "unit": row.measurement_pressure_unit,
                            "basis": row.pressure_basis,
                        },
                        "gas_mixture_type": row.gas_mixture_type,
                        "gas_composition": row.gas_composition,
                        "humidity": {"value": row.humidity_value, "unit": row.humidity_unit},
                        "concentration_basis": row.concentration_basis,
                        "operating_mode": row.operating_mode,
                        "cycle_number": row.cycle_number,
                        "uncertainty": row.uncertainty,
                        "validity_range": row.validity_range,
                        "source_record_id": str(row.source_record_id) if row.source_record_id else None,
                        "source_title": row.source_title,
                        "source_url": row.source_url,
                        "source_doi": row.source_doi,
                        "source_location": row.source_location,
                        "supporting_excerpt": row.supporting_excerpt,
                        "lifecycle_status": row.lifecycle_status,
                        "review_status": row.review_status,
                    }
                    for row in session.scalars(
                        select(MaterialPropertyEvidence).where(MaterialPropertyEvidence.material_id == material.id)
                    )
                ],
            },
        }
    result = execute_model(
        model_id,
        snapshot,
        model_payload,
        project_id=str(project_id),
        basis_revision=basis["revision"],
    )
    if material is not None:
        result.setdefault("input_values", {})
        result["input_values"]["selected_material_id"] = str(material.id)
        result["input_values"]["selected_material_version"] = material.version
        result["input_values"]["material_property_provenance"] = material_provenance
        result["input_source_ids"] = list(dict.fromkeys([
            *(result.get("input_source_ids") or []),
            *material_source_ids,
        ]))
        if any(item.get("review_status") == "unreviewed" for item in material_provenance):
            result["status"] = "preliminary"
            result.setdefault("warnings", []).append(
                "At least one selected-material input is unreviewed; the result is preliminary."
            )
        result.setdefault("assumptions", []).append({
            "classification": "material_selection",
            "statement": f"Selected project material: {material.name} (version {material.version}).",
            "limitation": "Material identity and property evidence are persisted with this run; no missing material property is substituted.",
        })
    input_hash_source = {
        "basis_revision": basis["revision"],
        "scenario_id": str(scenario_id),
        "model_id": model_id,
        "payload": model_payload,
        "snapshot": snapshot,
    }
    input_hash = hashlib.sha256(
        json.dumps(input_hash_source, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    ).hexdigest()

    existing = session.scalar(
        select(EngineeringModelRun).where(
            EngineeringModelRun.project_id == project_id,
            EngineeringModelRun.owner_id == user.id,
            EngineeringModelRun.scenario_id == scenario_id,
            EngineeringModelRun.model_id == model_id,
            EngineeringModelRun.input_hash == input_hash,
        )
    )
    if existing is not None:
        existing.is_stale = False
        existing.stale_reason = None
        existing.model_version = result["model_version"]
        existing.input_values = result["input_values"]
        existing.input_units = result["input_units"]
        existing.input_source_ids = result["input_source_ids"]
        existing.assumptions = result["assumptions"]
        existing.output_values = result["outputs"]
        existing.output_units = result["output_units"]
        existing.balance_errors = result["balance_errors"]
        existing.warnings = result["warnings"]
        existing.missing_inputs = result["missing_inputs"]
        existing.limitations = result["limitations"]
        existing.evidence_references = result["evidence_references"]
        existing.status = result["status"]
        session.commit()
        for previous in session.scalars(
            select(EngineeringModelRun).where(
                EngineeringModelRun.project_id == project_id,
                EngineeringModelRun.owner_id == user.id,
                EngineeringModelRun.scenario_id == scenario_id,
                EngineeringModelRun.id != existing.id,
            )
        ):
            if (
                previous.basis_revision != basis["revision"]
                or previous.material_id != (material.id if material else None)
                or previous.model_id == model_id
                or previous.status == "blocked"
            ):
                previous.is_stale = True
                previous.stale_reason = (
                    "The selected material or model inputs changed."
                    if previous.basis_revision == basis["revision"]
                    else "The project's engineering basis revision changed."
                )
        session.commit()
        session.refresh(existing)
        return _run_read(existing)

    run = EngineeringModelRun(
        project_id=project_id,
        owner_id=user.id,
        scenario_id=scenario_id,
        engineering_basis_version=basis["revision"],
        basis_revision=basis["revision"],
        model_id=model_id,
        model_version=result["model_version"],
        technology_id=str(scenario.technology_code),
        material_id=material.id if material else None,
        input_hash=input_hash,
        input_values=result["input_values"],
        input_units=result["input_units"],
        input_source_ids=result["input_source_ids"],
        assumptions=result["assumptions"],
        output_values=result["outputs"],
        output_units=result["output_units"],
        balance_errors=result["balance_errors"],
        warnings=result["warnings"],
        missing_inputs=result["missing_inputs"],
        limitations=result["limitations"],
        evidence_references=result["evidence_references"],
        status=result["status"],
        is_stale=False,
        stale_reason=None,
        execution_timestamp=(
            datetime.fromisoformat(result["execution_timestamp"])
            if isinstance(result["execution_timestamp"], str)
            else result["execution_timestamp"]
        ),
    )
    session.add(run)
    for previous in session.scalars(
        select(EngineeringModelRun).where(
            EngineeringModelRun.project_id == project_id,
            EngineeringModelRun.owner_id == user.id,
            EngineeringModelRun.scenario_id == scenario_id,
        )
    ):
        if (
            previous.basis_revision != basis["revision"]
            or previous.material_id != (material.id if material else None)
            or previous.model_id == model_id
            or previous.status == "blocked"
        ):
            previous.is_stale = True
            previous.stale_reason = (
                "The selected material or model inputs changed."
                if previous.basis_revision == basis["revision"]
                else "The project's engineering basis revision changed."
            )
    session.commit()
    session.refresh(run)
    return _run_read(run)


@router.get("/process/projects/{project_id}/engineering-model-runs")
def list_engineering_model_runs(
    project_id: UUID,
    scenario_id: UUID | None = None,
    model_id: str | None = None,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    _owned_project(session, project_id, user.id)
    basis = build_project_engineering_basis(session, project_id, user.id)
    query = select(EngineeringModelRun).where(
        EngineeringModelRun.project_id == project_id,
        EngineeringModelRun.owner_id == user.id,
    )
    if scenario_id is not None:
        query = query.where(EngineeringModelRun.scenario_id == scenario_id)
    if model_id is not None:
        query = query.where(EngineeringModelRun.model_id == model_id)
    runs = list(session.scalars(query.order_by(EngineeringModelRun.created_at.desc())))
    for run in runs:
        stale = run.basis_revision != basis["revision"]
        if stale:
            run.is_stale = True
            run.stale_reason = "The project's engineering basis revision changed."
    session.commit()
    return [_run_read(run) for run in runs]


@router.get("/process/projects/{project_id}/engineering-model-runs/{run_id}")
def get_engineering_model_run(
    project_id: UUID,
    run_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    run = session.scalar(
        select(EngineeringModelRun).where(
            EngineeringModelRun.id == run_id,
            EngineeringModelRun.project_id == project_id,
            EngineeringModelRun.owner_id == user.id,
        )
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Engineering model run not found.")
    basis = build_project_engineering_basis(session, project_id, user.id)
    if run.basis_revision != basis["revision"]:
        run.is_stale = True
        run.stale_reason = "The project's engineering basis revision changed."
        session.commit()
    return _run_read(run)
