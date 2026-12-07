import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

import pandas as pd
import joblib

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user, require_scientific_reviewer
from backend.app.db.session import get_session
from backend.app.models.dataset import Dataset
from backend.app.models.ml import ModelComparison, ModelRegistryEntry
from backend.app.models.ml_workflow import MLDatasetApproval, MLTrainingRun
from backend.app.models.pipeline import (
    DatasetValidationReport,
    MaterialRecord,
    MaterialRecordVersion,
    ProcessedDataset,
    ProcessingStep,
)
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.schemas.scientific import (
    DatasetLineageRead,
    DatasetValidationReportRead,
    MaterialCreate,
    MaterialFromDatasetRequest,
    MaterialPropertyInput,
    MaterialRead,
    MaterialRecordVersionRead,
    MaterialUpdate,
    ModelAvailabilityRead,
    ModelComparisonRead,
    ModelRegistryCreate,
    ModelRegistryRead,
    ModelReviewRequest,
    PredictionRequest,
    PredictionAvailableRead,
    PredictionUnavailableRead,
    MLDatasetApprovalRead,
    MLDatasetApprovalRequest,
    MLDatasetReviewRequest,
    MLTrainingRequest,
    MLTrainingRunRead,
    ProcessDatasetRequest,
    ProcessedDatasetRead,
    ProcessingStepRead,
)
from backend.app.services.prediction import (
    PREDICTION_BLOCK_REASON,
    get_prediction_provider,
)
from backend.app.services.scientific_pipeline import (
    DatasetStorageError,
    ScientificPipelineError,
    build_processed_copy,
    read_processed_row,
)
from backend.app.services.ml_workflow import (
    APPROVAL_GATE,
    CORE_FEATURES,
    MODELING_SHA256,
    candidate_models,
    canonical_hash,
    cohort_fingerprint,
    dataset_validation,
    evaluate_with_groupkfold,
    MODELING_DATASET,
)
from backend.app.services.scientific_validation import (
    engineering_evidence,
    literature_verification,
    parameter_registry,
    scientific_validation_report,
    scientific_data_catalogue,
    cohort_reconciliation,
)

router = APIRouter(tags=["scientific-data", "materials", "ml-registry"])


def _not_found(resource: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"{resource} not found.",
    )


def _owned_project(session: Session, project_id: UUID, owner_id: UUID) -> Project:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    if project is None:
        raise _not_found("Project")
    return project


def _owned_dataset(
    session: Session,
    dataset_id: UUID,
    project_id: UUID,
    owner_id: UUID,
) -> Dataset:
    dataset = session.scalar(
        select(Dataset)
        .join(Project, Project.id == Dataset.project_id)
        .where(
            Dataset.id == dataset_id,
            Dataset.project_id == project_id,
            Dataset.owner_id == owner_id,
            Project.owner_id == owner_id,
        )
    )
    if dataset is None:
        raise _not_found("Dataset")
    return dataset


def _owned_processed_dataset(
    session: Session,
    processed_id: UUID,
    owner_id: UUID,
) -> ProcessedDataset:
    processed = session.scalar(
        select(ProcessedDataset)
        .join(Project, Project.id == ProcessedDataset.project_id)
        .where(
            ProcessedDataset.id == processed_id,
            ProcessedDataset.owner_id == owner_id,
            Project.owner_id == owner_id,
        )
    )
    if processed is None:
        raise _not_found("Processed dataset")
    return processed


def _owned_material(
    session: Session,
    material_id: UUID,
    owner_id: UUID,
) -> MaterialRecord:
    material = session.scalar(
        select(MaterialRecord)
        .join(Project, Project.id == MaterialRecord.project_id)
        .where(
            MaterialRecord.id == material_id,
            MaterialRecord.owner_id == owner_id,
            Project.owner_id == owner_id,
        )
    )
    if material is None:
        raise _not_found("Material")
    return material


def _get_steps(session: Session, processed_id: UUID) -> list[ProcessingStep]:
    return list(
        session.scalars(
            select(ProcessingStep)
            .where(ProcessingStep.processed_dataset_id == processed_id)
            .order_by(ProcessingStep.sequence)
        )
    )


def _processed_read(
    session: Session,
    processed: ProcessedDataset,
) -> ProcessedDatasetRead:
    return ProcessedDatasetRead.model_validate(
        {
            "id": processed.id,
            "dataset_id": processed.dataset_id,
            "project_id": processed.project_id,
            "version": processed.version,
            "pipeline_version": processed.pipeline_version,
            "source_filename": processed.source_filename,
            "source_sha256": processed.source_sha256,
            "artifact_sha256": processed.artifact_sha256,
            "row_count": processed.row_count,
            "column_count": processed.column_count,
            "status": processed.status,
            "created_at": processed.created_at,
            "mappings": processed.column_mappings,
            "steps": _get_steps(session, processed.id),
        }
    )


