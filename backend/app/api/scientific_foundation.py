import csv
import io
import json
import math
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user, require_scientific_reviewer
from backend.app.db.session import get_session
from backend.app.models.engineering import CalculationRun
from backend.app.models.process_design import LiteratureReferenceCase
from backend.app.models.project import Project
from backend.app.models.scientific_foundation import (
    EngineeringDesignBasisVersion,
    ScientificParameterRecord,
)
from backend.app.models.user import User
from backend.app.schemas.scientific_foundation import (
    DesignBasisVersionCreate,
    DesignBasisVersionRead,
    ScientificFoundationImportRead,
    ScientificParameterCreate,
    ScientificParameterImportRequest,
    ScientificParameterRead,
    ScientificParameterReview,
)
from backend.app.services.scientific_foundation import (
    catalog_response,
    count_required_gaps,
    empty_sections,
    gap_report,
    normalize_sections,
)

router = APIRouter(tags=["scientific-foundation"])

_TEMPLATE_COLUMNS = {
    "adsorption_experiment": (
        "record_id", "literature_reference_case_id", "calculation_run_id",
        "parameter_name", "value", "value_type", "unit",
        "source_classification", "source_doi", "document_identifier", "source_url",
        "source_location", "acquisition_method", "confidence", "experiment_id",
        "adsorbent_id", "adsorption_temperature_value", "adsorption_temperature_unit",
        "adsorption_pressure_value", "adsorption_pressure_unit", "co2_concentration",
        "co2_concentration_basis", "humidity_value", "humidity_unit",
        "measurement_method", "limitations_json", "notes",
    ),
    "regeneration_experiment": (
        "record_id", "literature_reference_case_id", "calculation_run_id",
        "parameter_name", "value", "value_type", "unit",
        "source_classification", "source_doi", "document_identifier", "source_url",
        "source_location", "acquisition_method", "confidence", "experiment_id",
        "adsorbent_id", "cycle_number", "regeneration_temperature_value",
        "regeneration_temperature_unit", "regeneration_pressure_value",
        "regeneration_pressure_unit", "regeneration_atmosphere", "measurement_method",
        "limitations_json", "notes",
    ),
    "equipment_specification": (
        "record_id", "literature_reference_case_id", "calculation_run_id",
        "parameter_name", "value", "value_type", "unit",
        "source_classification", "source_doi", "document_identifier", "source_url",
        "source_location", "acquisition_method", "confidence", "equipment_id",
        "equipment_type", "manufacturer", "model", "process_service",
        "design_pressure_value", "design_pressure_unit", "design_temperature_value",
        "design_temperature_unit", "rated_duty_value", "rated_duty_unit",
        "document_revision", "limitations_json", "notes",
    ),
    "pilot_measurement": (
        "record_id", "literature_reference_case_id", "calculation_run_id",
        "parameter_name", "value", "value_type", "unit",
        "source_classification", "source_doi", "document_identifier", "source_url",
        "source_location", "acquisition_method", "confidence", "measurement_id",
        "timestamp_utc", "equipment_id", "measurement_location", "operating_mode",
        "scenario_id", "calibration_reference", "limitations_json", "notes",
    ),
}
_BASE_COLUMNS = {
    "record_id", "literature_reference_case_id", "calculation_run_id",
    "parameter_name", "value", "value_type", "unit",
    "source_classification", "source_doi", "document_identifier", "source_url",
    "source_location", "acquisition_method", "confidence", "limitations_json", "notes",
}
_TEMPLATE_FILES = {
    "adsorption_experiment": "adsorption_experiment.csv",
    "regeneration_experiment": "regeneration_experiment.csv",
    "equipment_specification": "equipment_specification.csv",
    "pilot_measurement": "pilot_measurement.csv",
}
_TEMPLATE_DIR = Path(__file__).resolve().parents[3] / "docs" / "templates"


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


def _parameter_read(record: ScientificParameterRecord) -> ScientificParameterRead:
    return ScientificParameterRead.model_validate(record)


def _latest_basis(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
) -> EngineeringDesignBasisVersion | None:
    return session.scalar(
        select(EngineeringDesignBasisVersion)
        .where(
            EngineeringDesignBasisVersion.project_id == project_id,
            EngineeringDesignBasisVersion.owner_id == owner_id,
        )
        .order_by(EngineeringDesignBasisVersion.version.desc())
        .limit(1)
    )


