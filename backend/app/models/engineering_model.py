from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from backend.app.db.base import Base


class EngineeringModelRun(Base):
    __tablename__ = "engineering_model_runs"
    __table_args__ = (
        CheckConstraint(
            "length(basis_revision) = 64",
            name="ck_engineering_model_run_basis_revision",
        ),
        CheckConstraint(
            "length(input_hash) = 64",
            name="ck_engineering_model_run_input_hash",
        ),
        CheckConstraint(
            "status IN ('ready','preliminary','blocked','unsupported','out_of_domain','invalid_inputs','balance_failed')",
            name="ck_engineering_model_run_status",
        ),
        Index(
            "ix_engineering_model_runs_project_scenario",
            "project_id",
            "owner_id",
            "scenario_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    scenario_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("process_scenarios.id", ondelete="RESTRICT"), nullable=True)
    engineering_basis_version: Mapped[str] = mapped_column(String(64), nullable=False)
    basis_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    model_id: Mapped[str] = mapped_column(String(96), nullable=False)
    model_version: Mapped[str] = mapped_column(String(96), nullable=False)
    technology_id: Mapped[str] = mapped_column(String(96), nullable=False)
    material_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    input_values: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    input_units: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    input_source_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    assumptions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    output_values: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    output_units: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    balance_errors: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    missing_inputs: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    evidence_references: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stale_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    execution_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