def _material_warnings(properties: list[dict[str, Any]]) -> list[str]:
    warnings: list[str] = []
    for property_value in properties:
        label = property_value.get("label") or "Unnamed property"
        if not property_value.get("value"):
            warnings.append(f"{label} has no recorded value.")
        if property_value.get("is_quantitative") and not property_value.get("unit"):
            warnings.append(f"{label} has no stated unit.")
        if property_value.get("unit") and not property_value.get("unit_source"):
            warnings.append(f"{label} has a stated unit with no recorded unit source.")
        if property_value.get("classification") == "unknown":
            warnings.append(f"{label} has unknown data classification.")
        if (
            property_value.get("classification")
            in {"experimental_observation", "literature_value"}
            and not property_value.get("provenance")
        ):
            warnings.append(f"{label} has no source/provenance reference.")
    return list(dict.fromkeys(warnings))


_ALLOWED_DATA_CLASSIFICATIONS = {
    "experimental_observation",
    "literature_value",
    "engineering_assumption",
    "user_input",
    "unverified_benchmark",
    "unknown",
}


def _normalize_material_properties(
    properties: Any,
    *,
    fallback_provenance: str | None = None,
) -> list[dict[str, Any]]:
    if not isinstance(properties, list):
        return []
    normalized: list[dict[str, Any]] = []
    for index, raw in enumerate(properties):
        if hasattr(raw, "model_dump"):
            raw = raw.model_dump(mode="json")
        if not isinstance(raw, dict):
            continue
        if "label" in raw and "value" in raw:
            label = str(raw.get("label") or "").strip()[:120]
            if not label:
                continue
            value_text = "" if raw.get("value") is None else str(raw.get("value"))[:2000]
            raw_unit = raw.get("unit")
            unit = str(raw_unit).strip()[:80] if raw_unit is not None and str(raw_unit).strip() else None
            raw_unit_source = raw.get("unit_source")
            unit_source = (
                str(raw_unit_source).strip()[:500]
                if raw_unit_source is not None and str(raw_unit_source).strip()
                else None
            )
            classification = str(raw.get("classification") or "user_input").strip()
            if classification not in _ALLOWED_DATA_CLASSIFICATIONS:
                classification = "engineering_assumption" if "assum" in classification.lower() else "unknown"
            raw_prov = raw.get("provenance")
            provenance = (
                str(raw_prov).strip()[:1000]
                if raw_prov is not None and str(raw_prov).strip()
                else (fallback_provenance[:1000] if fallback_provenance else None)
            )
            normalized.append({
                "label": label,
                "value": value_text,
                "is_quantitative": bool(raw.get("is_quantitative", False)),
                "unit": unit,
                "unit_source": unit_source,
                "classification": classification,
                "provenance": provenance,
            })
            continue

        # Normalize legacy/assumption register property dicts into MaterialPropertyRead shape
        item_id = str(raw.get("Assumption_ID") or raw.get("id") or f"Property {index + 1}").strip()
        desc = str(raw.get("Description") or raw.get("name") or raw.get("parameter") or "").strip()
        label = (f"{item_id} - {desc}" if desc else item_id)[:120]
        raw_val = raw.get("Assumed_Value")
        if raw_val is None:
            raw_val = raw.get("value")
        value_text = "" if raw_val is None else str(raw_val)[:2000]
        is_quant = isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool)
        raw_unit = raw.get("Unit") or raw.get("unit")
        unit = str(raw_unit).strip()[:80] if raw_unit is not None and str(raw_unit).strip() else None
        status_text = str(raw.get("Confidence_Status") or raw.get("classification") or "").upper()
        classification = "engineering_assumption" if "ASSUM" in status_text else "unknown"
        prov_parts = [str(raw.get(k)).strip() for k in ("Reason", "Affected_Modules", "Real_Data_Replacement") if raw.get(k)]
        provenance = ("; ".join(prov_parts) or fallback_provenance or "")[:1000] or None
        normalized.append({
            "label": label,
            "value": value_text,
            "is_quantitative": is_quant,
            "unit": unit,
            "unit_source": fallback_provenance[:500] if unit and fallback_provenance else None,
            "classification": classification,
            "provenance": provenance,
        })
    return normalized


def _material_read(material: MaterialRecord) -> MaterialRead:
    normalized_properties = _normalize_material_properties(
        material.properties,
        fallback_provenance=material.source_reference,
    )
    return MaterialRead.model_validate(
        {
            "id": material.id,
            "project_id": material.project_id,
            "name": material.name,
            "description": material.description,
            "properties": normalized_properties,
            "material_family": material.material_family,
            "supported_technologies": material.supported_technologies or [],
            "source_reference": material.source_reference,
            "source_dataset_id": material.source_dataset_id,
            "processed_dataset_id": material.processed_dataset_id,
            "source_row_number": material.source_row_number,
            "source_filename": material.source_filename,
            "source_sha256": material.source_sha256,
            "mapping_approved": material.mapping_approved_at is not None,
            "mapping_approved_at": material.mapping_approved_at,
            "version": material.version,
            "created_at": material.created_at,
            "updated_at": material.updated_at,
            "warnings": _material_warnings(normalized_properties),
        }
    )