def _evidence_status(source: str, value: str | None) -> str:
    if value is None:
        return "missing"
    if source == "engineering_assumption":
        return "assumed"
    if source == "calculated":
        return "calculated"
    if source == "industrial_measurement":
        return "measured"
    if source == "experimental_literature":
        return "literature_derived"
    return "unverified"


def _validate_linked_records(
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    data: ScientificParameterCreate,
) -> tuple[LiteratureReferenceCase | None, CalculationRun | None]:
    literature_case = None
    calculation_run = None
    if data.literature_reference_case_id:
        literature_case = session.scalar(
            select(LiteratureReferenceCase).where(
                LiteratureReferenceCase.id == data.literature_reference_case_id,
                LiteratureReferenceCase.project_id == project_id,
                LiteratureReferenceCase.owner_id == owner_id,
            )
        )
        if literature_case is None:
            raise _not_found("Literature reference case")
    if data.calculation_run_id:
        calculation_run = session.scalar(
            select(CalculationRun).where(
                CalculationRun.id == data.calculation_run_id,
                CalculationRun.project_id == project_id,
                CalculationRun.owner_id == owner_id,
            )
        )
        if calculation_run is None:
            raise _not_found("Calculation run")
    return literature_case, calculation_run


def _new_parameter(
    project_id: UUID,
    owner_id: UUID,
    data: ScientificParameterCreate,
    literature_case: LiteratureReferenceCase | None,
    calculation_run: CalculationRun | None,
) -> ScientificParameterRecord:
    source_doi = data.source_doi or (literature_case.doi if literature_case else None)
    source_url = data.source_url or (literature_case.source_url if literature_case else None)
    document_identifier = data.document_identifier
    if literature_case and not (source_doi or source_url or document_identifier):
        document_identifier = literature_case.full_citation
    return ScientificParameterRecord(
        id=uuid4(),
        project_id=project_id,
        owner_id=owner_id,
        literature_reference_case_id=(
            literature_case.id if literature_case is not None else None
        ),
        calculation_run_id=calculation_run.id if calculation_run is not None else None,
        parameter_name=data.parameter_name,
        description=data.description,
        value=data.value,
        value_type=data.value_type,
        unit=data.unit,
        source_classification=data.source_classification,
        source_doi=source_doi,
        document_identifier=document_identifier,
        source_url=source_url,
        source_location=data.source_location,
        acquisition_method=data.acquisition_method,
        confidence=data.confidence,
        verification_status=_evidence_status(data.source_classification, data.value),
        review_status=(
            "not_required" if data.source_classification == "calculated" else "pending"
        ),
        context=data.context,
        limitations=data.limitations,
        notes=data.notes,
    )


