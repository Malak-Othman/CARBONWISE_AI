from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user, require_scientific_reviewer
from backend.app.db.session import get_session
from backend.app.models.engineering_model import EngineeringModelRun
from backend.app.models.engineering_reference import EngineeringReferenceRecord
from backend.app.models.material_selection import (
    MaterialEvidenceReviewEvent,
    MaterialEvidenceSource,
    MaterialSelectionAssessment,
)
from backend.app.models.pipeline import MaterialPropertyEvidence, MaterialRecord, MaterialRecordVersion
from backend.app.models.process_design import CaptureTechnologyRegistry, ProcessScenario
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.schemas.scientific import (
    MaterialEvidenceComparabilityRequest,
    MaterialEvidenceSourceCreate,
    MaterialPropertyEvidenceCreate,
    MaterialPropertyEvidenceReview,
    MaterialSelectionChoice,
)
from backend.app.services.engineering_models import SOURCES, model_registry
from backend.app.services.material_selection import (
    basis_hash,
    build_candidates,
    canonical_property_key,
    compare_evidence_records,
    evidence_source_snapshot,
    invalidate_material_dependents,
    invalidate_scenario_dependents,
    material_evidence_fingerprint,
    material_property_templates,
    material_qualification,
    normalize_material_value,
    register_evidence_source,
    reference_record_for_candidate,
)


router = APIRouter(tags=["material-selection"])


def _context(
    session: Session,
    project_id: UUID,
    scenario_id: UUID,
    owner_id: UUID,
) -> tuple[Project, ProcessScenario, CaptureTechnologyRegistry]:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == owner_id,
        )
    )
    if scenario is None:
        raise HTTPException(status_code=404, detail="Scenario not found.")
    technology = session.get(CaptureTechnologyRegistry, scenario.technology_code)
    if technology is None or (
        not technology.is_builtin
        and (technology.project_id != project_id or technology.owner_id != owner_id)
    ):
        raise HTTPException(status_code=404, detail="Scenario technology not found.")
    return project, scenario, technology