def _material_snapshot(material: MaterialRecord) -> dict[str, Any]:
    return {
        "name": material.name,
        "description": material.description,
        "properties": material.properties,
        "material_family": material.material_family,
        "supported_technologies": material.supported_technologies or [],
        "source_reference": material.source_reference,
        "source_dataset_id": str(material.source_dataset_id) if material.source_dataset_id else None,
        "processed_dataset_id": (
            str(material.processed_dataset_id) if material.processed_dataset_id else None
        ),
        "source_row_number": material.source_row_number,
        "source_filename": material.source_filename,
        "source_sha256": material.source_sha256,
        "mapping_approved_at": (
            material.mapping_approved_at.isoformat() if material.mapping_approved_at else None
        ),
        "version": material.version,
    }


def _store_material_version(
    session: Session,
    material: MaterialRecord,
    changed_by_user_id: UUID,
) -> None:
    session.add(
        MaterialRecordVersion(
            material_id=material.id,
            version=material.version,
            snapshot=_material_snapshot(material),
            changed_by_user_id=changed_by_user_id,
        )
    )


def _create_material(
    session: Session,
    *,
    project_id: UUID,
    user_id: UUID,
    name: str,
    description: str | None,
    properties: list[dict[str, Any]],
    source_reference: str | None,
    source_dataset_id: UUID | None = None,
    processed_dataset_id: UUID | None = None,
    source_row_number: int | None = None,
    source_filename: str | None = None,
    source_sha256: str | None = None,
    mapping_approved: bool = False,
    material_family: str = "unclassified",
    supported_technologies: list[str] | None = None,
) -> MaterialRecord:
    from backend.app.services.material_selection import classify_material_family

    normalized_props = _normalize_material_properties(
        properties, fallback_provenance=source_reference
    )
    resolved_family = material_family
    if not resolved_family or resolved_family == "unclassified":
        resolved_family = classify_material_family(
            name,
            description=description,
            properties=normalized_props,
            source_reference=source_reference,
        )
    approval_time = datetime.now(timezone.utc) if mapping_approved else None
    material = MaterialRecord(
        project_id=project_id,
        owner_id=user_id,
        name=name,
        description=description,
        properties=normalized_props,
        material_family=resolved_family,
        supported_technologies=supported_technologies or [],
        source_reference=source_reference,
        source_dataset_id=source_dataset_id,
        processed_dataset_id=processed_dataset_id,
        source_row_number=source_row_number,
        source_filename=source_filename,
        source_sha256=source_sha256,
        mapping_approved_by_id=user_id if mapping_approved else None,
        mapping_approved_at=approval_time,
        version=1,
    )
    session.add(material)
    session.flush()
    _store_material_version(session, material, user_id)
    return material


@router.post(
    "/projects/{project_id}/datasets/{dataset_id}/processing-versions",
    response_model=ProcessedDatasetRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_processing_version(
    project_id: UUID,
    dataset_id: UUID,
    payload: ProcessDatasetRequest,
    request: Request,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProcessedDatasetRead:
    _owned_project(session, project_id, user.id)
    dataset = _owned_dataset(session, dataset_id, project_id, user.id)
    latest_version = session.scalar(
        select(func.max(ProcessedDataset.version)).where(
            ProcessedDataset.dataset_id == dataset.id
        )
    )
    try:
        artifact = build_processed_copy(
            request.app.state.settings,
            dataset,
            payload.mappings,
            payload.sheet_name,
        )
    except ScientificPipelineError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error
    except DatasetStorageError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Dataset storage could not be safely accessed.",
        ) from error

    processed = ProcessedDataset(
        dataset_id=dataset.id,
        project_id=project_id,
        owner_id=user.id,
        version=(latest_version or 0) + 1,
        pipeline_version=artifact["report"]["output"]["pipeline_version"],
        source_filename=dataset.original_filename,
        source_sha256=artifact["source_sha256"],
        artifact_filename=artifact["artifact_filename"],
        artifact_sha256=artifact["artifact_sha256"],
        row_count=artifact["row_count"],
        column_count=artifact["column_count"],
        status=artifact["status"],
        column_mappings=[mapping.model_dump(mode="json") for mapping in payload.mappings],
    )
    session.add(processed)
    try:
        session.flush()
        session.add(
            DatasetValidationReport(
                processed_dataset_id=processed.id,
                report=artifact["report"],
            )
        )
        session.add_all(
            [
                ProcessingStep(
                    processed_dataset_id=processed.id,
                    sequence=step["sequence"],
                    operation=step["operation"],
                    parameters=step["parameters"],
                    output_sha256=step["output_sha256"],
                )
                for step in artifact["steps"]
            ]
        )
        session.commit()
        session.refresh(processed)
    except IntegrityError as error:
        session.rollback()
        try:
            Path(artifact["artifact_path"]).unlink(missing_ok=True)
        except OSError as cleanup_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Processing metadata failed and the derived file could not be removed.",
            ) from cleanup_error
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A processing version could not be committed; retry with the current dataset.",
        ) from error
    except SQLAlchemyError as error:
        session.rollback()
        try:
            Path(artifact["artifact_path"]).unlink(missing_ok=True)
        except OSError as cleanup_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Processing metadata failed and the derived file could not be removed.",
            ) from cleanup_error
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Processing metadata could not be saved.",
        ) from error
    return _processed_read(session, processed)


