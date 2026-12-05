import hashlib
import re
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.api.auth import require_csrf
from backend.app.api.deps import get_current_user
from backend.app.core.config import Settings
from backend.app.db.session import get_session
from backend.app.models.dataset import Dataset
from backend.app.models.pipeline import MaterialRecord, MaterialRecordVersion
from backend.app.models.process_design import (
    CaptureTechnologyRegistry,
    GasStream,
    IndustryRegistry,
    ProcessConfiguration,
    ProcessScenario,
    ProcessSource,
)
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.schemas.dataset import (
    DatasetPreview,
    DatasetRead,
    EngineeringWorkbookImportPreview,
    EngineeringWorkbookImportRequest,
    EngineeringWorkbookImportResult,
)
from backend.app.services.datasets import (
    MAX_DATASET_UPLOAD_BYTES,
    DatasetContentError,
    DatasetStorageError,
    inspect_csv,
    inspect_xlsx,
    restore_staged_dataset_file,
    stage_dataset_file_deletion,
    store_dataset_file,
)
from backend.app.services.engineering_data_extraction import (
    EngineeringDataExtractionError,
    interpret_engineering_data,
)
from backend.app.services.process_design import scenario_completeness_report
from backend.app.services.scientific_pipeline import (
    DatasetStorageError as ScientificDatasetStorageError,
    ScientificPipelineError,
    read_original_dataset,
)
from backend.app.services.workbook_import import (
    WorkbookImportError,
    imported_workbook_snapshot,
    inspect_engineering_workbook,
)

router = APIRouter(tags=["datasets"])
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


def get_owned_project(session: Session, project_id: UUID, owner_id: UUID) -> Project:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    return project


def get_owned_dataset(session: Session, dataset_id: UUID, owner_id: UUID) -> Dataset:
    dataset = session.scalar(
        select(Dataset)
        .join(Project, Project.id == Dataset.project_id)
        .where(
            Dataset.id == dataset_id,
            Dataset.owner_id == owner_id,
            Project.owner_id == owner_id,
        )
    )
    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found.",
        )
    return dataset


def _safe_original_filename(filename: str | None) -> str:
    if not filename or _CONTROL_CHARACTERS.search(filename):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A valid filename is required.",
        )
    basename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if basename in {"", ".", ".."} or len(basename) > 255:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The filename is invalid or too long.",
        )
    return basename


def _raise_storage_error(error: OSError | DatasetStorageError) -> None:
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Dataset storage could not be safely accessed.",
    ) from error


@router.post(
    "/projects/{project_id}/datasets",
    response_model=DatasetRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def upload_dataset(
    project_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Dataset:
    project = get_owned_project(session, project_id, user.id)
    original_filename = _safe_original_filename(file.filename)
    file_format = Path(original_filename).suffix.lower().lstrip(".")
    if file_format not in {"csv", "xlsx"}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only CSV and XLSX files are supported.",
        )

    content = await file.read(MAX_DATASET_UPLOAD_BYTES + 1)
    await file.close()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The dataset file is empty.",
        )
    if len(content) > MAX_DATASET_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="The dataset file exceeds the 50 MiB upload limit.",
        )

    try:
        structure = inspect_csv(content) if file_format == "csv" else inspect_xlsx(content)
    except DatasetContentError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error
    content_sha256 = hashlib.sha256(content).hexdigest()
    try:
        interpretation = interpret_engineering_data(
            content,
            original_filename,
            file_format,
            content_sha256,
        )
    except EngineeringDataExtractionError as error:
        interpretation = {
            "status": "failed",
            "file_name": original_filename,
            "content_sha256": content_sha256,
            "worksheet_names": [
                worksheet["sheet_name"]
                for worksheet in structure.get("worksheets", [])
            ],
            "worksheets": [],
            "parameters": [],
            "stream_candidates": [],
            "contradictions": [],
            "unmapped_count": 0,
            "attention_count": 0,
            "excluded_research_row_count": 0,
            "missing_required_inputs": [],
            "warnings": [str(error)],
        }
    structure["engineering_interpretation"] = interpretation

    settings: Settings = request.app.state.settings
    try:
        storage_filename, stored_path = store_dataset_file(settings, file_format, content)
    except (OSError, DatasetStorageError) as error:
        _raise_storage_error(error)

    dataset = Dataset(
        project_id=project.id,
        owner_id=user.id,
        original_filename=original_filename,
        storage_filename=storage_filename,
        file_format=file_format,
        file_size=len(content),
        content_sha256=content_sha256,
        row_count=structure["row_count"],
        column_count=structure["column_count"],
        validation_status="needs_review" if structure["warnings"] else "structurally_valid",
        structure=deepcopy(structure),
    )
    session.add(dataset)
    try:
        session.flush()
        _persist_complete_stream_candidates(
            session=session,
            project_id=project.id,
            owner_id=user.id,
            dataset=dataset,
            interpretation=interpretation,
        )
        dataset.structure = deepcopy(structure)
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        try:
            stored_path.unlink()
        except OSError as cleanup_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Dataset metadata could not be saved and the uploaded file could not be removed.",
            ) from cleanup_error
        raise
    session.refresh(dataset)
    return dataset


