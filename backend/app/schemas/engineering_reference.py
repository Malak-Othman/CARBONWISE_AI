from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class EngineeringReferenceWorkbookRead(BaseModel):
    source_filename: str
    workbook_sha256: str
    reference_domain: str
    worksheet_names: list[str]
    worksheet_count: int
    record_count: int


class EngineeringReferenceRecordRead(BaseModel):
    id: UUID
    source_filename: str
    workbook_sha256: str
    reference_domain: str
    worksheet_name: str
    source_row_number: int
    column_names: list[str | None]
    raw_values: list[Any]
    is_current: bool
    review_status: str
    created_at: datetime


class EngineeringReferenceRecordPage(BaseModel):
    items: list[EngineeringReferenceRecordRead]
    total: int
    offset: int
    limit: int