def _csv_parameter_rows(
    content: str,
    template_name: str,
) -> list[ScientificParameterCreate]:
    expected = _TEMPLATE_COLUMNS[template_name]
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
    if reader.fieldnames is None or tuple(reader.fieldnames) != expected:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"CSV headers must exactly match the {template_name} template.",
        )
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="CSV contains duplicate column names.",
        )

    records: list[ScientificParameterCreate] = []
    seen_parameters: set[tuple[str, str]] = set()
    contexts_by_id: dict[str, dict[str, str]] = {}
    context_columns = [column for column in expected if column not in _BASE_COLUMNS]
    for row_number, row in enumerate(reader, start=2):
        if row is None or not any((value or "").strip() for value in row.values()):
            continue
        if None in row:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"CSV row {row_number} has more values than the template.",
            )
        if any(value is None for value in row.values()):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"CSV row {row_number} has fewer values than the template.",
            )
        record_id = (row.get("record_id") or "").strip()
        name = (row.get("parameter_name") or "").strip()
        if not record_id or not name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"CSV row {row_number} requires record_id and parameter_name.",
            )
        duplicate_key = (record_id.casefold(), name.casefold())
        if duplicate_key in seen_parameters:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"CSV row {row_number} duplicates parameter {name!r} for record {record_id!r}.",
            )
        seen_parameters.add(duplicate_key)
        context = {
            column: row[column]
            for column in context_columns
            if row.get(column) is not None and row[column] != ""
        }
        prior_context = contexts_by_id.setdefault(record_id, context)
        if prior_context != context:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"CSV rows for record {record_id!r} have inconsistent conditions or metadata.",
            )
        for column, value in context.items():
            if column.endswith("_value") and value.strip():
                try:
                    number = Decimal(value)
                except (InvalidOperation, ValueError):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"CSV row {row_number} field {column} must be numeric.",
                    ) from None
                if not number.is_finite() or not math.isfinite(float(number)):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"CSV row {row_number} field {column} must be finite.",
                    )
                unit_column = column.removesuffix("_value") + "_unit"
                if unit_column in expected and not (row.get(unit_column) or "").strip():
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"CSV row {row_number} requires {unit_column} with {column}.",
                    )
        if row.get("co2_concentration", "").strip():
            try:
                co2_fraction = Decimal(row["co2_concentration"])
            except (InvalidOperation, ValueError):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CSV row {row_number} CO2 concentration must be numeric.",
                ) from None
            if not co2_fraction.is_finite() or not 0 <= co2_fraction <= 1:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CSV row {row_number} CO2 concentration must be between 0 and 1.",
                )
            if not (row.get("co2_concentration_basis") or "").strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CSV row {row_number} requires the CO2 concentration basis.",
                )
        if row.get("cycle_number", "").strip():
            try:
                cycle_number = int(row["cycle_number"])
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CSV row {row_number} cycle_number must be a positive integer.",
                ) from None
            if cycle_number < 1:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CSV row {row_number} cycle_number must be a positive integer.",
                )
        if row.get("timestamp_utc", "").strip():
            try:
                datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00"))
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CSV row {row_number} timestamp_utc must be ISO 8601.",
                ) from None
        limitations_text = row.get("limitations_json") or ""
        if limitations_text.strip():
            try:
                limitations = json.loads(limitations_text)
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CSV row {row_number} limitations_json must be a JSON array.",
                ) from None
            if not isinstance(limitations, list) or not all(
                isinstance(item, str) for item in limitations
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CSV row {row_number} limitations_json must be a JSON array of strings.",
                )
        else:
            limitations = []
        value = row.get("value")
        try:
            record = ScientificParameterCreate(
                parameter_name=row["parameter_name"],
                value=value if value not in (None, "") else None,
                value_type=row["value_type"],
                unit=row.get("unit") or None,
                source_classification=row["source_classification"],
                literature_reference_case_id=(
                    row.get("literature_reference_case_id") or None
                ),
                calculation_run_id=(
                    row.get("calculation_run_id") or None
                ),
                source_doi=row.get("source_doi") or None,
                document_identifier=row.get("document_identifier") or None,
                source_url=row.get("source_url") or None,
                source_location=row.get("source_location") or None,
                acquisition_method=row.get("acquisition_method") or None,
                confidence=row.get("confidence") or "unassessed",
                context={"record_id": record_id, "template_name": template_name, **context},
                limitations=limitations,
                notes=row.get("notes") or None,
            )
        except ValidationError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"CSV row {row_number} is invalid: {error.errors(include_input=False)}",
            ) from error
        records.append(record)
    if not records:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="CSV contains no parameter records.",
        )
    if len(records) > 5000:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="CSV may contain at most 5000 parameter records.",
        )
    return records


@router.get("/scientific-foundation/design-basis/catalog")
def read_design_basis_catalog() -> dict[str, Any]:
    return {"sections": catalog_response()}