def _persist_complete_stream_candidates(
    *,
    session: Session,
    project_id: UUID,
    owner_id: UUID,
    dataset: Dataset,
    interpretation: dict,
) -> None:
    for candidate in interpretation.get("stream_candidates", []):
        if candidate.get("status") != "ready_for_project_record":
            continue
        if len(str(candidate.get("name") or "")) > 160:
            candidate["status"] = "review_required"
            candidate["reasons"].append("The stream name exceeds the project record limit.")
            continue
        industry_code = candidate.get("industry_code")
        if not industry_code or session.get(IndustryRegistry, industry_code) is None:
            candidate["status"] = "review_required"
            candidate["reasons"].append(
                "The explicitly stated industry is not available in the active industry registry."
            )
            continue

        existing = session.scalar(
            select(GasStream).where(
                GasStream.project_id == project_id,
                GasStream.owner_id == owner_id,
                GasStream.source_sha256 == dataset.content_sha256,
                GasStream.name == candidate["name"],
            )
        )
        if existing is not None:
            candidate["status"] = "existing_project_record"
            candidate["project_record_id"] = str(existing.id)
            candidate["reasons"].append(
                "A matching project stream already exists; its values were not overwritten."
            )
            continue

        components = []
        for component in candidate.get("components", []):
            source = component.get("source") or {}
            source_reference = (
                f"{dataset.original_filename} / {source.get('worksheet')}!{source.get('cell')}"
            )
            components.append({
                "component_code": component["component_code"],
                "value": str(component["value"]),
                "unit": component["unit"],
                "unit_source": f"Stated in {source.get('worksheet')}!{source.get('cell')}.",
                "data_classification": "user_input",
                "verification_status": "user_supplied",
                "source_reference": source_reference,
            })

        conditions = {"wet_dry_basis": candidate.get("composition_basis", "unknown")}
        for flow in candidate.get("flow", []):
            source = flow.get("source") or {}
            conditions["gas_flow_rate"] = {
                "value": str(flow["value"]),
                "unit": flow["unit"],
                "unit_source": f"Stated in {source.get('worksheet')}!{source.get('cell')}.",
                "basis": candidate.get("composition_basis"),
                "data_classification": "user_input",
                "verification_status": "user_supplied",
                "source_reference": (
                    f"{dataset.original_filename} / {source.get('worksheet')}!{source.get('cell')}"
                ),
            }
            break
        condition_keys = {
            "gas_temperature": "operating_temperature",
            "gas_pressure": "total_pressure",
            "flow_reference_temperature": "flow_reference_temperature",
            "flow_reference_pressure": "flow_reference_pressure",
            "relative_humidity": "humidity",
        }
        for condition in candidate.get("conditions", []):
            key = condition_keys.get(condition.get("parameter"))
            if not key or condition.get("value") is None or not condition.get("unit"):
                continue
            source = condition.get("source") or {}
            conditions[key] = {
                "value": str(condition["value"]),
                "unit": condition["unit"],
                "unit_source": f"Stated in {source.get('worksheet')}!{source.get('cell')}.",
                "data_classification": "user_input",
                "verification_status": "user_supplied",
                "source_reference": (
                    f"{dataset.original_filename} / {source.get('worksheet')}!{source.get('cell')}"
                ),
            }

        flow_source = (candidate["flow"][0].get("source") or {})
        stream = GasStream(
            project_id=project_id,
            owner_id=owner_id,
            industry_code=industry_code,
            source_id=None,
            name=candidate["name"],
            composition_basis=candidate["composition_basis"],
            components=components,
            conditions=conditions,
            data_classification="user_input",
            verification_status="user_supplied",
            source_reference=(
                f"Automatically extracted from {dataset.original_filename}; "
                "source cells are recorded per component and condition."
            ),
            source_dataset_id=dataset.id,
            processed_dataset_id=None,
            source_row_number=flow_source.get("row"),
            source_filename=dataset.original_filename,
            source_sha256=dataset.content_sha256,
        )
        session.add(stream)
        session.flush()
        candidate["project_record_id"] = str(stream.id)
        candidate["project_record_created"] = True


