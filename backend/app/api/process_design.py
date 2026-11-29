from datetime import datetime, timezone
import re
import json
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.db.session import get_session
from backend.app.models.dataset import Dataset
from backend.app.models.engineering import CalculationRun
from backend.app.models.pipeline import MaterialRecord, ProcessedDataset
from backend.app.models.process_design import (
    CaptureTechnologyRegistry,
    GasStream,
    IndustryRegistry,
    LiteratureReferenceCase,
    ProcessConfiguration,
    ProcessScenario,
    ProcessSource,
)
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.schemas.process_design import (
    AcquisitionTemplateImport,
    AcquisitionTemplateImportRead,
    CaptureTechnologyCreate,
    CaptureTechnologyRead,
    GasComponentInput,
    GasStreamConditionsInput,
    GasStreamCreate,
    GasStreamFromDatasetRequest,
    GasStreamRead,
    IndustryRead,
    LiteratureParameterInput,
    LiteratureReferenceCaseCreate,
    LiteratureReferenceCaseRead,
    LiteratureVerificationRequest,
    ProcessConfigurationCreate,
    ProcessConfigurationRead,
    ProcessScenarioCreate,
    ProcessScenarioNameUpdate,
    ProcessScenarioRead,
    ProcessSourceCreate,
    ProcessSourceRead,
)
from backend.app.services.process_design import (
    gas_stream_validation_warnings,
    literature_case_validation_warnings,
    scenario_completeness_report,
)
from backend.app.services.acquisition import (
    literature_groups,
    literature_parameter_from_row,
    parse_acquisition_csv,
)
from backend.app.services.scientific_pipeline import (
    DatasetStorageError,
    ScientificPipelineError,
    read_processed_row,
)

router = APIRouter(tags=["process-design"])

_REQUIRED_REVIEW_STATUS = {"verified", "partially_verified"}
def _not_found(resource: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"{resource} not found.",
    )


def _acquisition_json(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Acquisition JSON metadata is invalid.",
        ) from error
    if not isinstance(parsed, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Acquisition JSON metadata must be an object.",
        )
    return parsed


def _owned_project(session: Session, project_id: UUID, owner_id: UUID) -> Project:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    if project is None:
        raise _not_found("Project")
    return project


def _owned_source(
    session: Session, source_id: UUID, project_id: UUID, owner_id: UUID
) -> ProcessSource:
    source = session.scalar(
        select(ProcessSource).where(
            ProcessSource.id == source_id,
            ProcessSource.project_id == project_id,
            ProcessSource.owner_id == owner_id,
        )
    )
    if source is None:
        raise _not_found("Emission source")
    return source


def _owned_gas_stream(
    session: Session, stream_id: UUID, project_id: UUID, owner_id: UUID
) -> GasStream:
    stream = session.scalar(
        select(GasStream).where(
            GasStream.id == stream_id,
            GasStream.project_id == project_id,
            GasStream.owner_id == owner_id,
        )
    )
    if stream is None:
        raise _not_found("Gas stream")
    return stream


def _owned_reference_case(
    session: Session, case_id: UUID, project_id: UUID, owner_id: UUID
) -> LiteratureReferenceCase:
    reference_case = session.scalar(
        select(LiteratureReferenceCase).where(
            LiteratureReferenceCase.id == case_id,
            LiteratureReferenceCase.project_id == project_id,
            LiteratureReferenceCase.owner_id == owner_id,
        )
    )
    if reference_case is None:
        raise _not_found("Literature reference case")
    return reference_case


def _owned_configuration(
    session: Session, configuration_id: UUID, project_id: UUID, owner_id: UUID
) -> ProcessConfiguration:
    configuration = session.scalar(
        select(ProcessConfiguration).where(
            ProcessConfiguration.id == configuration_id,
            ProcessConfiguration.project_id == project_id,
            ProcessConfiguration.owner_id == owner_id,
        )
    )
    if configuration is None:
        raise _not_found("Process configuration")
    return configuration


def _owned_material(
    session: Session, material_id: UUID, project_id: UUID, owner_id: UUID
) -> MaterialRecord:
    material = session.scalar(
        select(MaterialRecord).where(
            MaterialRecord.id == material_id,
            MaterialRecord.project_id == project_id,
            MaterialRecord.owner_id == owner_id,
        )
    )
    if material is None:
        raise _not_found("Material")
    return material


def _technology(
    session: Session, code: str, project_id: UUID, owner_id: UUID
) -> CaptureTechnologyRegistry:
    technology = session.get(CaptureTechnologyRegistry, code)
    if technology is None or (
        not technology.is_builtin
        and (technology.project_id != project_id or technology.owner_id != owner_id)
    ):
        raise _not_found("Capture technology")
    return technology