@router.get(
    "/projects/{project_id}/scientific-parameters",
    response_model=list[ScientificParameterRead],
)
def list_scientific_parameters(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[ScientificParameterRead]:
    _owned_project(session, project_id, user.id)
    records = session.scalars(
        select(ScientificParameterRecord)
        .where(
            ScientificParameterRecord.project_id == project_id,
            ScientificParameterRecord.owner_id == user.id,
        )
        .order_by(ScientificParameterRecord.created_at.desc())
    )
    return [_parameter_read(record) for record in records]


@router.get("/projects/{project_id}/scientific-parameters/export")
def export_scientific_parameters(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    _owned_project(session, project_id, user.id)
    records = session.scalars(
        select(ScientificParameterRecord)
        .where(
            ScientificParameterRecord.project_id == project_id,
            ScientificParameterRecord.owner_id == user.id,
        )
        .order_by(ScientificParameterRecord.created_at, ScientificParameterRecord.id)
    )
    output = io.StringIO(newline="")
    columns = (
        "id", "parameter_name", "description", "value", "value_type", "unit",
        "source_classification", "source_doi", "document_identifier", "source_url",
        "source_location", "acquisition_method", "confidence", "verification_status",
        "review_status", "literature_reference_case_id", "calculation_run_id",
        "context_json", "limitations_json", "notes", "reviewer_note", "reviewed_at",
        "recorded_at", "created_at",
    )
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    for record in records:
        writer.writerow(
            {
                "id": record.id,
                "parameter_name": record.parameter_name,
                "description": record.description,
                "value": record.value,
                "value_type": record.value_type,
                "unit": record.unit,
                "source_classification": record.source_classification,
                "source_doi": record.source_doi,
                "document_identifier": record.document_identifier,
                "source_url": record.source_url,
                "source_location": record.source_location,
                "acquisition_method": record.acquisition_method,
                "confidence": record.confidence,
                "verification_status": record.verification_status,
                "review_status": record.review_status,
                "literature_reference_case_id": record.literature_reference_case_id,
                "calculation_run_id": record.calculation_run_id,
                "context_json": json.dumps(record.context, sort_keys=True),
                "limitations_json": json.dumps(record.limitations, ensure_ascii=False),
                "notes": record.notes,
                "reviewer_note": record.reviewer_note,
                "reviewed_at": record.reviewed_at.isoformat() if record.reviewed_at else "",
                "recorded_at": record.recorded_at.isoformat(),
                "created_at": record.created_at.isoformat(),
            }
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="scientific_parameter_registry.csv"'
        },
    )


@router.post(
    "/projects/{project_id}/scientific-parameters",
    response_model=ScientificParameterRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_scientific_parameter(
    project_id: UUID,
    data: ScientificParameterCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ScientificParameterRead:
    _owned_project(session, project_id, user.id)
    literature_case, calculation_run = _validate_linked_records(
        session, project_id, user.id, data
    )
    record = _new_parameter(
        project_id,
        user.id,
        data,
        literature_case,
        calculation_run,
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return _parameter_read(record)


@router.post(
    "/projects/{project_id}/scientific-parameters/import",
    response_model=ScientificFoundationImportRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def import_scientific_parameters(
    project_id: UUID,
    data: ScientificParameterImportRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ScientificFoundationImportRead:
    _owned_project(session, project_id, user.id)
    records = _csv_parameter_rows(data.csv_content, data.template_name)
    existing_keys = {
        (
            str(record.context.get("template_name", "")),
            str(record.context.get("record_id", "")).casefold(),
            record.parameter_name.casefold(),
        )
        for record in session.scalars(
            select(ScientificParameterRecord).where(
                ScientificParameterRecord.project_id == project_id,
                ScientificParameterRecord.owner_id == user.id,
            )
        )
    }
    if any(
        (
            str(record.context.get("template_name", "")),
            str(record.context.get("record_id", "")).casefold(),
            record.parameter_name.casefold(),
        )
        in existing_keys
        for record in records
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Import duplicates an existing scientific parameter record.",
        )
    created: list[ScientificParameterRecord] = []
    for item in records:
        literature_case, calculation_run = _validate_linked_records(
            session, project_id, user.id, item
        )
        record = _new_parameter(project_id, user.id, item, literature_case, calculation_run)
        session.add(record)
        created.append(record)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Import conflicts with existing project data.",
        ) from None
    for record in created:
        session.refresh(record)
    return ScientificFoundationImportRead(
        imported_count=len(created),
        parameter_records=[_parameter_read(record) for record in created],
    )


@router.get(
    "/projects/{project_id}/scientific-parameter-templates/{template_name}",
)
def download_scientific_parameter_template(
    project_id: UUID,
    template_name: str,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> FileResponse:
    _owned_project(session, project_id, user.id)
    filename = _TEMPLATE_FILES.get(template_name)
    if filename is None:
        raise _not_found("Scientific data template")
    return FileResponse(
        _TEMPLATE_DIR / filename,
        filename=filename,
        media_type="text/csv",
    )


@router.post(
    "/projects/{project_id}/scientific-parameters/{parameter_id}/review",
    response_model=ScientificParameterRead,
    dependencies=[Depends(require_csrf)],
)
def review_scientific_parameter(
    project_id: UUID,
    parameter_id: UUID,
    data: ScientificParameterReview,
    session: Session = Depends(get_session),
    user: User = Depends(require_scientific_reviewer),
) -> ScientificParameterRead:
    _owned_project(session, project_id, user.id)
    record = session.scalar(
        select(ScientificParameterRecord).where(
            ScientificParameterRecord.id == parameter_id,
            ScientificParameterRecord.project_id == project_id,
            ScientificParameterRecord.owner_id == user.id,
        )
    )
    if record is None:
        raise _not_found("Scientific parameter")
    if data.decision == "verified":
        if record.value is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A parameter without a value cannot be verified.",
            )
        if record.source_classification not in {
            "experimental_literature",
            "industrial_measurement",
            "equipment_vendor_specification",
        }:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Only directly sourced literature, measurement, or equipment records can be verified.",
            )
        if not (
            record.source_doi or record.document_identifier or record.source_url
        ) or not record.source_location or not record.acquisition_method:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Verification requires an identifiable source, source location, and acquisition method.",
            )
        record.verification_status = "verified"
        record.review_status = "approved"
        record.confidence = data.confidence
    else:
        record.verification_status = "unverified"
        record.review_status = "rejected"
    record.reviewer_note = data.reviewer_note
    record.reviewer_user_id = user.id
    record.reviewed_at = datetime.now(timezone.utc)
    session.commit()
    session.refresh(record)
    return _parameter_read(record)


@router.get(
    "/projects/{project_id}/engineering-design-basis",
)
def read_engineering_design_basis(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    latest = _latest_basis(session, project_id, user.id)
    versions = session.scalars(
        select(EngineeringDesignBasisVersion)
        .where(
            EngineeringDesignBasisVersion.project_id == project_id,
            EngineeringDesignBasisVersion.owner_id == user.id,
        )
        .order_by(EngineeringDesignBasisVersion.version.desc())
    )
    return {
        "catalog": catalog_response(),
        "latest": DesignBasisVersionRead.model_validate(latest).model_dump(mode="json")
        if latest
        else None,
        "versions": [
            DesignBasisVersionRead.model_validate(version).model_dump(mode="json")
            for version in versions
        ],
    }


@router.post(
    "/projects/{project_id}/engineering-design-basis/versions",
    response_model=DesignBasisVersionRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_engineering_design_basis_version(
    project_id: UUID,
    data: DesignBasisVersionCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> DesignBasisVersionRead:
    _owned_project(session, project_id, user.id)
    latest = _latest_basis(session, project_id, user.id)
    expected_base = latest.version if latest else None
    if data.base_version != expected_base:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The design basis changed. Reload the latest version before saving.",
        )

    parameter_ids = {
        field.scientific_parameter_id
        for fields in data.sections.values()
        for field in fields.values()
        if field.scientific_parameter_id is not None
    }
    parameter_lookup: dict[UUID, ScientificParameterRecord] = {}
    if parameter_ids:
        parameter_lookup = {
            record.id: record
            for record in session.scalars(
                select(ScientificParameterRecord).where(
                    ScientificParameterRecord.id.in_(parameter_ids),
                    ScientificParameterRecord.project_id == project_id,
                    ScientificParameterRecord.owner_id == user.id,
                )
            )
        }
        if set(parameter_lookup) != parameter_ids:
            raise _not_found("Linked scientific parameter")
    try:
        sections = normalize_sections(
            data.sections,
            prior=latest.sections if latest else empty_sections(),
            parameter_lookup=parameter_lookup,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    version = EngineeringDesignBasisVersion(
        id=uuid4(),
        project_id=project_id,
        owner_id=user.id,
        version=(latest.version + 1) if latest else 1,
        sections=sections,
        missing_required_count=count_required_gaps(sections),
        created_by_user_id=user.id,
    )
    session.add(version)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A concurrent design-basis version was created. Reload and retry.",
        ) from None
    session.refresh(version)
    return DesignBasisVersionRead.model_validate(version)


@router.get(
    "/projects/{project_id}/data-gaps",
)
def read_data_gaps(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _owned_project(session, project_id, user.id)
    latest = _latest_basis(session, project_id, user.id)
    sections = latest.sections if latest else empty_sections()
    return gap_report(
        sections,
        project_id,
        latest.version if latest else None,
    )


@router.get("/projects/{project_id}/scientific-foundation/templates")
def list_scientific_templates(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict[str, list[dict[str, Any]]]:
    _owned_project(session, project_id, user.id)
    return {
        "templates": [
            {
                "name": name,
                "filename": filename,
                "download_url": f"/api/projects/{project_id}/scientific-parameter-templates/{name}",
                "columns": list(_TEMPLATE_COLUMNS[name]),
            }
            for name, filename in _TEMPLATE_FILES.items()
        ]
    }