@router.get(
    "/projects/{project_id}/datasets",
    response_model=list[DatasetRead],
)
def list_project_datasets(
    project_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[Dataset]:
    get_owned_project(session, project_id, user.id)
    return list(
        session.scalars(
            select(Dataset)
            .where(Dataset.project_id == project_id, Dataset.owner_id == user.id)
            .order_by(Dataset.uploaded_at.desc(), Dataset.id)
        )
    )


@router.get("/datasets/{dataset_id}", response_model=DatasetRead)
def read_dataset(
    dataset_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> Dataset:
    return get_owned_dataset(session, dataset_id, user.id)


@router.get("/datasets/{dataset_id}/preview", response_model=DatasetPreview)
def preview_dataset(
    dataset_id: UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> DatasetPreview:
    dataset = get_owned_dataset(session, dataset_id, user.id)
    return DatasetPreview.model_validate(
        {
            "dataset_id": dataset.id,
            **dataset.structure,
        }
    )


def _import_preview(
    request: Request,
    dataset: Dataset,
) -> dict:
    if dataset.file_format != "xlsx":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Engineering workbook import supports XLSX files only.",
        )
    try:
        content = read_original_dataset(request.app.state.settings, dataset)
        return inspect_engineering_workbook(
            content,
            dataset.original_filename,
            str(dataset.id),
            dataset.content_sha256,
        )
    except ScientificDatasetStorageError as error:
        _raise_storage_error(error)
    except (ScientificPipelineError, WorkbookImportError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error


@router.get(
    "/datasets/{dataset_id}/engineering-import-preview",
    response_model=EngineeringWorkbookImportPreview,
)
def preview_engineering_import(
    dataset_id: UUID,
    request: Request,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> EngineeringWorkbookImportPreview:
    dataset = get_owned_dataset(session, dataset_id, user.id)
    return EngineeringWorkbookImportPreview.model_validate(_import_preview(request, dataset))


def _field_value(preview: dict, sheet: str, label: str) -> dict | None:
    for worksheet in preview["worksheets"]:
        if worksheet["module"] != sheet:
            continue
        for field in worksheet["fields"]:
            if field["input_label"].casefold() == label.casefold():
                return field
    return None


def _source_reference(filename: str, field: dict | None) -> str:
    if field is None:
        return f"Imported from {filename}; source worksheet and row are unavailable."
    if field.get("item_code"):
        worksheet = field.get("worksheet_name")
        provenance = (
            f"{filename}; item {field['item_code']}; row {field.get('row_number')}; "
            f"column {field.get('source_column')}"
        )
        if worksheet:
            provenance = (
                f"{filename} / {worksheet}; item {field['item_code']}; "
                f"row {field.get('row_number')}; column {field.get('source_column')}"
            )
        if field.get("source_reference"):
            provenance += f"; source: {field['source_reference']}"
        return provenance
    return f"Imported from {filename}; source worksheet and row are recorded in the scenario snapshot."


def _field_classification(field: dict | None) -> tuple[str, str]:
    if field and field.get("item_code"):
        classification = str(field.get("data_classification") or "unverified_benchmark")
        verification = str(field.get("verification_status") or "unverified")
        return classification, verification
    note = str(field.get("data_status") or "").casefold() if field else ""
    if "assum" in note or "illustrative" in note:
        return "engineering_assumption", "scenario_assumption"
    return "user_input", "user_supplied"


def _measurement(field: dict | None, filename: str) -> dict:
    value = (
        field.get("mapped_value")
        if field and field.get("mapped_value") is not None
        else field.get("value") if field else None
    )
    unit = field.get("unit") if field else None
    classification, verification = _field_classification(field)
    if field and field.get("item_code") and field.get("source_basis"):
        basis = str(field["source_basis"])[:120]
    else:
        basis = None
    return {
        "value": None if value is None or value == "" else str(value),
        "unit": str(unit) if unit is not None and str(unit).strip() else None,
        "unit_source": "Unit stated in uploaded workbook." if unit is not None and str(unit).strip() else None,
        "basis": basis,
        "data_classification": classification,
        "verification_status": verification if value is not None and value != "" else "missing",
        "source_reference": _source_reference(filename, field),
    }


def _item_field(preview: dict, item_code: str) -> dict | None:
    for worksheet in preview["worksheets"]:
        for field in worksheet["fields"]:
            if field.get("item_code") == item_code:
                return field
    return None


def _project_measurement(project_inputs: dict, group: str, key: str) -> dict | None:
    values = project_inputs.get(group)
    measurement = values.get(key) if isinstance(values, dict) else None
    return measurement if isinstance(measurement, dict) else None


def _benchmark_measurement(
    field: dict | None,
    filename: str,
    *,
    value: object | None = None,
    unit: str | None = None,
) -> dict:
    classification, verification = _field_classification(field)
    raw_value = field.get("mapped_value") if field else None
    if raw_value is None and field:
        raw_value = field.get("value")
    selected_value = raw_value if value is None else value
    source_reference = _source_reference(filename, field)
    return {
        "value": None if selected_value is None else str(selected_value),
        "unit": unit or (str(field["unit"]) if field and field.get("unit") else None),
        "unit_source": "Unit stated in uploaded workbook." if field and field.get("unit") else None,
        "basis": str(field.get("source_basis"))[:120] if field and field.get("source_basis") else None,
        "data_classification": classification,
        "verification_status": verification if selected_value is not None else "missing",
        "source_reference": source_reference,
    }


def _item_records(imported: dict, module_key: str) -> list[dict]:
    module_names = {
        "technology_adsorbent": "Technology & Adsorbent",
        "equipment_design": "Equipment Design",
        "plant_flue_gas": "Plant & Flue Gas",
        "economic_analysis": "Economic Analysis",
        "energy_analysis": "Energy Analysis",
    }
    module_name = module_names.get(module_key)
    if module_name is None:
        return []
    return [
        field
        for worksheet in imported["worksheet_values"]
        if worksheet["module"] == module_name
        for field in worksheet["fields"]
        if field.get("item_code")
    ]


def _apply_numbered_workbook_import(
    *,
    project_id: UUID,
    dataset: Dataset,
    preview: dict,
    imported: dict,
    session: Session,
    user: User,
) -> EngineeringWorkbookImportResult:
    filename = dataset.original_filename
    industry_field = _item_field(preview, "3.1")
    if not industry_field or "cement" not in str(industry_field.get("value", "")).casefold():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The numbered workbook does not identify a cement plant; no records were created.",
        )
    technology_code = "amine-impregnated-solid-adsorbents"
    technology = session.get(CaptureTechnologyRegistry, technology_code)
    if technology is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The built-in solid-adsorbent technology is unavailable; no records were created.",
        )

    project_inputs = imported["project_inputs"]
    plant_inputs = project_inputs.get("plant", {})
    annual_production = _project_measurement(
        project_inputs, "plant", "annual_clinker_production"
    )
    inlet_co2 = _project_measurement(project_inputs, "plant", "co2_inlet_mass_flow")
    annual_co2 = _project_measurement(project_inputs, "plant", "annual_co2_emissions")
    annual_hours = _project_measurement(project_inputs, "plant", "annual_operating_hours")
    if not all((annual_production, inlet_co2, annual_co2, annual_hours)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Required plant production, operating-hours, and CO2-flow inputs are incomplete; no records were created.",
        )

    source_metadata = {
        "annual_cement_production": _benchmark_measurement(
            _item_field(preview, "3.2b"), filename
        ),
        "annual_operating_hours": _benchmark_measurement(
            _item_field(preview, "3.2b"),
            filename,
            value=annual_hours["value"],
            unit="h/yr",
        ),
        "co2_inlet_mass_flow": _benchmark_measurement(
            _item_field(preview, "3.4a"), filename
        ),
        "annual_co2_emissions": _benchmark_measurement(
            _item_field(preview, "3.4b"), filename
        ),
        "workbook_items": _item_records(imported, "plant_flue_gas"),
    }
    source = ProcessSource(
        project_id=project_id,
        owner_id=user.id,
        industry_code="cement",
        name="Cement kiln and precalciner stack",
        source_category="industrial_flue_gas",
        location=None,
        operator=None,
        metadata_values=source_metadata,
        data_classification="unverified_benchmark",
        verification_status="unverified",
        source_reference=(
            f"Uploaded workbook {filename}; source worksheet, row, column, basis, "
            "and reference are retained per imported field."
        ),
    )
    session.add(source)
    session.flush()

    composition = project_inputs.get("gas_composition", {})
    component_codes = {
        "co2_wet": "co2",
        "n2_wet": "n2",
        "o2_wet": "o2",
        "h2o_wet": "h2o",
    }
    components = []
    for key, code in component_codes.items():
        measurement = composition.get(key)
        field = _item_field(
            preview,
            {"co2_wet": "3.5a", "n2_wet": "3.5b", "o2_wet": "3.5c", "h2o_wet": "3.5d"}[key],
        )
        if not isinstance(measurement, dict) or measurement.get("value") is None:
            continue
        components.append({
            "component_code": code,
            "value": str(measurement["value"]),
            "unit": str(measurement.get("unit") or "vol%"),
            "unit_source": "Unit stated in uploaded workbook.",
            "data_classification": measurement.get("classification", "unverified_benchmark"),
            "verification_status": measurement.get("verification_status", "unverified"),
            "source_reference": _source_reference(filename, field),
        })

    flow_field = _item_field(preview, "3.6a")
    flow = _benchmark_measurement(flow_field, filename)
    normal_basis = str(flow_field.get("source_basis") or "") if flow_field else ""
    normal_temperature = re.search(r"at\s*(-?[\d.]+)\s*°?C", normal_basis, re.IGNORECASE)
    normal_pressure = re.search(r"([\d.]+)\s*bar", normal_basis, re.IGNORECASE)
    flow_reference_temperature = (
        _benchmark_measurement(
            flow_field,
            filename,
            value=normal_temperature.group(1),
            unit="°C",
        )
        if normal_temperature
        else _measurement(None, filename)
    )
    flow_reference_pressure = (
        _benchmark_measurement(
            flow_field,
            filename,
            value=normal_pressure.group(1),
            unit="bar(a)",
        )
        if normal_pressure
        else _measurement(None, filename)
    )
    stream = GasStream(
        project_id=project_id,
        owner_id=user.id,
        industry_code="cement",
        source_id=source.id,
        name="Imported cement flue gas (wet basis)",
        composition_basis="wet",
        components=components,
        conditions={
            "gas_flow_rate": flow,
            "flow_reference_temperature": flow_reference_temperature,
            "flow_reference_pressure": flow_reference_pressure,
            "operating_temperature": _measurement(None, filename),
            "total_pressure": _measurement(None, filename),
            "co2_partial_pressure": _measurement(None, filename),
            "humidity": _measurement(None, filename),
            "wet_dry_basis": "wet",
        },
        data_classification="unverified_benchmark",
        verification_status="unverified",
        source_reference=(
            f"Uploaded workbook {filename}; wet-basis composition is retained as stated. "
            "The 0.5 vol% closure gap and stack/bed pressure distinction are not filled."
        ),
        source_dataset_id=dataset.id,
        processed_dataset_id=None,
        source_row_number=None,
        source_filename=filename,
        source_sha256=dataset.content_sha256,
    )
    session.add(stream)
    session.flush()

    material_name = "BPEI-impregnated SBA-15"
    material_properties = []
    for item in _item_records(imported, "technology_adsorbent"):
        material_properties.append({
            "item_code": item.get("source", {}).get("item_code"),
            "label": item["label"],
            "value": item["value"],
            "mapped_value": item.get("mapped_value"),
            "unit": item["unit"],
            "basis": item.get("source_basis"),
            "source_reference": item.get("source_reference"),
            "provenance": item.get("source"),
            "classification": item["classification"],
            "verification_status": item.get("verification_status"),
            "status": item["status"],
        })
    material = MaterialRecord(
        project_id=project_id,
        owner_id=user.id,
        name=material_name,
        description=(
            "Workbook-reported BPEI on SBA-15; original values, units, and references "
            "are retained and not independently verified."
        ),
        properties=material_properties,
        source_reference=f"Uploaded workbook {filename}.",
        source_dataset_id=dataset.id,
        processed_dataset_id=None,
        source_row_number=None,
        source_filename=filename,
        source_sha256=dataset.content_sha256,
        mapping_approved_by_id=None,
        mapping_approved_at=None,
        version=1,
    )
    session.add(material)
    session.flush()
    session.add(MaterialRecordVersion(
        material_id=material.id,
        version=1,
        snapshot={
            "name": material.name,
            "description": material.description,
            "properties": material.properties,
            "source_reference": material.source_reference,
            "source_dataset_id": str(dataset.id),
            "processed_dataset_id": None,
            "source_row_number": None,
            "source_filename": filename,
            "source_sha256": dataset.content_sha256,
            "mapping_approved_at": None,
            "version": 1,
        },
        changed_by_user_id=user.id,
    ))

    configuration_field = _item_field(preview, "4.1")
    beds_field = _item_field(preview, "4.2b")
    bed_count_match = re.search(r"([\d,]+)\s+active vessels", str(beds_field.get("value") or ""), re.IGNORECASE) if beds_field else None
    configuration = ProcessConfiguration(
        project_id=project_id,
        owner_id=user.id,
        technology_code=technology_code,
        name=str(configuration_field.get("value") if configuration_field else "TVSA configuration"),
        adsorber_type="Fixed-bed vessel",
        cycle_metadata={
            "number_of_beds": int(bed_count_match.group(1).replace(",", "")) if bed_count_match else None,
            "workbook_items": _item_records(imported, "equipment_design"),
            "source_dataset_id": str(dataset.id),
            "source_sha256": dataset.content_sha256,
        },
        operating_conditions={
            "operating_hours_per_year": _benchmark_measurement(
                _item_field(preview, "3.2b"),
                filename,
                value=annual_hours["value"],
                unit="h/yr",
            ),
        },
        data_classification="unverified_benchmark",
    )
    session.add(configuration)
    session.flush()

    capture_field = _item_field(preview, "3.9a")
    capture_target = Decimal(str(capture_field.get("mapped_value"))) if capture_field else None
    if capture_target is None or capture_target < 0 or capture_target > 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A valid workbook capture target is unavailable; no scenarios were created.",
        )
    fraction_text = format(capture_target.normalize(), "f")
    scenario_import = deepcopy(imported)
    scenario_import["phase3_defaults"]["carbon"]["capture_fraction"] = float(
        capture_target / Decimal("100")
    )
    snapshot = _scenario_snapshot(
        source,
        stream,
        technology,
        configuration,
        material,
        scenario_import,
        capture_field,
        fraction_text,
    )
    report = scenario_completeness_report(
        source_id=source.id,
        gas_stream=stream,
        reference_case=None,
        configuration_id=configuration.id,
        material_id=material.id,
        technology_code=technology_code,
    )
    scenario = ProcessScenario(
        project_id=project_id,
        owner_id=user.id,
        industry_code="cement",
        source_id=source.id,
        gas_stream_id=stream.id,
        literature_case_id=None,
        technology_code=technology_code,
        configuration_id=configuration.id,
        material_id=material.id,
        name=snapshot["scenario_context"]["scenario_name"],
        status="draft",
        input_snapshot=snapshot,
        validation_report=report,
    )
    session.add(scenario)
    try:
        session.commit()
        for record in (source, stream, configuration, material, scenario):
            session.refresh(record)
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The workbook import conflicted with current project data; no records were saved.",
        ) from error
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The workbook could not be imported; no records were saved.",
        ) from error

    return EngineeringWorkbookImportResult(
        dataset_id=dataset.id,
        source_id=source.id,
        gas_stream_id=stream.id,
        configuration_id=configuration.id,
        material_id=material.id,
        scenarios=[{"id": scenario.id, "name": scenario.name}],
        calculation_notes=imported["calculation_notes"],
    )