def _material(
    session: Session,
    material_id: UUID,
    project_id: UUID,
    owner_id: UUID,
) -> MaterialRecord:
    record = session.scalar(
        select(MaterialRecord).where(
            MaterialRecord.id == material_id,
            MaterialRecord.project_id == project_id,
            MaterialRecord.owner_id == owner_id,
        )
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Material not found.")
    return record


def _source_read(source: MaterialEvidenceSource) -> dict[str, Any]:
    return {
        "id": str(source.id),
        "source_title": source.source_title,
        "authors": source.authors,
        "organization": source.organization,
        "publication_year": source.publication_year,
        "version": source.version,
        "doi": source.doi,
        "url": source.url,
        "stable_identifier": source.stable_identifier,
        "publisher": source.publisher,
        "source_type": source.source_type,
        "document_access_status": source.document_access_status,
        "license_metadata": source.license_metadata,
        "retrieval_date": source.retrieval_date.isoformat() if source.retrieval_date else None,
        "source_file_sha256": source.source_file_sha256,
        "metadata_values": source.metadata_values,
        "created_at": source.created_at.isoformat(),
    }


def _evidence_read(session: Session, evidence: MaterialPropertyEvidence) -> dict[str, Any]:
    source = (
        session.get(MaterialEvidenceSource, evidence.source_record_id)
        if evidence.source_record_id
        else None
    )
    return {
        "id": str(evidence.id),
        "source_record_id": str(evidence.source_record_id) if evidence.source_record_id else None,
        "source": _source_read(source) if source else None,
        "property_key": evidence.property_key,
        "property_name": evidence.property_name,
        "raw_value": evidence.raw_value,
        "raw_unit": evidence.raw_unit,
        "normalized_value": evidence.normalized_value,
        "normalized_unit": evidence.normalized_unit,
        "normalization_method": evidence.normalization_method,
        "conversion_factor": evidence.conversion_factor,
        "conversion_offset": evidence.conversion_offset,
        "conversion_validation_status": evidence.conversion_validation_status,
        "derived_value": evidence.derived_value,
        "derived_unit": evidence.derived_unit,
        "derivation_equation": evidence.derivation_equation,
        "derivation_input_evidence_ids": evidence.derivation_input_evidence_ids,
        "derivation_assumptions": evidence.derivation_assumptions,
        "derivation_applicability": evidence.derivation_applicability,
        "derived_at": evidence.derived_at.isoformat() if evidence.derived_at else None,
        "derivation_version": evidence.derivation_version,
        "measurement_method": evidence.measurement_method,
        "measurement_temperature": {
            "value": evidence.measurement_temperature_value,
            "unit": evidence.measurement_temperature_unit,
        },
        "measurement_pressure": {
            "value": evidence.measurement_pressure_value,
            "unit": evidence.measurement_pressure_unit,
            "basis": evidence.pressure_basis,
        },
        "gas_composition": evidence.gas_composition,
        "gas_mixture_type": evidence.gas_mixture_type,
        "humidity": {"value": evidence.humidity_value, "unit": evidence.humidity_unit},
        "concentration_basis": evidence.concentration_basis,
        "operating_mode": evidence.operating_mode,
        "cycle_number": evidence.cycle_number,
        "test_duration": {"value": evidence.test_duration_value, "unit": evidence.test_duration_unit},
        "uncertainty": evidence.uncertainty,
        "conditions": evidence.conditions,
        "applicable_technology": evidence.applicable_technology,
        "validity_range": evidence.validity_range,
        "evidence_category": evidence.evidence_category,
        "lifecycle_status": evidence.lifecycle_status,
        "review_status": evidence.review_status,
        "review_checklist": evidence.review_checklist,
        "reviewed_by_user_id": str(evidence.reviewed_by_user_id) if evidence.reviewed_by_user_id else None,
        "reviewed_at": evidence.reviewed_at.isoformat() if evidence.reviewed_at else None,
        "review_note": evidence.review_note,
        "source_title": evidence.source_title,
        "source_publisher": evidence.source_publisher,
        "source_authors": evidence.source_authors,
        "source_doi": evidence.source_doi,
        "source_url": evidence.source_url,
        "source_location": evidence.source_location,
        "supporting_excerpt": evidence.supporting_excerpt,
        "evidence_version": evidence.evidence_version,
        "superseded_by_id": str(evidence.superseded_by_id) if evidence.superseded_by_id else None,
        "data_classification": evidence.data_classification,
        "warnings": evidence.warnings,
        "created_at": evidence.created_at.isoformat(),
    }


@router.get("/materials/evidence-sources")
def list_material_evidence_sources(
    limit: int = 200,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    del user
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 500.")
    sources = session.scalars(
        select(MaterialEvidenceSource)
        .order_by(MaterialEvidenceSource.source_title, MaterialEvidenceSource.created_at)
        .limit(limit)
    )
    return [_source_read(source) for source in sources]


@router.post(
    "/materials/evidence-sources",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_material_evidence_source(
    payload: MaterialEvidenceSourceCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    try:
        source, created = register_evidence_source(
            session, payload.model_dump(), user.id
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    session.commit()
    session.refresh(source)
    return {"source": _source_read(source), "created": created}


@router.get("/material-evidence/property-templates")
def get_material_property_templates(
    family: str,
    mode: str | None = None,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    del user
    if family not in {
        "chemical_absorption",
        "physical_absorption",
        "adsorption",
        "membrane",
        "calcium_looping",
    }:
        raise HTTPException(status_code=422, detail="Unsupported material family.")
    if family == "adsorption" and mode not in {"psa", "vsa", "tsa"}:
        raise HTTPException(status_code=422, detail="Adsorbent templates require a PSA, VSA, or TSA mode.")
    return material_property_templates(family, mode)


def _assessment_context(
    session: Session,
    project_id: UUID,
    scenario_id: UUID,
    owner_id: UUID,
) -> tuple[Project, ProcessScenario, CaptureTechnologyRegistry, MaterialRecord | None, dict[str, Any]]:
    project, scenario, technology = _context(session, project_id, scenario_id, owner_id)
    selected_material = (
        _material(session, scenario.material_id, project_id, owner_id)
        if scenario.material_id
        else None
    )
    result = build_candidates(session, project_id, owner_id, scenario, technology)
    return project, scenario, technology, selected_material, result


def _persist_assessment(
    session: Session,
    project: Project,
    scenario: ProcessScenario,
    technology: CaptureTechnologyRegistry,
    selected_material: MaterialRecord | None,
    result: dict[str, Any],
    owner_id: UUID,
) -> MaterialSelectionAssessment:
    revision = basis_hash(scenario, technology, selected_material)
    input_hash = _input_hash(revision, result)
    existing = session.scalar(
        select(MaterialSelectionAssessment).where(
            MaterialSelectionAssessment.project_id == project.id,
            MaterialSelectionAssessment.owner_id == owner_id,
            MaterialSelectionAssessment.scenario_id == scenario.id,
            MaterialSelectionAssessment.input_hash == input_hash,
        )
    )
    if existing is not None:
        existing.is_stale = False
        existing.stale_reason = None
        return existing

    assessment = MaterialSelectionAssessment(
        project_id=project.id,
        owner_id=owner_id,
        scenario_id=scenario.id,
        basis_revision=result["engineering_basis_revision"],
        reference_revision=result["reference_revision"],
        model_id=(result.get("model") or {}).get("model_id"),
        technology_id=technology.code,
        input_hash=input_hash,
        selected_material_id=selected_material.id if selected_material else None,
        result=result,
        is_stale=False,
    )
    session.add(assessment)
    session.flush()
    return assessment


def _input_hash(scenario_revision: str, result: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(
            {
                "scenario_revision": scenario_revision,
                "engineering_basis_revision": result["engineering_basis_revision"],
                "technology": result["technology"],
                "project_conditions": result["project_conditions"],
                "reference_revision": result["reference_revision"],
            },
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        ).encode("utf-8")
    ).hexdigest()


def _assessment_read(assessment: MaterialSelectionAssessment) -> dict[str, Any]:
    return {
        "assessment_id": str(assessment.id),
        "project_id": str(assessment.project_id),
        "scenario_id": str(assessment.scenario_id),
        "technology_id": assessment.technology_id,
        "model_id": assessment.model_id,
        "basis_revision": assessment.basis_revision,
        "reference_revision": assessment.reference_revision,
        "input_hash": assessment.input_hash,
        "selected_material_id": str(assessment.selected_material_id) if assessment.selected_material_id else None,
        "is_stale": assessment.is_stale,
        "stale_reason": assessment.stale_reason,
        "created_at": assessment.created_at.isoformat(),
        **assessment.result,
    }


@router.get("/projects/{project_id}/scenarios/{scenario_id}/material-selection/candidates")
def list_material_candidates(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _, _, _, _, result = _assessment_context(session, project_id, scenario_id, user.id)
    return result


@router.post(
    "/projects/{project_id}/scenarios/{scenario_id}/material-selection/assess",
    dependencies=[Depends(require_csrf)],
)
def assess_material_candidates(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    project, scenario, technology, selected_material, result = _assessment_context(
        session, project_id, scenario_id, user.id
    )
    assessment = _persist_assessment(
        session, project, scenario, technology, selected_material, result, user.id
    )
    session.commit()
    session.refresh(assessment)
    return _assessment_read(assessment)


@router.get("/projects/{project_id}/scenarios/{scenario_id}/material-selection/assessment")
def get_material_assessment(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    project, scenario, technology, selected_material, current = _assessment_context(
        session, project_id, scenario_id, user.id
    )
    assessment = session.scalar(
        select(MaterialSelectionAssessment)
        .where(
            MaterialSelectionAssessment.project_id == project.id,
            MaterialSelectionAssessment.owner_id == user.id,
            MaterialSelectionAssessment.scenario_id == scenario.id,
        )
        .order_by(MaterialSelectionAssessment.created_at.desc())
    )
    if assessment is None:
        raise HTTPException(status_code=404, detail="No material assessment has been saved for this scenario.")
    current_revision = basis_hash(scenario, technology, selected_material)
    expected_hash = _input_hash(current_revision, current)
    if assessment.input_hash != expected_hash:
        assessment.is_stale = True
        assessment.stale_reason = "The engineering basis, selected material, technology, or reference data changed."
        session.commit()
    return _assessment_read(assessment)


@router.post(
    "/projects/{project_id}/scenarios/{scenario_id}/material-selection/select",
    dependencies=[Depends(require_csrf)],
)
def select_material(
    project_id: UUID,
    scenario_id: UUID,
    payload: MaterialSelectionChoice,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    project, scenario, technology, _, candidate_set = _assessment_context(
        session, project_id, scenario_id, user.id
    )
    candidate = next(
        (item for item in candidate_set["candidates"] if item["candidate_id"] == payload.candidate_id),
        None,
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found for this project and scenario.")
    eligibility = candidate["assessment"]["eligibility"]
    if eligibility == "FAIL":
        raise HTTPException(status_code=409, detail="A candidate with a failed hard constraint cannot be selected.")
    if eligibility == "UNKNOWN" and not payload.acknowledge_unknown_constraints:
        raise HTTPException(
            status_code=409,
            detail="Candidate has unknown critical constraints. Acknowledge this limitation in Advanced Settings to select it.",
        )

    material: MaterialRecord | None = None
    if candidate.get("material_id"):
        material = _material(session, UUID(candidate["material_id"]), project_id, user.id)
    else:
        reference = reference_record_for_candidate(session, payload.candidate_id)
        if payload.candidate_id.startswith("reference:") and reference is None:
            raise HTTPException(status_code=409, detail="Reference candidate is no longer current.")
        if reference is not None:
            source_url = None
            source_doi = None
            source_citation = None
            for label, value in zip(reference.column_names, reference.raw_values):
                header = str(label or "").casefold()
                if value is not None and ("url" in header or "doi" in header):
                    source_url = str(value) if "url" in header else source_url
                    source_doi = str(value) if "doi" in header else source_doi
                if value is not None and ("citation" in header or "reference" in header or "source" in header):
                    source_citation = str(value)
            source_record, _ = register_evidence_source(
                session,
                {
                    "source_title": reference.source_filename,
                    "version": reference.workbook_sha256,
                    "doi": source_doi,
                    "url": source_url,
                    "stable_identifier": (
                        f"workbook:{reference.source_filename}:{reference.worksheet_name}:"
                        f"row:{reference.source_row_number}"
                    ),
                    "source_file_sha256": reference.workbook_sha256,
                    "source_type": "workbook",
                    "document_access_status": "available_local_file",
                    "metadata_values": {
                        "worksheet": reference.worksheet_name,
                        "row": reference.source_row_number,
                        "imported_review_status": reference.review_status,
                    },
                },
                user.id,
            )
            source_reference = source_url or source_doi or source_citation
            properties = [
                {
                    "label": str(label).strip(),
                    "value": str(value),
                    "is_quantitative": False,
                    "unit": None,
                    "unit_source": None,
                    "classification": "unknown",
                    "provenance": f"{reference.source_filename}, {reference.worksheet_name}, row {reference.source_row_number}",
                }
                for label, value in zip(reference.column_names, reference.raw_values)
                if label and value is not None and str(value).strip()
                and "solvent system" not in str(label).casefold()
            ]
            material = MaterialRecord(
                project_id=project_id,
                owner_id=user.id,
                name=candidate["name"],
                description="Project-scoped copy of an engineering workbook reference. Source evidence remains unreviewed.",
                properties=properties,
                material_family=candidate["material_family"],
                supported_technologies=[candidate_set["technology"]["mode"]],
                source_reference=source_reference or candidate["source_reference"],
                source_row_number=reference.source_row_number,
                source_filename=reference.source_filename,
                source_sha256=reference.workbook_sha256,
                version=1,
            )
            session.add(material)
            session.flush()
            for label, value in zip(reference.column_names, reference.raw_values):
                if not label or value is None or not str(value).strip() or _is_identity_column(label):
                    continue
                session.add(
                    MaterialPropertyEvidence(
                        material_id=material.id,
                        property_name=str(label).strip(),
                        property_key=canonical_property_key(str(label), material.material_family),
                        raw_value=str(value),
                        raw_unit=None,
                        source_record_id=source_record.id,
                        conditions={},
                        applicable_technology=candidate_set["technology"]["mode"],
                        validity_range={},
                        evidence_category="unverified_or_incomplete",
                        review_status="unreviewed",
                        lifecycle_status="NEEDS_REVIEW",
                        source_title=reference.source_filename,
                        source_url=source_url,
                        source_doi=source_doi,
                        source_location=f"{reference.worksheet_name}, row {reference.source_row_number}",
                        data_classification="unknown",
                        warnings=["Imported workbook row is unreviewed; units, conditions and applicability have not been independently verified."],
                    )
                )
        elif payload.candidate_id.startswith("model-material:"):
            source_name = candidate["name"]
            model_source, _ = register_evidence_source(
                session,
                {
                    "source_title": candidate["source_title"],
                    "organization": "University of Wyoming / IECM",
                    "url": candidate["source_url"],
                    "stable_identifier": candidate["source_id"],
                    "source_type": "technical_report",
                    "document_access_status": "not_checked",
                    "metadata_values": {
                        "model_configuration": candidate_set["technology"]["mode"],
                        "association_type": "model calibration identity, not independent material measurement",
                    },
                },
                user.id,
            )
            material = MaterialRecord(
                project_id=project_id,
                owner_id=user.id,
                name=source_name,
                description="Material identity linked to an IECM model coefficient set; not a claim about a specific commercial product.",
                properties=candidate["properties"],
                material_family="adsorbent",
                supported_technologies=[candidate_set["technology"]["mode"]],
                source_reference=f"IECM solid-sorbent model coefficient set ({candidate['source_url']})",
                version=1,
            )
            session.add(material)
            session.flush()
            session.add(
                MaterialPropertyEvidence(
                    material_id=material.id,
                    source_record_id=model_source.id,
                    property_name="model_supported_adsorbent_identity",
                    property_key="model_supported_adsorbent_identity",
                    raw_value=source_name,
                    conditions={"process_mode": candidate_set["technology"]["mode"]},
                    applicable_technology=candidate_set["technology"]["mode"],
                    validity_range={"calibration_domain": "not fully specified"},
                    evidence_category="official_technical_model_results",
                    review_status="unreviewed",
                    lifecycle_status="NEEDS_REVIEW",
                    source_title=candidate["source_title"],
                    source_publisher="University of Wyoming / IECM",
                    source_url=candidate["source_url"],
                    source_location="Coefficient table and equations in IECM PSA technical documentation",
                    data_classification="official_technical_model",
                    warnings=candidate["warnings"],
                )
            )
        else:
            raise HTTPException(status_code=409, detail="Candidate cannot be attached to a project material record.")
        session.add(
            MaterialRecordVersion(
                material_id=material.id,
                version=1,
                snapshot={
                    "name": material.name,
                    "properties": material.properties,
                    "material_family": material.material_family,
                    "supported_technologies": material.supported_technologies,
                    "source_reference": material.source_reference,
                    "version": 1,
                },
                changed_by_user_id=user.id,
            )
        )
        session.flush()

    invalidate_scenario_dependents(
        session,
        project_id=project_id,
        scenario_id=scenario_id,
        reason="The scenario's selected material changed.",
    )
    scenario.material_id = material.id
    snapshot = dict(scenario.input_snapshot or {})
    snapshot["material_selection"] = {
        "material_id": str(material.id),
        "material_version": material.version,
        "material_name": material.name,
        "evidence_snapshot": evidence_source_snapshot(candidate),
        "unknown_constraints_acknowledged": payload.acknowledge_unknown_constraints,
        "selected_at": datetime.now(timezone.utc).isoformat(),
    }
    scenario.input_snapshot = snapshot
    scenario.updated_at = datetime.now(timezone.utc)
    session.flush()
    invalidate_material_dependents(
        session,
        project_id=project_id,
        material_id=material.id,
        reason="The selected material changed for a dependent model run.",
    )
    _, _, _, selected_material, updated_result = _assessment_context(
        session, project_id, scenario_id, user.id
    )
    assessment = _persist_assessment(
        session, project, scenario, technology, selected_material, updated_result, user.id
    )
    session.commit()
    session.refresh(assessment)
    return {
        "selected_material_id": str(material.id),
        "scenario_id": str(scenario_id),
        "assessment": _assessment_read(assessment),
    }


def _is_identity_column(label: Any) -> bool:
    return str(label or "").strip().casefold() in {
        "solvent system", "solvent", "material", "material name"
    }


@router.get("/projects/{project_id}/materials/{material_id}/evidence")
def get_material_evidence(
    project_id: UUID,
    material_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    _material(session, material_id, project_id, user.id)
    evidence = session.scalars(
        select(MaterialPropertyEvidence)
        .where(MaterialPropertyEvidence.material_id == material_id)
        .order_by(MaterialPropertyEvidence.property_name, MaterialPropertyEvidence.created_at)
    )
    return [_evidence_read(session, item) for item in evidence]


@router.post(
    "/projects/{project_id}/materials/{material_id}/evidence",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def add_material_evidence(
    project_id: UUID,
    material_id: UUID,
    payload: MaterialPropertyEvidenceCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    material = _material(session, material_id, project_id, user.id)
    data = payload.model_dump()
    source_record_id = data.get("source_record_id")
    source_record = (
        session.get(MaterialEvidenceSource, source_record_id) if source_record_id else None
    )
    if source_record_id and source_record is None:
        raise HTTPException(status_code=404, detail="Registered evidence source not found.")
    source_values = {
        "source_title": data.pop("source_title"),
        "source_publisher": data.pop("source_publisher"),
        "source_authors": data.pop("source_authors"),
        "source_doi": data.pop("source_doi"),
        "source_url": data.pop("source_url"),
        "source_location": data.get("source_location"),
        "source_year": data.pop("source_year"),
        "source_version": data.pop("source_version"),
        "source_type": data.pop("source_type"),
        "document_access_status": data.pop("document_access_status"),
        "source_license": data.pop("source_license"),
        "source_file_sha256": data.pop("source_file_sha256"),
    }
    if source_record is None and any(
        value is not None
        for key, value in source_values.items()
        if key not in {"source_location"}
    ):
        if not source_values["source_title"] or not source_values["source_type"]:
            raise HTTPException(
                status_code=422,
                detail="Source metadata requires a title and an explicit source type; register a source before attaching evidence.",
            )
        try:
            source_payload = MaterialEvidenceSourceCreate.model_validate(
                {
                    "source_title": source_values["source_title"],
                    "authors": source_values["source_authors"],
                    "organization": None,
                    "publication_year": source_values["source_year"],
                    "version": source_values["source_version"],
                    "doi": source_values["source_doi"],
                    "url": source_values["source_url"],
                    "publisher": source_values["source_publisher"],
                    "source_type": source_values["source_type"],
                    "document_access_status": source_values["document_access_status"] or "not_checked",
                    "license_metadata": source_values["source_license"],
                    "source_file_sha256": source_values["source_file_sha256"],
                }
            )
            source_record, _ = register_evidence_source(
                session,
                source_payload.model_dump(),
                user.id,
            )
        except (ValueError, ValidationError) as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
    try:
        property_key = canonical_property_key(
            data.get("property_key") or data["property_name"], material.material_family
        )
        normalized = normalize_material_value(
            property_key,
            data["raw_value"],
            data.get("raw_unit"),
            data.get("normalized_value"),
            data.get("normalized_unit"),
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    data.update(normalized)
    data["property_key"] = property_key
    data["normalization_method"] = normalized["normalization_method"]
    data["lifecycle_status"] = "NEEDS_REVIEW"
    data["review_status"] = "unreviewed"
    data["reviewed_by_user_id"] = None
    data["reviewed_at"] = None
    data["review_note"] = None
    data["review_checklist"] = {}
    data["source_record_id"] = source_record.id if source_record else None
    if source_record is not None:
        data["source_title"] = source_record.source_title
        data["source_publisher"] = source_record.publisher
        data["source_authors"] = source_record.authors
        data["source_doi"] = source_record.doi
        data["source_url"] = source_record.url
    else:
        data["source_title"] = None
        data["source_publisher"] = None
        data["source_authors"] = None
        data["source_doi"] = None
        data["source_url"] = None
    data["evidence_fingerprint"] = material_evidence_fingerprint(material.id, data)
    derived_input_ids = data.get("derivation_input_evidence_ids")
    if derived_input_ids:
        valid_inputs = set(
            session.scalars(
                select(MaterialPropertyEvidence.id).where(
                    MaterialPropertyEvidence.material_id == material.id,
                    MaterialPropertyEvidence.id.in_(derived_input_ids),
                    MaterialPropertyEvidence.lifecycle_status == "ACCEPTED",
                )
            )
        )
        if valid_inputs != set(derived_input_ids):
            raise HTTPException(
                status_code=422,
                detail="Derived values may reference only accepted evidence belonging to this material.",
            )
        data["derived_at"] = datetime.now(timezone.utc)
        data["derivation_input_evidence_ids"] = [str(item) for item in derived_input_ids]
    existing = session.scalar(
        select(MaterialPropertyEvidence).where(
            MaterialPropertyEvidence.material_id == material.id,
            MaterialPropertyEvidence.evidence_fingerprint == data["evidence_fingerprint"],
        )
    )
    if existing is not None:
        return {**_evidence_read(session, existing), "created": False}
    for key in (
        "source_year",
        "source_version",
        "source_type",
        "document_access_status",
        "source_license",
        "source_file_sha256",
    ):
        data.pop(key, None)
    entry = MaterialPropertyEvidence(material_id=material.id, **data)
    material.version += 1
    session.add(entry)
    session.add(
        MaterialRecordVersion(
            material_id=material.id,
            version=material.version,
            snapshot={
                "name": material.name,
                "properties": material.properties,
                "material_family": material.material_family,
                "supported_technologies": material.supported_technologies,
                "source_reference": material.source_reference,
                "evidence_added": {
                    "property_key": property_key,
                    "raw_value": payload.raw_value,
                    "raw_unit": payload.raw_unit,
                    "source_record_id": str(source_record.id) if source_record else None,
                    "source_location": payload.source_location,
                },
                "version": material.version,
            },
            changed_by_user_id=user.id,
        )
    )
    invalidate_material_dependents(
        session,
        project_id=project_id,
        material_id=material.id,
        reason="A material property evidence record changed.",
    )
    session.commit()
    session.refresh(entry)
    return {**_evidence_read(session, entry), "created": True}


@router.post(
    "/projects/{project_id}/materials/{material_id}/evidence/{evidence_id}/review",
    dependencies=[Depends(require_csrf)],
)
def review_material_evidence(
    project_id: UUID,
    material_id: UUID,
    evidence_id: UUID,
    payload: MaterialPropertyEvidenceReview,
    session: Session = Depends(get_session),
    reviewer: User = Depends(require_scientific_reviewer),
) -> dict[str, Any]:
    material = _material(session, material_id, project_id, reviewer.id)
    evidence = session.scalar(
        select(MaterialPropertyEvidence).where(
            MaterialPropertyEvidence.id == evidence_id,
            MaterialPropertyEvidence.material_id == material.id,
        )
    )
    if evidence is None:
        raise HTTPException(status_code=404, detail="Material property evidence not found.")
    if evidence.lifecycle_status == "SUPERSEDED":
        raise HTTPException(status_code=409, detail="Superseded evidence cannot be reviewed again.")
    checklist = payload.checklist
    if payload.action == "ACCEPTED":
        missing_checks = sorted(
            {
                "source_identifiable",
                "material_identity_unambiguous",
                "property_defined",
                "units_and_basis_known",
                "conditions_available",
                "measurement_method_known",
                "family_mode_applicable",
                "validity_range_checked",
                "uncertainty_limitations_recorded",
                "contradictory_evidence_checked",
            }
            - set(checklist)
        )
        if missing_checks:
            raise HTTPException(
                status_code=422,
                detail=f"Review checklist is incomplete: {', '.join(missing_checks)}.",
            )
        if any(value == "fail" for value in checklist.values()):
            raise HTTPException(status_code=422, detail="Evidence with failed review checks cannot be accepted.")
        if checklist.get("source_identifiable") != "pass" or not evidence.source_record_id:
            raise HTTPException(status_code=422, detail="Accepted evidence must link to an identifiable registered source.")
        if not evidence.source_location and not evidence.supporting_excerpt:
            raise HTTPException(
                status_code=422,
                detail="Accepted evidence requires an exact source location or a supporting source excerpt.",
            )
        numeric_value = evidence.normalized_value is not None or bool(
            re.fullmatch(r"\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*", evidence.raw_value)
        )
        if numeric_value and (
            checklist.get("units_and_basis_known") != "pass"
            or not evidence.raw_unit
            or evidence.conversion_validation_status not in {"validated", "unverified", "not_provided"}
        ):
            raise HTTPException(
                status_code=422,
                detail="Numeric evidence requires known units/basis and a recorded conversion status before acceptance.",
            )
        if (
            checklist.get("material_identity_unambiguous") != "pass"
            or checklist.get("property_defined") != "pass"
            or checklist.get("family_mode_applicable") != "pass"
        ):
            raise HTTPException(
                status_code=422,
                detail="Material identity, property definition, and family/mode applicability must pass review.",
            )
    if payload.action == "SUPERSEDED":
        if not payload.superseding_evidence_id or payload.superseding_evidence_id == evidence.id:
            raise HTTPException(status_code=422, detail="Select a distinct superseding evidence record.")
        successor = session.scalar(
            select(MaterialPropertyEvidence).where(
                MaterialPropertyEvidence.id == payload.superseding_evidence_id,
                MaterialPropertyEvidence.material_id == material.id,
                MaterialPropertyEvidence.lifecycle_status == "ACCEPTED",
            )
        )
        if successor is None or (
            successor.property_key or canonical_property_key(successor.property_name)
        ) != (evidence.property_key or canonical_property_key(evidence.property_name)):
            raise HTTPException(
                status_code=422,
                detail="Superseding evidence must be accepted evidence for the same property and material.",
            )
        evidence.superseded_by_id = successor.id
    previous_status = evidence.lifecycle_status
    evidence.lifecycle_status = payload.action
    evidence.review_status = "verified" if payload.action == "ACCEPTED" else "rejected"
    evidence.evidence_category = payload.evidence_category
    evidence.review_checklist = checklist
    evidence.reviewed_by_user_id = reviewer.id
    evidence.reviewed_at = datetime.now(timezone.utc)
    evidence.review_note = payload.rationale
    session.add(
        MaterialEvidenceReviewEvent(
            evidence_id=evidence.id,
            reviewer_id=reviewer.id,
            previous_status=previous_status,
            action=payload.action,
            rationale=payload.rationale,
            checklist=checklist,
        )
    )
    material.version += 1
    session.add(
        MaterialRecordVersion(
            material_id=material.id,
            version=material.version,
            snapshot={
                "name": material.name,
                "properties": material.properties,
                "material_family": material.material_family,
                "supported_technologies": material.supported_technologies,
                "reviewed_evidence_id": str(evidence.id),
                "lifecycle_status": evidence.lifecycle_status,
                "review_status": evidence.review_status,
                "review_note": evidence.review_note,
                "review_checklist": checklist,
                "superseded_by_id": str(evidence.superseded_by_id) if evidence.superseded_by_id else None,
                "version": material.version,
            },
            changed_by_user_id=reviewer.id,
        )
    )
    invalidate_material_dependents(
        session,
        project_id=project_id,
        material_id=material.id,
        reason="A material property's source review status changed.",
    )
    session.commit()
    session.refresh(evidence)
    return _evidence_read(session, evidence)


@router.get("/projects/{project_id}/materials/{material_id}/evidence/{evidence_id}/reviews")
def list_material_evidence_reviews(
    project_id: UUID,
    material_id: UUID,
    evidence_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    _material(session, material_id, project_id, user.id)
    exists = session.scalar(
        select(MaterialPropertyEvidence.id).where(
            MaterialPropertyEvidence.id == evidence_id,
            MaterialPropertyEvidence.material_id == material_id,
        )
    )
    if exists is None:
        raise HTTPException(status_code=404, detail="Material property evidence not found.")
    events = session.scalars(
        select(MaterialEvidenceReviewEvent)
        .where(MaterialEvidenceReviewEvent.evidence_id == evidence_id)
        .order_by(MaterialEvidenceReviewEvent.created_at)
    )
    return [
        {
            "id": str(event.id),
            "reviewer_id": str(event.reviewer_id),
            "previous_status": event.previous_status,
            "action": event.action,
            "rationale": event.rationale,
            "checklist": event.checklist,
            "created_at": event.created_at.isoformat(),
        }
        for event in events
    ]


@router.get("/projects/{project_id}/materials/{material_id}/qualification")
def get_material_qualification(
    project_id: UUID,
    material_id: UUID,
    family: str,
    mode: str | None = None,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    material = _material(session, material_id, project_id, user.id)
    if family == "adsorbent":
        family = "adsorption"
    if family not in {
        "chemical_absorption",
        "physical_absorption",
        "adsorption",
        "membrane",
        "calcium_looping",
    }:
        raise HTTPException(status_code=422, detail="Unsupported material family.")
    return material_qualification(session, material, family, mode)


@router.post("/projects/{project_id}/materials/evidence-comparability")
def compare_material_evidence(
    project_id: UUID,
    payload: MaterialEvidenceComparabilityRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == user.id)
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    evidence = list(
        session.scalars(
            select(MaterialPropertyEvidence)
            .join(MaterialRecord, MaterialRecord.id == MaterialPropertyEvidence.material_id)
            .where(
                MaterialPropertyEvidence.id.in_(payload.evidence_ids),
                MaterialRecord.project_id == project_id,
                MaterialRecord.owner_id == user.id,
            )
        )
    )
    if len(evidence) != len(payload.evidence_ids):
        raise HTTPException(status_code=404, detail="One or more evidence records are not available in this project.")
    property_key = canonical_property_key(payload.property_key)
    return compare_evidence_records(evidence, property_key)
