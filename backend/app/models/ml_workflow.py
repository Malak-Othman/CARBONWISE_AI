from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from backend.app.db.base import Base


class MLDatasetApproval(Base):
    __tablename__ = "ml_dataset_approvals"
    __table_args__ = (
        CheckConstraint("status IN ('not_requested', 'pending_review', 'approved', 'rejected')", name="ck_ml_dataset_approval_status"),
        CheckConstraint("length(dataset_sha256) = 64", name="ck_ml_dataset_approval_sha256"),
        UniqueConstraint("project_id", "dataset_identifier", "dataset_sha256", name="uq_ml_dataset_approval"),
        Index("ix_ml_dataset_approval_project_status", "project_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    dataset_identifier: Mapped[str] = mapped_column(String(160), nullable=False)
    dataset_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_review")
    target_definition: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    feature_manifest: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_verification: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    unresolved_evidence: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class MLTrainingRun(Base):
    __tablename__ = "ml_training_runs"
    __table_args__ = (
        CheckConstraint("status IN ('blocked', 'completed', 'failed')", name="ck_ml_training_run_status"),
        CheckConstraint("length(dataset_sha256) = 64", name="ck_ml_training_dataset_sha256"),
        CheckConstraint("length(cohort_fingerprint) = 64", name="ck_ml_training_cohort_sha256"),
        CheckConstraint("length(input_hash) = 64", name="ck_ml_training_input_sha256"),
        Index("ix_ml_training_project_owner_created", "project_id", "owner_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    dataset_identifier: Mapped[str] = mapped_column(String(160), nullable=False)
    dataset_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    approval_gate: Mapped[str] = mapped_column(String(500), nullable=False)
    cohort_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    feature_manifest: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    configuration: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    fold_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    summary_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    baseline_comparison: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    explainability: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    applicability_domain: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    reproducibility: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