def _scenario_snapshot(
    source: ProcessSource,
    stream: GasStream,
    technology: CaptureTechnologyRegistry,
    configuration: ProcessConfiguration,
    material: MaterialRecord,
    imported: dict,
    capture_target: dict,
    capture_fraction: str,
) -> dict:
    scenario_name = f"Workbook capture target ({capture_fraction}%)"
    return {
        "industry_code": "cement",
        "scenario_context": {
            "project_id": str(source.project_id),
            "scenario_name": scenario_name,
            "dataset_id": str(imported["dataset_id"]),
        },
        "source": {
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
        },
        "gas_stream": {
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
            "dataset_lineage": {
                "dataset_id": str(stream.source_dataset_id),
                "source_filename": stream.source_filename,
                "source_sha256": stream.source_sha256,
            },
        },
        "literature_reference_case": None,
        "capture_technology": {
            "code": technology.code,
            "name": technology.name,
            "description": technology.description,
            "is_builtin": technology.is_builtin,
        },
        "process_configuration": {
            "id": str(configuration.id),
            "technology_code": configuration.technology_code,
            "name": configuration.name,
            "adsorber_type": configuration.adsorber_type,
            "cycle_metadata": configuration.cycle_metadata,
            "operating_conditions": configuration.operating_conditions,
            "data_classification": configuration.data_classification,
        },
        "material": {
            "id": str(material.id),
            "name": material.name,
            "description": material.description,
            "properties": material.properties,
            "source_reference": material.source_reference,
            "source_dataset_id": str(material.source_dataset_id),
            "source_filename": material.source_filename,
            "source_sha256": material.source_sha256,
        },
        "operating_overrides": {
            "co2_capture_fraction": {
                **_measurement(capture_target, material.source_filename or "workbook"),
                "value": capture_fraction,
                "unit": "%",
            }
        },
        "notes": f"Imported from {imported['workbook_name']}; workbook assumptions remain unverified.",
        "imported_workbook_inputs": imported,
    }