@router.get(
    "/projects/{project_id}/datasets/{dataset_id}/processing-versions",
    response_model=list[ProcessedDatasetRead],
)
def list_processing_versions(
    project_id: UUID,
    dataset_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[ProcessedDatasetRead]:
    _owned_project(session, project_id, user.id)
    _owned_dataset(session, dataset_id, project_id, user.id)
    versions = session.scalars(
        select(ProcessedDataset)
        .where(
            ProcessedDataset.dataset_id == dataset_id,
            ProcessedDataset.project_id == project_id,
            ProcessedDataset.owner_id == user.id,
        )
        .order_by(ProcessedDataset.version.desc())
    )
    return [_processed_read(session, item) for item in versions]


@router.get(
    "/processed-datasets/{processed_id}",
    response_model=ProcessedDatasetRead,
)
def read_processed_dataset(
    processed_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProcessedDatasetRead:
    return _processed_read(
        session,
        _owned_processed_dataset(session, processed_id, user.id),
    )


@router.get(
    "/processed-datasets/{processed_id}/validation-report",
    response_model=DatasetValidationReportRead,
)
def read_dataset_validation_report(
    processed_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> DatasetValidationReport:
    processed = _owned_processed_dataset(session, processed_id, user.id)
    report = session.scalar(
        select(DatasetValidationReport).where(
            DatasetValidationReport.processed_dataset_id == processed.id
        )
    )
    if report is None:
        raise _not_found("Validation report")
    return report


@router.get(
    "/datasets/{dataset_id}/lineage",
    response_model=DatasetLineageRead,
)
def read_dataset_lineage(
    dataset_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> DatasetLineageRead:
    dataset = session.scalar(
        select(Dataset)
        .join(Project, Project.id == Dataset.project_id)
        .where(
            Dataset.id == dataset_id,
            Dataset.owner_id == user.id,
            Project.owner_id == user.id,
        )
    )
    if dataset is None:
        raise _not_found("Dataset")
    versions = session.scalars(
        select(ProcessedDataset)
        .where(
            ProcessedDataset.dataset_id == dataset.id,
            ProcessedDataset.owner_id == user.id,
        )
        .order_by(ProcessedDataset.version)
    )
    return DatasetLineageRead(
        dataset_id=dataset.id,
        project_id=dataset.project_id,
        source_filename=dataset.original_filename,
        source_sha256=dataset.content_sha256,
        uploaded_at=dataset.uploaded_at,
        versions=[_processed_read(session, item) for item in versions],
    )


@router.post(
    "/projects/{project_id}/materials",
    response_model=MaterialRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_material(
    project_id: UUID,
    payload: MaterialCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MaterialRead:
    _owned_project(session, project_id, user.id)
    try:
        material = _create_material(
            session,
            project_id=project_id,
            user_id=user.id,
            name=payload.name,
            description=payload.description,
            properties=[item.model_dump(mode="json") for item in payload.properties],
            source_reference=payload.source_reference,
            material_family=payload.material_family,
            supported_technologies=payload.supported_technologies,
        )
        session.commit()
        session.refresh(material)
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The material record could not be saved.",
        ) from error
    return _material_read(material)


@router.get(
    "/projects/{project_id}/materials",
    response_model=list[MaterialRead],
)
def list_materials(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MaterialRead]:
    _owned_project(session, project_id, user.id)
    materials = session.scalars(
        select(MaterialRecord)
        .where(
            MaterialRecord.project_id == project_id,
            MaterialRecord.owner_id == user.id,
        )
        .order_by(MaterialRecord.updated_at.desc(), MaterialRecord.id)
    )
    return [_material_read(material) for material in materials]


@router.get("/materials/{material_id}", response_model=MaterialRead)
def read_material(
    material_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MaterialRead:
    return _material_read(_owned_material(session, material_id, user.id))


@router.patch(
    "/materials/{material_id}",
    response_model=MaterialRead,
    dependencies=[Depends(require_csrf)],
)
def update_material(
    material_id: UUID,
    payload: MaterialUpdate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MaterialRead:
    material = session.scalar(
        select(MaterialRecord)
        .join(Project, Project.id == MaterialRecord.project_id)
        .where(
            MaterialRecord.id == material_id,
            MaterialRecord.owner_id == user.id,
            Project.owner_id == user.id,
        )
        .with_for_update()
    )
    if material is None:
        raise _not_found("Material")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "properties":
            value = _normalize_material_properties(value, fallback_provenance=material.source_reference)
        setattr(material, field, value)
    material.version += 1
    session.add(
        MaterialRecordVersion(
            material_id=material.id,
            version=material.version,
            snapshot=_material_snapshot(material),
            changed_by_user_id=user.id,
        )
    )
    try:
        from backend.app.services.material_selection import invalidate_material_dependents

        invalidate_material_dependents(
            session,
            project_id=material.project_id,
            material_id=material.id,
            reason="The selected material record or its properties changed.",
        )
        session.commit()
        session.refresh(material)
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The material update could not be saved.",
        ) from error
    return _material_read(material)


@router.get(
    "/materials/{material_id}/versions",
    response_model=list[MaterialRecordVersionRead],
)
def list_material_versions(
    material_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MaterialRecordVersion]:
    material = _owned_material(session, material_id, user.id)
    return list(
        session.scalars(
            select(MaterialRecordVersion)
            .where(MaterialRecordVersion.material_id == material.id)
            .order_by(MaterialRecordVersion.version)
        )
    )


@router.delete(
    "/materials/{material_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def delete_material(
    material_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    material = _owned_material(session, material_id, user.id)
    session.delete(material)
    try:
        session.commit()
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The material record could not be deleted.",
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/processed-datasets/{processed_id}/materials",
    response_model=MaterialRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_material_from_dataset(
    processed_id: UUID,
    payload: MaterialFromDatasetRequest,
    request: Request,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MaterialRead:
    processed = _owned_processed_dataset(session, processed_id, user.id)
    property_mappings = [
        mapping
        for mapping in processed.column_mappings
        if mapping.get("role") == "material_property"
    ]
    if not property_mappings:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="This processing version has no explicitly mapped material properties.",
        )
    try:
        source_row = read_processed_row(
            request.app.state.settings,
            processed.artifact_filename,
            processed.artifact_sha256,
            payload.source_row_number,
        )
    except ScientificPipelineError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The selected source row was not found.",
        ) from error
    except DatasetStorageError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The processed dataset could not be safely read.",
        ) from error

    source_values = source_row.get("values", [])
    properties: list[dict[str, Any]] = []
    for mapping in property_mappings:
        column_index = mapping["source_column_index"]
        if column_index >= len(source_values):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="The selected source row has an inconsistent structure.",
            )
        raw_value = source_values[column_index]
        if isinstance(raw_value, dict) and "formula" in raw_value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "Formula-backed cells cannot be imported as direct material values. "
                    "Enter a source-supported value manually instead."
                ),
            )
        value_text = "" if raw_value is None else str(raw_value)
        properties.append(
            {
                "label": mapping["meaning_label"],
                "value": value_text,
                "is_quantitative": mapping["expected_type"] in {"numeric", "integer"},
                "unit": mapping.get("unit"),
                "unit_source": mapping.get("unit_source"),
                "classification": mapping.get("data_classification", "unknown"),
                "provenance": mapping.get("source_reference"),
            }
        )

    try:
        material = _create_material(
            session,
            project_id=processed.project_id,
            user_id=user.id,
            name=payload.material_name,
            description=payload.description,
            properties=properties,
            source_reference=payload.source_reference,
            source_dataset_id=processed.dataset_id,
            processed_dataset_id=processed.id,
            source_row_number=payload.source_row_number,
            source_filename=processed.source_filename,
            source_sha256=processed.source_sha256,
            mapping_approved=True,
        )
        session.commit()
        session.refresh(material)
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The dataset-backed material record could not be saved.",
        ) from error
    return _material_read(material)


@router.get("/ml/phase5/status")
def phase5_ml_status(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    root = Path(__file__).resolve().parents[3]
    manifest_path = root / "artifacts" / "phase5" / "phase5_exploratory_manifest.json"
    metrics_path = root / "reports" / "phase5" / "phase5_ml_metrics.json"
    if not manifest_path.is_file() or not metrics_path.is_file():
        return {
            "status": "unavailable",
            "primary_track": {"observation_count": 0, "doi_group_count": 0, "decision": "NO_TRAINING"},
            "exploratory_track": {"observation_count": 0, "doi_group_count": 0, "decision": "NOT_RUN"},
        }
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    return {
        "status": "available",
        "primary_track": metrics["track_a"],
        "exploratory_track": {
            **metrics["track_b"],
            "selected_model": manifest["selected_model"],
            "metrics": metrics["metrics"].get(manifest["selected_model"]),
            "baseline_comparison": metrics["baseline_comparison"].get(manifest["selected_model"]),
            "approval_status": "exploratory_not_approved",
        },
        "artifact": manifest,
    }


@router.get("/ml/availability", response_model=ModelAvailabilityRead)
def model_availability(
    session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> ModelAvailabilityRead:
    approved_entry = session.scalar(
        select(ModelRegistryEntry).where(ModelRegistryEntry.status == "approved").limit(1)
    )
    if approved_entry is None or get_prediction_provider() is None:
        return ModelAvailabilityRead(
            available=False,
            status="unavailable",
            reason=PREDICTION_BLOCK_REASON,
        )
    return ModelAvailabilityRead(
        available=False,
        status="unavailable",
        reason="A serving provider is not configured for the registered model.",
    )


@router.get("/ml/models", response_model=list[ModelRegistryRead])
def list_model_registry(
    session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> list[ModelRegistryEntry]:
    return list(
        session.scalars(
            select(ModelRegistryEntry).order_by(
                ModelRegistryEntry.created_at.desc(),
                ModelRegistryEntry.id,
            )
        )
    )


@router.post(
    "/ml/models",
    response_model=ModelRegistryRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_model_registry_entry(
    payload: ModelRegistryCreate,
    session: Session = Depends(get_session),
    reviewer: User = Depends(require_scientific_reviewer),
) -> ModelRegistryEntry:
    model = ModelRegistryEntry(
        name=payload.name,
        version=payload.version,
        status="pending_review",
        framework=payload.framework,
        artifact_format=payload.artifact_format,
        artifact_sha256=payload.artifact_sha256,
        feature_schema=payload.feature_schema,
        target_definition=payload.target_definition,
        training_configuration=payload.training_configuration,
        validation_configuration=payload.validation_configuration,
        reproducibility_metadata=payload.reproducibility_metadata,
        evaluation_metrics=payload.evaluation_metrics,
        applicability_domain=payload.applicability_domain,
        uncertainty_metadata=payload.uncertainty_metadata,
        limitations=payload.limitations,
        created_by_user_id=reviewer.id,
    )
    session.add(model)
    try:
        session.commit()
        session.refresh(model)
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A model with that name and version is already registered.",
        ) from error
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The model metadata could not be registered.",
        ) from error
    return model


@router.post(
    "/ml/models/{model_id}/review",
    response_model=ModelRegistryRead,
    dependencies=[Depends(require_csrf)],
)
def review_model(
    model_id: UUID,
    payload: ModelReviewRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(require_scientific_reviewer),
) -> ModelRegistryEntry:
    model = session.get(ModelRegistryEntry, model_id)
    if model is None:
        raise _not_found("Model")
    if model.status != "pending_review":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending model registrations can be reviewed.",
        )
    if payload.decision == "approve":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=PREDICTION_BLOCK_REASON,
        )
    model.status = "rejected"
    model.approved_by_user_id = None
    model.approved_at = None
    model.approval_note = payload.note
    try:
        session.commit()
        session.refresh(model)
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The model review decision could not be saved.",
        ) from error
    return model