def _require_industry(session: Session, industry_code: str) -> IndustryRegistry:
    industry = session.get(IndustryRegistry, industry_code)
    if industry is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected industry is not available.",
        )
    return industry


def _reject_unreviewed_verified_status(verification_status: str) -> None:
    if verification_status in _REQUIRED_REVIEW_STATUS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Verification status can be changed only through the source-review workflow.",
        )


def _source_read(source: ProcessSource) -> ProcessSourceRead:
    return ProcessSourceRead.model_validate(source)


def _gas_stream_read(stream: GasStream) -> GasStreamRead:
    return GasStreamRead(
        id=stream.id,
        project_id=stream.project_id,
        industry_code=stream.industry_code,
        source_id=stream.source_id,
        name=stream.name,
        composition_basis=stream.composition_basis,
        components=stream.components,
        conditions=stream.conditions,
        data_classification=stream.data_classification,
        verification_status=stream.verification_status,
        source_reference=stream.source_reference,
        source_dataset_id=stream.source_dataset_id,
        processed_dataset_id=stream.processed_dataset_id,
        source_row_number=stream.source_row_number,
        source_filename=stream.source_filename,
        source_sha256=stream.source_sha256,
        created_at=stream.created_at.isoformat(),
        validation_warnings=gas_stream_validation_warnings(
            stream.components, stream.conditions, stream.composition_basis
        ),
    )


def _reference_case_read(
    reference_case: LiteratureReferenceCase,
) -> LiteratureReferenceCaseRead:
    return LiteratureReferenceCaseRead(
        id=reference_case.id,
        project_id=reference_case.project_id,
        industry_code=reference_case.industry_code,
        source_id=reference_case.source_id,
        name=reference_case.name,
        doi=reference_case.doi,
        source_url=reference_case.source_url,
        full_citation=reference_case.full_citation,
        parameters=reference_case.parameters,
        experimental_conditions=reference_case.experimental_conditions,
        data_classification=reference_case.data_classification,
        verification_status=reference_case.verification_status,
        applicability=reference_case.applicability,
        uncertainty=reference_case.uncertainty,
        limitations=reference_case.limitations,
        verified_by_user_id=reference_case.verified_by_user_id,
        verified_at=(
            reference_case.verified_at.isoformat()
            if reference_case.verified_at is not None
            else None
        ),
        verification_note=reference_case.verification_note,
        created_at=reference_case.created_at.isoformat(),
        validation_warnings=literature_case_validation_warnings(
            reference_case.parameters,
            reference_case.doi,
            reference_case.source_url,
            reference_case.full_citation,
        ),
    )


def _scenario_read(scenario: ProcessScenario) -> ProcessScenarioRead:
    return ProcessScenarioRead(
        id=scenario.id,
        project_id=scenario.project_id,
        industry_code=scenario.industry_code,
        source_id=scenario.source_id,
        gas_stream_id=scenario.gas_stream_id,
        literature_case_id=scenario.literature_case_id,
        technology_code=scenario.technology_code,
        configuration_id=scenario.configuration_id,
        material_id=scenario.material_id,
        name=scenario.name,
        status=scenario.status,
        input_snapshot=scenario.input_snapshot,
        validation_report=scenario.validation_report,
        created_at=scenario.created_at.isoformat(),
        updated_at=scenario.updated_at.isoformat(),
    )


def _technology_snapshot(technology: CaptureTechnologyRegistry) -> dict[str, Any]:
    return {
        "code": technology.code,
        "name": technology.name,
        "description": technology.description,
        "is_builtin": technology.is_builtin,
    }


def _source_snapshot(source: ProcessSource | None) -> dict[str, Any] | None:
    if source is None:
        return None
    return {
        "id": str(source.id),
        "industry_code": source.industry_code,
        "name": source.name,
        "source_category": source.source_category,
        "location": source.location,
        "operator": source.operator,
        "metadata_values": source.metadata_values,
        "data_classification": source.data_classification,
        "verification_status": source.verification_status,
        "source_reference": source.source_reference,
    }


def _gas_stream_snapshot(stream: GasStream | None) -> dict[str, Any] | None:
    if stream is None:
        return None
    return {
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
        "dataset_lineage": (
            {
                "dataset_id": str(stream.source_dataset_id),
                "processed_dataset_id": str(stream.processed_dataset_id),
                "source_row_number": stream.source_row_number,
                "source_filename": stream.source_filename,
                "source_sha256": stream.source_sha256,
            }
            if stream.source_dataset_id is not None
            else None
        ),
    }