@router.post(
    "/projects/{project_id}/datasets/{dataset_id}/engineering-import",
    response_model=EngineeringWorkbookImportResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def apply_engineering_import(
    project_id: UUID,
    dataset_id: UUID,
    payload: EngineeringWorkbookImportRequest,
    request: Request,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> EngineeringWorkbookImportResult:
    project = get_owned_project(session, project_id, user.id)
    dataset = get_owned_dataset(session, dataset_id, user.id)
    if dataset.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    if dataset.content_sha256 != payload.expected_content_sha256:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The uploaded workbook changed after preview; refresh the preview before importing.",
        )
    preview = _import_preview(request, dataset)
    imported = imported_workbook_snapshot(preview)

    existing = list(
        session.scalars(
            select(ProcessScenario).where(
                ProcessScenario.project_id == project_id,
                ProcessScenario.owner_id == user.id,
            )
        )
    )
    prior = [
        scenario for scenario in existing
        if scenario.input_snapshot.get("imported_workbook_inputs", {}).get("content_sha256")
        == dataset.content_sha256
    ]
    if prior:
        scenarios = sorted(prior, key=lambda item: item.name)
        first = scenarios[0]
        if first.source_id and first.gas_stream_id and first.configuration_id and first.material_id:
            return EngineeringWorkbookImportResult(
                dataset_id=dataset.id,
                source_id=first.source_id,
                gas_stream_id=first.gas_stream_id,
                configuration_id=first.configuration_id,
                material_id=first.material_id,
                scenarios=[{"id": item.id, "name": item.name} for item in scenarios],
                already_imported=True,
                calculation_notes=imported["calculation_notes"],
            )

    if imported.get("project_inputs", {}).get("plant"):
        return _apply_numbered_workbook_import(
            project_id=project_id,
            dataset=dataset,
            preview=preview,
            imported=imported,
            session=session,
            user=user,
        )

    industry_field = _field_value(preview, "Plant & Flue Gas", "Industry")
    if not industry_field or str(industry_field.get("value", "")).strip().casefold() != "cement":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="This workbook's industry cannot be mapped confidently to an existing CARBONWISE industry.",
        )
    technology_field = _field_value(preview, "Technology & Adsorbent", "Capture technology")
    technology_value = str(technology_field.get("value", "")).strip().casefold() if technology_field else ""
    if technology_value not in {"solid adsorption", "solid adsorbent adsorption"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The workbook capture technology is not an available built-in CARBONWISE technology.",
        )
    technology_code = "amine-impregnated-solid-adsorbents"
    technology = session.get(CaptureTechnologyRegistry, technology_code)
    if technology is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The selected built-in capture technology is unavailable in this database.",
        )
    scenario_fields = [
        field
        for worksheet in preview["worksheets"]
        if worksheet["module"] == "Scenario Comparison"
        for field in worksheet["fields"]
        if field["status"] == "mapped"
        and field["target_field"] == "process_scenarios.operating_overrides.co2_capture_fraction"
    ]
    if not scenario_fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No valid scenario capture targets were found; no records were created.",
        )

    filename = dataset.original_filename
    source = ProcessSource(
        project_id=project_id,
        owner_id=user.id,
        industry_code="cement",
        name="Cement flue gas",
        source_category="industrial_flue_gas",
        location=None,
        operator=None,
        metadata_values={
            "annual_cement_production": _measurement(
                _field_value(preview, "Plant & Flue Gas", "Annual cement production"), filename
            ),
        },
        data_classification="engineering_assumption",
        verification_status="scenario_assumption",
        source_reference=f"Uploaded workbook {filename}; user-provided values and assumptions are not literature-verified.",
    )
    session.add(source)
    session.flush()

    component_labels = {
        "co2": "CO2 concentration",
        "n2": "N2 concentration",
        "o2": "O2 concentration",
        "so2": "SO2 concentration",
        "nox": "NOx concentration",
    }
    components = []
    for code, label in component_labels.items():
        field = _field_value(preview, "Plant & Flue Gas", label)
        classification, verification = _field_classification(field)
        value = field.get("value") if field else None
        unit = field.get("unit") if field else None
        components.append({
            "component_code": code,
            "value": None if value is None or value == "" else str(value),
            "unit": str(unit) if unit is not None else None,
            "unit_source": "Unit stated in uploaded workbook." if unit is not None else None,
            "data_classification": classification,
            "verification_status": verification if value is not None and value != "" else "missing",
            "source_reference": _source_reference(filename, field),
        })
    basis_field = _field_value(preview, "Plant & Flue Gas", "Gas basis")
    basis_text = str(basis_field.get("value", "")).strip().casefold() if basis_field else ""
    composition_basis = "dry" if basis_text == "dry" else "wet" if basis_text == "wet" else "unknown"
    stream = GasStream(
        project_id=project_id,
        owner_id=user.id,
        industry_code="cement",
        source_id=source.id,
        name="Imported cement flue gas",
        composition_basis=composition_basis,
        components=components,
        conditions={
            "gas_flow_rate": _measurement(
                _field_value(preview, "Plant & Flue Gas", "Flue gas flow rate"), filename
            ),
            "flow_reference_temperature": _measurement(None, filename),
            "flow_reference_pressure": _measurement(None, filename),
            "operating_temperature": _measurement(
                _field_value(preview, "Plant & Flue Gas", "Gas temperature"), filename
            ),
            "total_pressure": _measurement(
                _field_value(preview, "Plant & Flue Gas", "Gas pressure"), filename
            ),
            "co2_partial_pressure": _measurement(None, filename),
            "humidity": _measurement(None, filename),
            "wet_dry_basis": composition_basis,
        },
        data_classification="engineering_assumption",
        verification_status="scenario_assumption",
        source_reference=f"Uploaded workbook {filename}; composition is retained on its stated volume basis.",
        source_dataset_id=dataset.id,
        processed_dataset_id=None,
        source_row_number=None,
        source_filename=filename,
        source_sha256=dataset.content_sha256,
    )
    session.add(stream)
    session.flush()

    material_name_field = _field_value(preview, "Technology & Adsorbent", "Adsorbent")
    material_name = str(material_name_field.get("value", "")).strip() if material_name_field else ""
    if not material_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The workbook does not provide a usable adsorbent name; no records were created.",
        )
    material_labels = (
        "Amine type",
        "Support",
        "Working capacity",
        "Adsorbent bulk density",
        "Particle diameter",
        "Bed void fraction",
    )
    material_properties = []
    for label in material_labels:
        field = _field_value(preview, "Technology & Adsorbent", label)
        if field is None or field.get("value") is None:
            continue
        classification, _ = _field_classification(field)
        value = field["value"]
        material_properties.append({
            "label": label,
            "value": str(value),
            "is_quantitative": isinstance(value, (int, float)) and not isinstance(value, bool),
            "unit": str(field["unit"]) if field.get("unit") is not None else None,
            "unit_source": "Unit stated in uploaded workbook." if field.get("unit") is not None else None,
            "classification": classification,
            "provenance": f"{filename}; {field.get('data_status') or 'status not provided'}",
        })
    material = MaterialRecord(
        project_id=project_id,
        owner_id=user.id,
        name=material_name,
        description="Workbook-imported material; properties retain their stated units and are not literature-verified.",
        properties=material_properties,
        material_family="adsorbent",
        supported_technologies=["tsa", "adsorption"],
        source_reference=f"Uploaded workbook {filename}.",
        source_dataset_id=dataset.id,
        processed_dataset_id=None,
        source_row_number=None,
        source_filename=filename,
        source_sha256=dataset.content_sha256,
        mapping_approved_by_id=None,
        mapping_approved_at=None,
        version=1,
    )
    session.add(material)
    session.flush()
    session.add(MaterialRecordVersion(
        material_id=material.id,
        version=1,
        snapshot={
            "name": material.name,
            "description": material.description,
            "properties": material.properties,
            "material_family": material.material_family,
            "supported_technologies": material.supported_technologies,
            "source_reference": material.source_reference,
            "source_dataset_id": str(dataset.id),
            "processed_dataset_id": None,
            "source_row_number": None,
            "source_filename": filename,
            "source_sha256": dataset.content_sha256,
            "mapping_approved_at": None,
            "version": 1,
        },
        changed_by_user_id=user.id,
    ))

    config_conditions = {}
    for key, label in (
        ("adsorption_temperature", "Adsorption temperature"),
        ("adsorption_pressure", "Adsorption pressure"),
        ("desorption_temperature", "Desorption temperature"),
        ("desorption_pressure", "Desorption pressure"),
        ("operating_hours_per_year", "Operating hours"),
    ):
        source_module = "Plant & Flue Gas" if key == "operating_hours_per_year" else "Technology & Adsorbent"
        config_conditions[key] = _measurement(
            _field_value(preview, source_module, label), filename
        )
    number_beds_field = _field_value(preview, "Technology & Adsorbent", "Number of beds")
    equipment_count = _field_value(preview, "Equipment Design", "Number of adsorbers")
    configuration_name_field = _field_value(preview, "Technology & Adsorbent", "Process configuration")
    adsorber_type_field = _field_value(preview, "Equipment Design", "Adsorber type")
    configuration = ProcessConfiguration(
        project_id=project_id,
        owner_id=user.id,
        technology_code=technology_code,
        name=str(configuration_name_field.get("value", "Imported configuration")) if configuration_name_field else "Imported configuration",
        adsorber_type=str(adsorber_type_field.get("value")) if adsorber_type_field and adsorber_type_field.get("value") is not None else None,
        cycle_metadata={
            "number_of_beds": number_beds_field.get("value") if number_beds_field else None,
            "number_of_adsorbers": equipment_count.get("value") if equipment_count else None,
            "imported_workbook": filename,
        },
        operating_conditions=config_conditions,
        data_classification="engineering_assumption",
    )
    session.add(configuration)
    session.flush()

    scenarios: list[ProcessScenario] = []
    for field in scenario_fields:
        target = Decimal(str(field["value"]))
        if target < 0 or target > 100:
            continue
        name = field["input_label"].strip() or f"Capture target {target}%"
        fraction_text = format(target.normalize(), "f")
        scenario_import = deepcopy(imported)
        scenario_import["phase3_defaults"]["carbon"] = {
            "capture_fraction": float(target / Decimal("100")),
        }
        snapshot = _scenario_snapshot(
            source,
            stream,
            technology,
            configuration,
            material,
            scenario_import,
            field,
            fraction_text,
        )
        report = scenario_completeness_report(
            source_id=source.id,
            gas_stream=stream,
            reference_case=None,
            configuration_id=configuration.id,
            material_id=material.id,
            technology_code=technology_code,
        )
        scenarios.append(ProcessScenario(
            project_id=project_id,
            owner_id=user.id,
            industry_code="cement",
            source_id=source.id,
            gas_stream_id=stream.id,
            literature_case_id=None,
            technology_code=technology_code,
            configuration_id=configuration.id,
            material_id=material.id,
            name=name,
            status="draft",
            input_snapshot=snapshot,
            validation_report=report,
        ))
    if not scenarios:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No valid scenario targets were available; no scenario records were created.",
        )

    session.add_all(scenarios)
    try:
        session.commit()
        for record in (source, stream, configuration, material, *scenarios):
            session.refresh(record)
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The workbook import conflicted with current project data; no records were saved.",
        ) from error
    except SQLAlchemyError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The workbook could not be imported; no records were saved.",
        ) from error

    return EngineeringWorkbookImportResult(
        dataset_id=dataset.id,
        source_id=source.id,
        gas_stream_id=stream.id,
        configuration_id=configuration.id,
        material_id=material.id,
        scenarios=[{"id": item.id, "name": item.name} for item in scenarios],
        calculation_notes=imported["calculation_notes"],
    )


@router.delete(
    "/datasets/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def delete_dataset(
    dataset_id: UUID,
    request: Request,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> None:
    dataset = get_owned_dataset(session, dataset_id, user.id)
    settings: Settings = request.app.state.settings
    try:
        staged_path = stage_dataset_file_deletion(settings, dataset.storage_filename)
    except (OSError, DatasetStorageError) as error:
        _raise_storage_error(error)

    storage_filename = dataset.storage_filename
    session.delete(dataset)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        try:
            restore_staged_dataset_file(settings, storage_filename, staged_path)
        except (OSError, DatasetStorageError) as restore_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Dataset deletion failed and the stored file could not be restored.",
            ) from restore_error
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This dataset has processed versions or material records that preserve its "
                "lineage and cannot be deleted."
            ),
        ) from error
    except SQLAlchemyError:
        session.rollback()
        try:
            restore_staged_dataset_file(settings, storage_filename, staged_path)
        except (OSError, DatasetStorageError) as restore_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Dataset deletion failed and the stored file could not be restored.",
            ) from restore_error
        raise

    try:
        staged_path.unlink()
    except OSError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Dataset metadata was deleted, but stored file cleanup failed.",
        ) from error
