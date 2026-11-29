from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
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


class ScientificParameterRecord(Base):
    __tablename__ = "scientific_parameter_records"
    __table_args__ = (
        CheckConstraint(
            "value_type IN ('numeric', 'qualitative')",
            name="ck_scientific_parameter_value_type",
        ),
        CheckConstraint(
            "source_classification IN ('experimental_literature', "
            "'industrial_measurement', 'equipment_vendor_specification', "
            "'engineering_assumption', 'user_provided', 'calculated')",
            name="ck_scientific_parameter_source_classification",
        ),
        CheckConstraint(
            "verification_status IN ('missing', 'assumed', 'literature_derived', "
            "'measured', 'calculated', 'unverified', 'partially_verified', 'verified')",
            name="ck_scientific_parameter_verification_status",
        ),
        CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected', 'not_required')",
            name="ck_scientific_parameter_review_status",
        ),
        Index(
            "ix_scientific_parameters_project_owner_name",
            "project_id",
            "owner_id",
            "parameter_name",
        ),
        Index(
            "ix_scientific_parameters_project_status",
            "project_id",
            "verification_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    literature_reference_case_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("literature_reference_cases.id", ondelete="RESTRICT"),
        nullable=True,
    )
    calculation_run_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calculation_runs.id", ondelete="RESTRICT"),
        nullable=True,
    )
    parameter_name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_type: Mapped[str] = mapped_column(String(16), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    source_doi: Mapped[str | None] = mapped_column(String(500), nullable=True)
    document_identifier: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    source_location: Mapped[str | None] = mapped_column(String(500), nullable=True)
    acquisition_method: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False, default="unassessed")
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False)
    context: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class EngineeringDesignBasisVersion(Base):
    __tablename__ = "engineering_design_basis_versions"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "version",
            name="uq_design_basis_project_version",
        ),
        CheckConstraint("version >= 1", name="ck_design_basis_version_positive"),
        Index(
            "ix_design_basis_project_owner_version",
            "project_id",
            "owner_id",
            "version",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    sections: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    missing_required_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
