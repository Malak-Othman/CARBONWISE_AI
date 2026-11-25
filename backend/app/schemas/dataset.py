from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

PreviewValue = str | int | float | bool | None


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    original_filename: str
    file_format: Literal["csv", "xlsx"]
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


class DatasetPreview(BaseModel):
    dataset_id: UUID
    row_count: int
    column_count: int
    duplicate_row_count: int
    columns: list[DatasetColumnPreview]
    preview_rows: list[list[PreviewValue]]
    warnings: list[str]
    sheet_name: str | None = None
