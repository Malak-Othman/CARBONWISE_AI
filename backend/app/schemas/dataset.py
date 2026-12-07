from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

PreviewValue = str | int | float | bool | None


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    original_filename: str
    file_format: Literal["csv", "xlsx", "json"]
    file_size: int
    uploaded_at: datetime
    row_count: int
    column_count: int
    validation_status: Literal["structurally_valid", "needs_review"]
    content_sha256: str


class DatasetColumnPreview(BaseModel):
    name: str
    detected_type: str
    missing_count: int


class DatasetWorksheetPreview(BaseModel):
    sheet_name: str
    row_count: int
    column_count: int
    duplicate_row_count: int
    columns: list[DatasetColumnPreview]
    preview_rows: list[list[PreviewValue]]
    warnings: list[str]


class DatasetPreview(BaseModel):
    dataset_id: UUID
    row_count: int
    column_count: int
    duplicate_row_count: int
    columns: list[DatasetColumnPreview]
    preview_rows: list[list[PreviewValue]]
    warnings: list[str]
    sheet_name: str | None = None
    worksheets: list[DatasetWorksheetPreview] = Field(default_factory=list)
    engineering_interpretation: dict[str, Any] | None = None


class EngineeringWorkbookImportField(BaseModel):
    row_number: int
    input_label: str
    value: Any
    mapped_value: Any | None = None
    unit: Any | None = None
    data_status: str | None = None
    item_code: str | None = None
    source_column: str | None = None
    source_column_index: int | None = None
    source_basis: Any | None = None
    source_reference: Any | None = None
    data_classification: str = "unverified_benchmark"
    verification_status: str = "unverified"
    module: str
    target_field: str | None = None
    status: Literal["mapped", "unmapped", "missing", "invalid"]
    issue: str | None = None
    calculation_compatibility: str
    conversion_note: str | None = None


class EngineeringWorkbookImportWorksheet(BaseModel):
    sheet_name: str
    module: str
    module_key: str
    row_count: int
    field_count: int
    fields: list[EngineeringWorkbookImportField]


class EngineeringWorkbookImportPreview(BaseModel):
    dataset_id: UUID
    workbook_name: str
    content_sha256: str
    worksheet_count: int
    worksheets_read: int
    recognized_field_count: int
    unmapped_field_count: int
    missing_value_count: int
    invalid_value_count: int
    worksheets: list[EngineeringWorkbookImportWorksheet]
    warnings: list[str]
    calculation_notes: list[str]


class EngineeringWorkbookImportRequest(BaseModel):
    expected_content_sha256: str = Field(min_length=64, max_length=64)


class EngineeringWorkbookImportScenario(BaseModel):
    id: UUID
    name: str


class EngineeringWorkbookImportResult(BaseModel):
    dataset_id: UUID
    source_id: UUID
    gas_stream_id: UUID
    configuration_id: UUID
    material_id: UUID
    scenarios: list[EngineeringWorkbookImportScenario]
    already_imported: bool = False
    calculation_notes: list[str]
