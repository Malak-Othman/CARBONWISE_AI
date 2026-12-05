from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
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


class MaterialEvidenceSource(Base):
    __tablename__ = "material_evidence_sources"
    __table_args__ = (
        CheckConstraint(
            "source_file_sha256 IS NULL OR length(source_file_sha256) = 64",
            name="ck_material_evidence_source_file_hash",
        ),
        UniqueConstraint("identity_key", name="uq_material_evidence_source_identity"),
        Index("ix_material_evidence_source_doi", "normalized_doi"),
        Index("ix_material_evidence_source_url", "normalized_url"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    identity_key: Mapped[str] = mapped_column(String(800), nullable=False)
    source_title: Mapped[str] = mapped_column(String(500), nullable=False)
    authors: Mapped[str | None] = mapped_column(Text, nullable=True)
    organization: Mapped[str | None] = mapped_column(String(500), nullable=True)
    publication_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    version: Mapped[str | None] = mapped_column(String(160), nullable=True)
    doi: Mapped[str | None] = mapped_column(String(500), nullable=True)
    normalized_doi: Mapped[str | None] = mapped_column(String(500), nullable=True)
    url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    normalized_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    stable_identifier: Mapped[str | None] = mapped_column(String(500), nullable=True)
    publisher: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), nullable=False)
    document_access_status: Mapped[str] = mapped_column(String(40), nullable=False)
    license_metadata: Mapped[str | None] = mapped_column(String(500), nullable=True)
    retrieval_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_file_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_values: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MaterialSelectionAssessment(Base):
    __tablename__ = "material_selection_assessments"
    __table_args__ = (
        CheckConstraint("length(input_hash) = 64", name="ck_material_selection_input_hash"),
        CheckConstraint("length(basis_revision) = 64", name="ck_material_selection_basis_revision"),
        UniqueConstraint("project_id", "owner_id", "scenario_id", "input_hash", name="uq_material_selection_input"),
        Index("ix_material_selection_scenario_created", "project_id", "owner_id", "scenario_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    scenario_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("process_scenarios.id", ondelete="RESTRICT"), nullable=False)
    basis_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    reference_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    model_id: Mapped[str | None] = mapped_column(String(96), nullable=True)
    technology_id: Mapped[str] = mapped_column(String(96), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    selected_material_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("material_records.id", ondelete="SET NULL"), nullable=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stale_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class MaterialEvidenceReviewEvent(Base):
    __tablename__ = "material_evidence_review_events"
    __table_args__ = (
        CheckConstraint(
            "action IN ('ACCEPTED','REJECTED','SUPERSEDED')",
            name="ck_material_evidence_review_action",
        ),
        Index("ix_material_evidence_review_evidence_created", "evidence_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    evidence_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_property_evidence.id", ondelete="CASCADE"),
        nullable=False,
    )
    reviewer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    checklist: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
