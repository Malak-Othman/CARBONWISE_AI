from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from backend.app.db.base import Base


class ModelRegistryEntry(Base):
    __tablename__ = "model_registry"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_review', 'approved', 'rejected', 'retired')",
            name="ck_model_registry_status",
        ),
        CheckConstraint(
            "artifact_sha256 IS NULL OR length(artifact_sha256) = 64",
            name="ck_model_registry_artifact_sha256",
        ),
        CheckConstraint(
            "status != 'approved' OR (approved_at IS NOT NULL AND approved_by_user_id IS NOT NULL)",
            name="ck_model_registry_approval_fields",
        ),
        UniqueConstraint("name", "version", name="uq_model_registry_name_version"),
        Index("ix_model_registry_status_created", "status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_review")
    framework: Mapped[str | None] = mapped_column(String(80), nullable=True)
    artifact_format: Mapped[str | None] = mapped_column(String(80), nullable=True)
    artifact_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    feature_schema: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    target_definition: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    training_configuration: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    validation_configuration: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    reproducibility_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    evaluation_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    applicability_domain: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    uncertainty_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    approved_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    approval_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('unreviewed', 'approved', 'rejected')",
            name="ck_model_evaluations_review_status",
        ),
        Index("ix_model_evaluations_model_created", "model_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    model_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("model_registry.id", ondelete="RESTRICT"), nullable=False
    )
    cohort_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    validation_configuration: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    reproducibility_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="unreviewed")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ModelComparison(Base):
    __tablename__ = "model_comparisons"
    __table_args__ = (
        CheckConstraint("length(trim(name)) BETWEEN 1 AND 120", name="ck_model_comparisons_name"),
        Index("ix_model_comparisons_created", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    evaluation_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    comparison_configuration: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    results: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