@router.get("/ml/comparisons", response_model=list[ModelComparisonRead])
def list_model_comparisons(
    session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> list[ModelComparisonRead]:
    comparisons = session.scalars(
        select(ModelComparison).order_by(ModelComparison.created_at.desc())
    )
    return [
        ModelComparisonRead(
            id=item.id,
            name=item.name,
            evaluation_ids=item.evaluation_ids,
            comparison_configuration=item.comparison_configuration,
            results=item.results,
            limitations=item.limitations,
            created_at=item.created_at,
        )
        for item in comparisons
    ]


@router.post(
    "/ml/predict",
    response_model=PredictionAvailableRead | PredictionUnavailableRead,
    dependencies=[Depends(require_csrf)],
)
def request_prediction(
    payload: PredictionRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> PredictionAvailableRead | PredictionUnavailableRead | JSONResponse:
    if payload.project_id is not None:
        _owned_project(session, payload.project_id, user.id)
    artifact = Path(__file__).resolve().parents[3] / "artifacts" / "phase5" / "phase5_exploratory_best.joblib"
    manifest_path = artifact.with_name("phase5_exploratory_manifest.json")
    if not artifact.is_file() or not manifest_path.is_file():
        return PredictionUnavailableRead(status="unavailable", reason=PREDICTION_BLOCK_REASON)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    features = manifest["features"]
    if not any(name in payload.feature_inputs for name in features):
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"status": "unavailable", "reason": PREDICTION_BLOCK_REASON},
        )
    missing = [name for name in features if name not in payload.feature_inputs or payload.feature_inputs[name] is None]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Missing required exploratory-model features: {', '.join(missing)}.",
        )

    numeric_units = {
        "organic_pct": "%",
        "bet": "m2/g",
        "pore_vol": "cm3/g",
        "pore_diam": "nm",
        "temp_c": "degC",
        "co2_vol": "vol%",
        "rh": "%",
    }
    warnings: list[str] = []
    row: dict[str, Any] = {}
    for name in features:
        raw = payload.feature_inputs[name]
        if name in numeric_units:
            try:
                number = float(raw)
            except (TypeError, ValueError):
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{name} must be numeric.")
            if not math.isfinite(number):
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{name} must be finite.")
            supplied_unit = payload.input_units.get(name)
            if supplied_unit not in {None, "", numeric_units[name]}:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"{name} unit must be {numeric_units[name]} or omitted.",
                )
            if name == "organic_pct" and number > 100:
                warnings.append("organic_pct exceeds 100%; review the adsorbent-basis definition.")
            row[name] = number
        else:
            text = str(raw).strip()
            if not text:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{name} cannot be blank.")
            row[name] = text

    model = joblib.load(artifact)
    frame = pd.DataFrame([row], columns=features)
    try:
        value = float(model.predict(frame)[0])
    except Exception as error:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Exploratory prediction failed: {type(error).__name__}.") from error
    if not math.isfinite(value):
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Exploratory prediction was non-finite.")

    return PredictionAvailableRead(
        status="available",
        model_status="exploratory",
        model_name=manifest["selected_model"],
        model_version="phase5-exploratory-v1",
        predicted_co2_capacity_mmol_g=value,
        output_unit="mmol/g",
        applicability={
            "status": "extrapolation_warning_required",
            "observed_training_rows": manifest["observation_count"],
            "doi_groups": manifest["doi_group_count"],
            "features_used": features,
            "warnings": warnings,
        },
        limitations=[
            "EXPLORATORY — NOT SCIENTIFICALLY VALIDATED.",
            "The workbook capacity target endpoint and original primary-source basis remain unresolved.",
            "Not approved for publication, engineering optimization, or downstream investment decisions.",
        ],
    )