def _reference_case_snapshot(
    reference_case: LiteratureReferenceCase | None,
) -> dict[str, Any] | None:
    if reference_case is None:
        return None
    return {
        "id": str(reference_case.id),
        "name": reference_case.name,
        "industry_code": reference_case.industry_code,
        "source_id": str(reference_case.source_id) if reference_case.source_id else None,
        "doi": reference_case.doi,
        "source_url": reference_case.source_url,
        "full_citation": reference_case.full_citation,
        "parameters": reference_case.parameters,
        "experimental_conditions": reference_case.experimental_conditions,
        "data_classification": reference_case.data_classification,
        "verification_status": reference_case.verification_status,
        "applicability": reference_case.applicability,
        "uncertainty": reference_case.uncertainty,
        "limitations": reference_case.limitations,
    }


@router.get(
    "/industries",
    response_model=list[IndustryRead],
    dependencies=[Depends(get_current_user)],
)
def list_industries(
    session: Session = Depends(get_session),
) -> list[IndustryRegistry]:
    return list(
        session.scalars(
            select(IndustryRegistry).order_by(IndustryRegistry.display_order)
        )
    )


@router.post(
    "/projects/{project_id}/acquisition/import",
    response_model=AcquisitionTemplateImportRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def import_acquisition_template(
    project_id: UUID,
    payload: AcquisitionTemplateImport,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> AcquisitionTemplateImportRead:
    _owned_project(session, project_id, user.id)
    try:
        _header, rows = parse_acquisition_csv(payload.template_name, payload.csv_text)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)) from error

    imported_ids: list[UUID] = []
    if payload.template_name == "economic_inputs.csv":
        return AcquisitionTemplateImportRead(
            template_name=payload.template_name,
            validated_row_count=len(rows),
            imported_record_count=0,
            imported_record_ids=[],
            unimported_reason="Economic values lack an existing database model and are not imported without complete monetary provenance.",
        )

    if payload.template_name == "industrial_source_metadata.csv":
        for row in rows:
            industry_code = str(row.get("industry_code") or "").strip()
            if industry_code:
                _require_industry(session, industry_code)
            source = ProcessSource(
                project_id=project_id,
                owner_id=user.id,
                industry_code=industry_code,
                name=row["source_name"],
                source_category=row["source_category"],
                location=row.get("location") or None,
                operator=row.get("operator") or None,
                metadata_values=_acquisition_json(row.get("metadata_json")),
                data_classification="literature_data",
                verification_status="unverified",
                source_reference=row.get("source_reference") or None,
            )
            session.add(source)
            session.flush()
            imported_ids.append(str(source.id))

    elif payload.template_name == "capture_technologies.csv":
        for row in rows:
            name = str(row["technology_name"]).strip()
            slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")[:48]
            technology = CaptureTechnologyRegistry(
                code=f"custom-{slug or 'technology'}-{uuid4().hex[:12]}",
                name=name,
                description=row.get("description") or None,
                is_builtin=False,
                project_id=project_id,
                owner_id=user.id,
            )
            session.add(technology)
            session.flush()
            imported_ids.append(technology.code)

    elif payload.template_name == "process_configurations.csv":
        for row in rows:
            technology_name = str(row["technology_name"]).strip()
            technology = session.scalar(
                select(CaptureTechnologyRegistry).where(
                    CaptureTechnologyRegistry.name == technology_name
                )
            )
            if technology is None:
                slug = re.sub(r"[^a-z0-9]+", "-", technology_name.casefold()).strip("-")[:48]
                technology = CaptureTechnologyRegistry(
                    code=f"custom-{slug or 'technology'}-{uuid4().hex[:12]}",
                    name=technology_name,
                    description="Imported acquisition-template technology label.",
                    is_builtin=False,
                    project_id=project_id,
                    owner_id=user.id,
                )
                session.add(technology)
                session.flush()
            configuration = ProcessConfiguration(
                project_id=project_id,
                owner_id=user.id,
                technology_code=technology.code,
                name=row["configuration_name"],
                adsorber_type=row.get("adsorber_type") or None,
                cycle_metadata=_acquisition_json(row.get("adsorption_cycle_metadata_json")),
                operating_conditions={
                    **_acquisition_json(row.get("process_configuration_metadata_json")),
                    "desorption_cycle": _acquisition_json(row.get("desorption_cycle_metadata_json")),
                },
                data_classification="literature_data",
            )
            session.add(configuration)
            session.flush()
            imported_ids.append(str(configuration.id))

    else:
        for group_name, group_rows in literature_groups(payload.template_name, rows).items():
            parameters = [
                literature_parameter_from_row(payload.template_name, row)
                for row in group_rows
            ]
            first = group_rows[0]
            source_reference = (
                first.get("source_reference")
                or first.get("source_url")
                or None
            )
            source_doi = first.get("source_doi")
            if not source_doi and source_reference:
                if "doi.org/" in source_reference:
                    source_doi = "https://doi.org/" + source_reference.split("doi.org/", 1)[1]
            case = LiteratureReferenceCase(
                project_id=project_id,
                owner_id=user.id,
                industry_code="other_custom",
                source_id=None,
                name=f"{payload.template_name}: {group_name}"[:160],
                doi=source_doi,
                source_url=(
                    first.get("source_url")
                    or (source_reference if source_reference and "://" in source_reference else None)
                ),
                full_citation=first.get("full_citation"),
                parameters=parameters,
                experimental_conditions={
                    "template_name": payload.template_name,
                    "acquisition_verification_status": first.get("verification_status"),
                    "source_inspection": "Template row retains original-source location metadata; database status remains unverified until reviewer workflow.",
                },
                data_classification="literature_data",
                verification_status="unverified",
                applicability=first.get("applicability"),
                uncertainty=first.get("uncertainty"),
                limitations=[
                    value
                    for value in [first.get("limitations")]
                    if value
                ],
            )
            session.add(case)
            session.flush()
            imported_ids.append(str(case.id))

    session.commit()
    return AcquisitionTemplateImportRead(
        template_name=payload.template_name,
        validated_row_count=len(rows),
        imported_record_count=len(imported_ids),
        imported_record_ids=imported_ids,
        unimported_reason=None,
    )
