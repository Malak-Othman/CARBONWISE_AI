from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from backend.app.db.base import Base


class EngineeringReferenceRecord(Base):
    __tablename__ = "engineering_reference_records"
    __table_args__ = (
        CheckConstraint(
            "source_row_number >= 2",
            name="ck_eng_ref_source_row",
        ),
        CheckConstraint(
            "length(workbook_sha256) = 64",
            name="ck_eng_ref_workbook_hash",
        ),
        UniqueConstraint(
            "source_filename",
            "workbook_sha256",
            "worksheet_name",
            "source_row_number",
            name="uq_eng_ref_source_sheet_row",
        ),
        Index(
            "ix_eng_ref_domain_current",
            "reference_domain",
            "is_current",
        ),
        Index(
            "ix_eng_ref_filename_current",
            "source_filename",
            "is_current",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    workbook_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reference_domain: Mapped[str] = mapped_column(String(40), nullable=False)
    worksheet_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    column_names: Mapped[list[str | None]] = mapped_column(JSON, nullable=False)
    raw_values: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    search_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    review_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unreviewed"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