@router.get("/ml/dataset-validation")
def get_ml_dataset_validation(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return dataset_validation()


@router.get("/scientific-validation/report")
def get_scientific_validation_report(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return scientific_validation_report()


@router.get("/scientific-validation/parameter-registry")
def get_scientific_parameter_registry(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return parameter_registry()


@router.get("/scientific-validation/catalogue")
def get_scientific_data_catalogue(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return scientific_data_catalogue()


@router.get("/scientific-validation/cohort-reconciliation")
def get_cohort_reconciliation(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return cohort_reconciliation()


@router.get("/scientific-validation/literature")
def get_scientific_literature_validation(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return literature_verification()


@router.get("/scientific-validation/engineering-evidence")
def get_scientific_engineering_evidence(
    _session: Session = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return engineering_evidence()


@router.get("/ml/projects/{project_id}/dataset-approvals", response_model=list[MLDatasetApprovalRead])
def list_ml_dataset_approvals(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MLDatasetApproval]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MLDatasetApproval)
        .where(MLDatasetApproval.project_id == project_id, MLDatasetApproval.owner_id == user.id)
        .order_by(MLDatasetApproval.created_at.desc())
    ))


@router.post("/ml/projects/{project_id}/dataset-approvals", response_model=MLDatasetApprovalRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def request_ml_dataset_approval(
    project_id: UUID,
    payload: MLDatasetApprovalRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MLDatasetApproval:
    _owned_project(session, project_id, user.id)
    validation = dataset_validation()
    if payload.dataset_sha256 != validation["dataset_sha256"]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The submitted dataset does not match the protected modeling dataset.")
    row = MLDatasetApproval(
        project_id=project_id,
        owner_id=user.id,
        dataset_identifier="data/processed/modeling_dataset.csv",
        dataset_sha256=payload.dataset_sha256,
        status="pending_review",
        target_definition=payload.target_definition,
        feature_manifest=payload.feature_manifest,
        source_verification=payload.source_verification,
        unresolved_evidence=payload.unresolved_evidence,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.post("/ml/projects/{project_id}/dataset-approvals/{approval_id}/review", response_model=MLDatasetApprovalRead, dependencies=[Depends(require_csrf)])
def review_ml_dataset_approval(
    project_id: UUID,
    approval_id: UUID,
    payload: MLDatasetReviewRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(require_scientific_reviewer),
) -> MLDatasetApproval:
    project = session.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise _not_found("Project")
    row = session.scalar(
        select(MLDatasetApproval).where(
            MLDatasetApproval.id == approval_id,
            MLDatasetApproval.project_id == project_id,
        )
    )
    if row is None:
        raise _not_found("ML dataset approval")
    if row.status != "pending_review":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only pending dataset approvals can be reviewed.")
    if payload.decision == "approve":
        verification = row.source_verification
        required = (
            "primary_sources_verified",
            "target_endpoint_verified",
            "target_unit_verified",
            "conditions_comparable",
            "cycle_conditions_separated",
        )
        if row.unresolved_evidence or any(verification.get(key) is not True for key in required):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Scientific dataset approval remains blocked by unresolved source or target evidence.",
            )
    row.status = "approved" if payload.decision == "approve" else "rejected"
    row.review_note = payload.note
    row.reviewer_user_id = reviewer.id
    row.reviewed_at = datetime.now(timezone.utc)
    session.commit()
    session.refresh(row)
    return row


@router.post("/ml/projects/{project_id}/training-runs", response_model=MLTrainingRunRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def run_ml_training(
    project_id: UUID,
    payload: MLTrainingRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> MLTrainingRun:
    _owned_project(session, project_id, user.id)
    validation = dataset_validation()
    frame = pd.read_csv(MODELING_DATASET)
    features = payload.features or CORE_FEATURES
    if any(feature not in CORE_FEATURES for feature in features):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only the declared core feature manifest is eligible.")
    approval = session.scalar(
        select(MLDatasetApproval)
        .where(
            MLDatasetApproval.project_id == project_id,
            MLDatasetApproval.owner_id == user.id,
            MLDatasetApproval.dataset_identifier == payload.dataset_identifier,
            MLDatasetApproval.dataset_sha256 == payload.dataset_sha256,
            MLDatasetApproval.status == "approved",
        )
        .order_by(MLDatasetApproval.reviewed_at.desc())
        .limit(1)
    )
    groups = frame["publication_group_for_split"].astype(str)
    cohort = cohort_fingerprint(frame, features, "capacity", groups)
    input_payload = payload.model_dump()
    input_hash = canonical_hash(input_payload)
    blocked = (
        payload.dataset_sha256 != validation["dataset_sha256"]
        or approval is None
        or validation["scientifically_validated"] is not True
        or validation["supervised_ml_eligible"] is not True
    )
    if blocked:
        response = {
            "status": "blocked",
            "fold_metrics": {},
            "summary_metrics": {},
            "baseline_comparison": {},
            "explainability": {},
            "applicability_domain": {},
            "reproducibility": {
                "random_seed": payload.random_seed,
                "groupkfold": {"strategy": "GroupKFold", "group_column": "publication_group_for_split"},
                "model_candidates": ["DummyRegressor", "Ridge", "RandomForest", "XGBoost", "SVR", "MLP"],
            },
            "limitations": [
                APPROVAL_GATE,
                "No model was trained or registered as an approved deployment candidate.",
            ],
        }
    else:
        try:
            response = evaluate_with_groupkfold(frame, features=features, random_seed=payload.random_seed, folds=payload.folds)
            if response["status"] == "completed":
                response["limitations"].append("Training was enabled only by an explicit scientific dataset approval.")
        except (ValueError, RuntimeError) as error:
            response = {
                "status": "failed",
                "fold_metrics": {},
                "summary_metrics": {},
                "baseline_comparison": {},
                "explainability": {},
                "applicability_domain": {},
                "reproducibility": {"random_seed": payload.random_seed},
                "limitations": [f"Training failed safely: {type(error).__name__}: {str(error)}"],
            }
    row = MLTrainingRun(
        project_id=project_id,
        owner_id=user.id,
        dataset_identifier=payload.dataset_identifier,
        dataset_sha256=payload.dataset_sha256,
        status=response["status"],
        approval_gate=APPROVAL_GATE,
        cohort_fingerprint=cohort,
        feature_manifest={"features": features, "target": "CO2 Capacity (mmol/g)", "group_column": "publication_group_for_split"},
        configuration={"random_seed": payload.random_seed, "folds": payload.folds, "strategy": "DOI-based GroupKFold"},
        fold_metrics=response["fold_metrics"],
        summary_metrics=response["summary_metrics"],
        baseline_comparison=response["baseline_comparison"],
        explainability=response["explainability"],
        applicability_domain=response["applicability_domain"],
        reproducibility=response["reproducibility"],
        limitations=response["limitations"],
        input_hash=input_hash,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/ml/projects/{project_id}/training-runs", response_model=list[MLTrainingRunRead])
def list_ml_training_runs(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[MLTrainingRun]:
    _owned_project(session, project_id, user.id)
    return list(session.scalars(
        select(MLTrainingRun)
        .where(MLTrainingRun.project_id == project_id, MLTrainingRun.owner_id == user.id)
        .order_by(MLTrainingRun.created_at.desc())
    ))