@router.get(
    "/projects/{project_id}/technologies",
    response_model=list[CaptureTechnologyRead],
)
def list_technologies(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[CaptureTechnologyRegistry]:
    _owned_project(session, project_id, user.id)
    return list(
        session.scalars(
            select(CaptureTechnologyRegistry)
            .where(
                (CaptureTechnologyRegistry.is_builtin.is_(True))
                | (
                    (CaptureTechnologyRegistry.project_id == project_id)
                    & (CaptureTechnologyRegistry.owner_id == user.id)
                )
            )
            .order_by(CaptureTechnologyRegistry.name)
        )
    )


@router.post(
    "/projects/{project_id}/technologies",
    response_model=CaptureTechnologyRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_technology(
    project_id: UUID,
    payload: CaptureTechnologyCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> CaptureTechnologyRegistry:
    _owned_project(session, project_id, user.id)
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.casefold()).strip("-")[:48]
    technology = CaptureTechnologyRegistry(
        code=f"custom-{slug or 'technology'}-{uuid4().hex[:12]}",
        name=payload.name,
        description=payload.description,
        is_builtin=False,
        project_id=project_id,
        owner_id=user.id,
    )
    session.add(technology)
    session.commit()
    session.refresh(technology)
    return technology


@router.get(
    "/projects/{project_id}/sources",
    response_model=list[ProcessSourceRead],
)
def list_process_sources(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[ProcessSource]:
    _owned_project(session, project_id, user.id)
    return list(
        session.scalars(
            select(ProcessSource)
            .where(
                ProcessSource.project_id == project_id,
                ProcessSource.owner_id == user.id,
            )
            .order_by(ProcessSource.created_at.desc())
        )
    )


@router.post(
    "/projects/{project_id}/sources",
    response_model=ProcessSourceRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_process_source(
    project_id: UUID,
    payload: ProcessSourceCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProcessSourceRead:
    _owned_project(session, project_id, user.id)
    _require_industry(session, payload.industry_code)
    _reject_unreviewed_verified_status(payload.verification_status)
    source = ProcessSource(
        project_id=project_id,
        owner_id=user.id,
        **payload.model_dump(),
    )
    session.add(source)
    session.commit()
    session.refresh(source)
    return _source_read(source)


@router.get(
    "/projects/{project_id}/gas-streams",
    response_model=list[GasStreamRead],
)
def list_gas_streams(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[GasStreamRead]:
    _owned_project(session, project_id, user.id)
    streams = session.scalars(
        select(GasStream)
        .where(GasStream.project_id == project_id, GasStream.owner_id == user.id)
        .order_by(GasStream.created_at.desc())
    )
    return [_gas_stream_read(stream) for stream in streams]


def _validate_source_for_industry(
    session: Session,
    source_id: UUID | None,
    project_id: UUID,
    owner_id: UUID,
    industry_code: str,
) -> ProcessSource | None:
    if source_id is None:
        return None
    source = _owned_source(session, source_id, project_id, owner_id)
    if source.industry_code != industry_code:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The emission source and selected industry do not match.",
        )
    return source


def _persist_gas_stream(
    session: Session,
    payload: GasStreamCreate,
    project_id: UUID,
    owner_id: UUID,
    *,
    source_dataset: Dataset | None = None,
    processed_dataset: ProcessedDataset | None = None,
    source_row_number: int | None = None,
) -> GasStreamRead:
    _require_industry(session, payload.industry_code)
    _validate_source_for_industry(
        session, payload.source_id, project_id, owner_id, payload.industry_code
    )
    stream = GasStream(
        project_id=project_id,
        owner_id=owner_id,
        industry_code=payload.industry_code,
        source_id=payload.source_id,
        name=payload.name,
        composition_basis=payload.composition_basis,
        components=[item.model_dump() for item in payload.components],
        conditions=payload.conditions.model_dump(),
        data_classification=payload.data_classification,
        verification_status=payload.verification_status,
        source_reference=payload.source_reference,
        source_dataset_id=source_dataset.id if source_dataset is not None else None,
        processed_dataset_id=(
            processed_dataset.id if processed_dataset is not None else None
        ),
        source_row_number=source_row_number,
        source_filename=source_dataset.original_filename if source_dataset else None,
        source_sha256=source_dataset.content_sha256 if source_dataset else None,
    )
    session.add(stream)
    session.commit()
    session.refresh(stream)
    return _gas_stream_read(stream)


@router.post(
    "/projects/{project_id}/gas-streams",
    response_model=GasStreamRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_gas_stream(
    project_id: UUID,
    payload: GasStreamCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> GasStreamRead:
    _owned_project(session, project_id, user.id)
    _reject_unreviewed_verified_status(payload.verification_status)
    return _persist_gas_stream(
        session, payload, project_id, user.id
    )


@router.post(
    "/projects/{project_id}/gas-streams/from-dataset",
    response_model=GasStreamRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_gas_stream_from_dataset(
    project_id: UUID,
    payload: GasStreamFromDatasetRequest,
    request: Request,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> GasStreamRead:
    _owned_project(session, project_id, user.id)
    processed = session.scalar(
        select(ProcessedDataset).where(
            ProcessedDataset.id == payload.processed_dataset_id,
            ProcessedDataset.project_id == project_id,
            ProcessedDataset.owner_id == user.id,
        )
    )
    if processed is None:
        raise _not_found("Processed dataset")
    source_dataset = session.scalar(
        select(Dataset).where(
            Dataset.id == processed.dataset_id,
            Dataset.project_id == project_id,
            Dataset.owner_id == user.id,
        )
    )
    if source_dataset is None:
        raise _not_found("Uploaded dataset")

    explicitly_mapped_indexes = {
        item.get("source_column_index")
        for item in processed.column_mappings
        if isinstance(item, dict) and isinstance(item.get("source_column_index"), int)
    }
    mapping_by_index = {
        item["source_column_index"]: item
        for item in processed.column_mappings
        if isinstance(item, dict) and isinstance(item.get("source_column_index"), int)
    }
    requested_indexes = set(payload.component_columns.values()) | set(
        payload.condition_columns.values()
    )
    if not requested_indexes.issubset(explicitly_mapped_indexes):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Each selected source column must have an explicit processing mapping.",
        )

    try:
        row = read_processed_row(
            request.app.state.settings,
            processed.artifact_filename,
            processed.artifact_sha256,
            payload.source_row_number,
        )
    except ScientificPipelineError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The requested source row is not available in the selected version.",
        ) from error
    except DatasetStorageError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The processed dataset could not be verified.",
        ) from error

    values = row.get("values")
    if not isinstance(values, list):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The processed dataset row has an invalid structure.",
        )

    def read_raw_value(column_index: int) -> str | None:
        if column_index >= len(values):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A selected source column is outside the processed row.",
            )
        value = values[column_index]
        if isinstance(value, dict) and "formula" in value:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Formula cells cannot be used as process inputs.",
            )
        if value is None:
            return None
        return str(value)

    components: list[GasComponentInput] = []
    seen_codes: set[str] = set()
    for raw_code, column_index in payload.component_columns.items():
        normalized_code = raw_code.strip().casefold()
        if normalized_code in seen_codes:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Component mappings contain duplicate normalized names.",
            )
        seen_codes.add(normalized_code)
        raw_value = read_raw_value(column_index)
        column_mapping = mapping_by_index[column_index]
        unit = payload.component_units.get(raw_code) or column_mapping.get("unit")
        unit_source = (
            payload.component_unit_sources.get(raw_code)
            or column_mapping.get("unit_source")
        )
        components.append(
            GasComponentInput(
                component_code=normalized_code,
                value=raw_value,
                unit=unit,
                unit_source=unit_source,
                data_classification="user_input",
                verification_status="user_supplied" if raw_value is not None else "missing",
                source_reference=f"Uploaded dataset row {payload.source_row_number}",
            )
        )

    condition_values: dict[str, Any] = {
        "wet_dry_basis": payload.composition_basis
    }
    for key, column_index in payload.condition_columns.items():
        raw_value = read_raw_value(column_index)
        column_mapping = mapping_by_index[column_index]
        condition_values[key] = {
            "value": raw_value,
            "unit": payload.condition_units.get(key) or column_mapping.get("unit"),
            "unit_source": (
                payload.condition_unit_sources.get(key)
                or column_mapping.get("unit_source")
            ),
            "data_classification": "user_input",
            "verification_status": "user_supplied" if raw_value is not None else "missing",
            "source_reference": f"Uploaded dataset row {payload.source_row_number}",
        }
    try:
        conditions = GasStreamConditionsInput.model_validate(condition_values)
        gas_payload = GasStreamCreate(
            industry_code=payload.industry_code,
            source_id=payload.source_id,
            name=payload.name,
            composition_basis=payload.composition_basis,
            components=components,
            conditions=conditions,
            data_classification="user_input",
            verification_status="user_supplied",
            source_reference=payload.source_reference,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    return _persist_gas_stream(
        session,
        gas_payload,
        project_id,
        user.id,
        source_dataset=source_dataset,
        processed_dataset=processed,
        source_row_number=payload.source_row_number,
    )


@router.get(
    "/projects/{project_id}/reference-cases",
    response_model=list[LiteratureReferenceCaseRead],
)
def list_reference_cases(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[LiteratureReferenceCaseRead]:
    _owned_project(session, project_id, user.id)
    cases = session.scalars(
        select(LiteratureReferenceCase)
        .where(
            LiteratureReferenceCase.project_id == project_id,
            LiteratureReferenceCase.owner_id == user.id,
        )
        .order_by(LiteratureReferenceCase.created_at.desc())
    )
    return [_reference_case_read(reference_case) for reference_case in cases]


@router.post(
    "/projects/{project_id}/reference-cases",
    response_model=LiteratureReferenceCaseRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_reference_case(
    project_id: UUID,
    payload: LiteratureReferenceCaseCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> LiteratureReferenceCaseRead:
    _owned_project(session, project_id, user.id)
    _require_industry(session, payload.industry_code)
    if payload.data_classification != "literature_data":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Literature reference cases must retain Literature Data classification.",
        )
    _validate_source_for_industry(
        session, payload.source_id, project_id, user.id, payload.industry_code
    )
    if payload.verification_status != "unverified" or any(
        parameter.verification_status in _REQUIRED_REVIEW_STATUS
        or parameter.data_classification != "literature_data"
        for parameter in payload.parameters
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="New literature records retain Literature Data classification and start unverified; use the reviewer workflow to verify evidence.",
        )
    reference_case = LiteratureReferenceCase(
        project_id=project_id,
        owner_id=user.id,
        industry_code=payload.industry_code,
        source_id=payload.source_id,
        name=payload.name,
        doi=payload.doi,
        source_url=payload.source_url,
        full_citation=payload.full_citation,
        parameters=[parameter.model_dump() for parameter in payload.parameters],
        experimental_conditions=payload.experimental_conditions,
        data_classification=payload.data_classification,
        verification_status=payload.verification_status,
        applicability=payload.applicability,
        uncertainty=payload.uncertainty,
        limitations=payload.limitations,
        verified_by_user_id=None,
        verified_at=None,
    )
    session.add(reference_case)
    session.commit()
    session.refresh(reference_case)
    return _reference_case_read(reference_case)


@router.post(
    "/reference-cases/{case_id}/verification",
    response_model=LiteratureReferenceCaseRead,
    dependencies=[Depends(require_csrf)],
)
def verify_reference_parameter(
    case_id: UUID,
    payload: LiteratureVerificationRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> LiteratureReferenceCaseRead:
    if not user.is_scientific_reviewer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Scientific reviewer access is required.",
        )
    reference_case = session.scalar(
        select(LiteratureReferenceCase).where(
            LiteratureReferenceCase.id == case_id,
            LiteratureReferenceCase.owner_id == user.id,
        )
    )
    if reference_case is None:
        raise _not_found("Literature reference case")
    if payload.parameter_index >= len(reference_case.parameters):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected literature parameter does not exist.",
        )

    parameters = [dict(parameter) for parameter in reference_case.parameters]
    candidate = dict(parameters[payload.parameter_index])
    candidate["verification_status"] = payload.verification_status
    candidate["source_doi"] = candidate.get("source_doi") or reference_case.doi
    candidate["source_url"] = candidate.get("source_url") or reference_case.source_url
    candidate["full_citation"] = (
        candidate.get("full_citation") or reference_case.full_citation
    )
    candidate["experimental_conditions"] = (
        candidate.get("experimental_conditions")
        or reference_case.experimental_conditions
    )
    try:
        validated_parameter = LiteratureParameterInput.model_validate(candidate)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    parameters[payload.parameter_index] = validated_parameter.model_dump()

    statuses = [parameter.get("verification_status") for parameter in parameters]
    if statuses and all(item == "verified" for item in statuses):
        reference_case.verification_status = "verified"
    elif any(item in _REQUIRED_REVIEW_STATUS for item in statuses):
        reference_case.verification_status = "partially_verified"
    else:
        reference_case.verification_status = "unverified"
    reference_case.parameters = parameters
    reference_case.verification_note = payload.note
    if reference_case.verification_status in _REQUIRED_REVIEW_STATUS:
        reference_case.verified_by_user_id = user.id
        reference_case.verified_at = datetime.now(timezone.utc)
    else:
        reference_case.verified_by_user_id = None
        reference_case.verified_at = None
    session.commit()
    session.refresh(reference_case)
    return _reference_case_read(reference_case)


@router.get(
    "/projects/{project_id}/configurations",
    response_model=list[ProcessConfigurationRead],
)
def list_configurations(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[ProcessConfiguration]:
    _owned_project(session, project_id, user.id)
    return list(
        session.scalars(
            select(ProcessConfiguration)
            .where(
                ProcessConfiguration.project_id == project_id,
                ProcessConfiguration.owner_id == user.id,
            )
            .order_by(ProcessConfiguration.created_at.desc())
        )
    )


@router.post(
    "/projects/{project_id}/configurations",
    response_model=ProcessConfigurationRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_configuration(
    project_id: UUID,
    payload: ProcessConfigurationCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProcessConfiguration:
    _owned_project(session, project_id, user.id)
    technology = _technology(session, payload.technology_code, project_id, user.id)
    configuration = ProcessConfiguration(
        project_id=project_id,
        owner_id=user.id,
        technology_code=technology.code,
        name=payload.name,
        adsorber_type=payload.adsorber_type,
        cycle_metadata=payload.cycle_metadata,
        operating_conditions={
            key: value.model_dump()
            for key, value in payload.operating_conditions.items()
        },
        data_classification=payload.data_classification,
    )
    session.add(configuration)
    session.commit()
    session.refresh(configuration)
    return configuration


@router.get(
    "/projects/{project_id}/scenarios",
    response_model=list[ProcessScenarioRead],
)
def list_scenarios(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[ProcessScenarioRead]:
    _owned_project(session, project_id, user.id)
    scenarios = session.scalars(
        select(ProcessScenario)
        .where(
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        )
        .order_by(ProcessScenario.updated_at.desc())
    )
    return [_scenario_read(scenario) for scenario in scenarios]


@router.post(
    "/projects/{project_id}/scenarios",
    response_model=ProcessScenarioRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_scenario(
    project_id: UUID,
    payload: ProcessScenarioCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProcessScenarioRead:
    _owned_project(session, project_id, user.id)
    _require_industry(session, payload.industry_code)
    technology = _technology(session, payload.technology_code, project_id, user.id)

    source = _validate_source_for_industry(
        session, payload.source_id, project_id, user.id, payload.industry_code
    )
    gas_stream = (
        _owned_gas_stream(session, payload.gas_stream_id, project_id, user.id)
        if payload.gas_stream_id is not None
        else None
    )
    reference_case = (
        _owned_reference_case(session, payload.literature_case_id, project_id, user.id)
        if payload.literature_case_id is not None
        else None
    )
    if gas_stream is not None and gas_stream.industry_code != payload.industry_code:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The gas stream and selected industry do not match.",
        )
    if reference_case is not None and reference_case.industry_code != payload.industry_code:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The reference case and selected industry do not match.",
        )
    linked_source_id = (
        gas_stream.source_id if gas_stream is not None else
        reference_case.source_id if reference_case is not None else None
    )
    if source is None and linked_source_id is not None:
        source = _owned_source(session, linked_source_id, project_id, user.id)
    elif source is not None and linked_source_id is not None and source.id != linked_source_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected source does not match the selected gas stream or reference case.",
        )
    if source is not None and source.industry_code != payload.industry_code:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The emission source and selected industry do not match.",
        )

    configuration = (
        _owned_configuration(session, payload.configuration_id, project_id, user.id)
        if payload.configuration_id is not None
        else None
    )
    if configuration is not None and configuration.technology_code != technology.code:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The process configuration uses a different capture technology.",
        )
    material = (
        _owned_material(session, payload.material_id, project_id, user.id)
        if payload.material_id is not None
        else None
    )
    report = scenario_completeness_report(
        source_id=source.id if source else None,
        gas_stream=gas_stream,
        reference_case=reference_case,
        configuration_id=configuration.id if configuration else None,
        material_id=material.id if material else None,
        technology_code=technology.code,
    )
    snapshot = {
        "industry_code": payload.industry_code,
        "source": _source_snapshot(source),
        "gas_stream": _gas_stream_snapshot(gas_stream),
        "literature_reference_case": _reference_case_snapshot(reference_case),
        "capture_technology": _technology_snapshot(technology),
        "process_configuration": (
            {
                "id": str(configuration.id),
                "technology_code": configuration.technology_code,
                "name": configuration.name,
                "adsorber_type": configuration.adsorber_type,
                "cycle_metadata": configuration.cycle_metadata,
                "operating_conditions": configuration.operating_conditions,
                "data_classification": configuration.data_classification,
            }
            if configuration
            else None
        ),
        "material": (
            {
                "id": str(material.id),
                "name": material.name,
                "description": material.description,
                "properties": material.properties,
                "source_reference": material.source_reference,
                "source_dataset_id": (
                    str(material.source_dataset_id)
                    if material.source_dataset_id
                    else None
                ),
                "processed_dataset_id": (
                    str(material.processed_dataset_id)
                    if material.processed_dataset_id
                    else None
                ),
                "source_row_number": material.source_row_number,
                "source_filename": material.source_filename,
                "source_sha256": material.source_sha256,
            }
            if material
            else None
        ),
        "operating_overrides": {
            key: value.model_dump(mode="json")
            for key, value in payload.operating_overrides.items()
        },
        "notes": payload.notes,
    }
    scenario = ProcessScenario(
        project_id=project_id,
        owner_id=user.id,
        industry_code=payload.industry_code,
        source_id=source.id if source else None,
        gas_stream_id=gas_stream.id if gas_stream else None,
        literature_case_id=reference_case.id if reference_case else None,
        technology_code=technology.code,
        configuration_id=configuration.id if configuration else None,
        material_id=material.id if material else None,
        name=payload.name,
        status="draft",
        input_snapshot=snapshot,
        validation_report=report,
    )
    session.add(scenario)
    session.commit()
    session.refresh(scenario)
    return _scenario_read(scenario)


@router.get(
    "/projects/{project_id}/scenarios/{scenario_id}",
    response_model=ProcessScenarioRead,
)
def get_scenario(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProcessScenarioRead:
    _owned_project(session, project_id, user.id)
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        )
    )
    if scenario is None:
        raise _not_found("Scenario")
    return _scenario_read(scenario)


@router.patch(
    "/projects/{project_id}/scenarios/{scenario_id}",
    response_model=ProcessScenarioRead,
    dependencies=[Depends(require_csrf)],
)
def rename_scenario(
    project_id: UUID,
    scenario_id: UUID,
    payload: ProcessScenarioNameUpdate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProcessScenarioRead:
    _owned_project(session, project_id, user.id)
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        )
    )
    if scenario is None:
        raise _not_found("Scenario")
    scenario.name = payload.name
    if "notes" in payload.model_fields_set:
        snapshot = dict(scenario.input_snapshot)
        snapshot["notes"] = payload.notes
        scenario.input_snapshot = snapshot
    if "operating_overrides" in payload.model_fields_set and payload.operating_overrides is not None:
        snapshot = dict(scenario.input_snapshot)
        snapshot["operating_overrides"] = {
            key: value.model_dump(mode="json")
            for key, value in payload.operating_overrides.items()
        }
        scenario.input_snapshot = snapshot
    session.commit()
    session.refresh(scenario)
    return _scenario_read(scenario)


@router.post(
    "/projects/{project_id}/scenarios/{scenario_id}/duplicate",
    response_model=ProcessScenarioRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def duplicate_scenario(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ProcessScenarioRead:
    _owned_project(session, project_id, user.id)
    source = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        )
    )
    if source is None:
        raise _not_found("Scenario")
    snapshot = dict(source.input_snapshot)
    snapshot = {
        key: (dict(value) if isinstance(value, dict) else value)
        for key, value in snapshot.items()
    }
    duplicate = ProcessScenario(
        project_id=project_id,
        owner_id=user.id,
        industry_code=source.industry_code,
        source_id=source.source_id,
        gas_stream_id=source.gas_stream_id,
        literature_case_id=source.literature_case_id,
        technology_code=source.technology_code,
        configuration_id=source.configuration_id,
        material_id=source.material_id,
        name=f"{source.name} - Copy"[:160],
        status="draft",
        input_snapshot=snapshot,
        validation_report=dict(source.validation_report),
    )
    session.add(duplicate)
    session.commit()
    session.refresh(duplicate)
    return _scenario_read(duplicate)


@router.delete(
    "/projects/{project_id}/scenarios/{scenario_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def delete_scenario(
    project_id: UUID,
    scenario_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Response:
    _owned_project(session, project_id, user.id)
    scenario = session.scalar(
        select(ProcessScenario).where(
            ProcessScenario.id == scenario_id,
            ProcessScenario.project_id == project_id,
            ProcessScenario.owner_id == user.id,
        )
    )
    if scenario is None:
        raise _not_found("Scenario")
    existing_run = session.scalar(
        select(CalculationRun.id)
        .where(
            CalculationRun.project_id == project_id,
            CalculationRun.owner_id == user.id,
            CalculationRun.scenario_id == scenario_id,
        )
        .limit(1)
    )
    if existing_run is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This scenario has saved calculation runs and cannot be deleted.",
        )
    session.delete(scenario)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
