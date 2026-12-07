from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from backend.app.db.base import Base


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (
        CheckConstraint(
            "file_format IN ('csv', 'xlsx', 'json')",
            name="ck_datasets_file_format",
        ),
        CheckConstraint(
            "file_size > 0",
            name="ck_datasets_file_size",
        ),
        CheckConstraint(
            "row_count >= 0 AND column_count > 0",
            name="ck_datasets_dimensions",
        ),
        CheckConstraint(
            "validation_status IN ('structurally_valid', 'needs_review')",
            name="ck_datasets_validation_status",
        ),
        CheckConstraint(
            "length(content_sha256) = 64",
            name="ck_datasets_sha256_length",
        ),
        Index("ix_datasets_project_owner_uploaded", "project_id", "owner_id", "uploaded_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_filename: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    file_format: Mapped[str] = mapped_column(String(8), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    column_count: Mapped[int] = mapped_column(Integer, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(24), nullable=False)
    structure: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
