from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from backend.app.db.base import Base


class TechnologyScreeningRun(Base):
    __tablename__ = "technology_screening_runs"
    __table_args__ = (
        CheckConstraint(
            "length(basis_revision) = 64",
            name="ck_technology_screening_basis_revision",
        ),
        CheckConstraint(
            "length(input_hash) = 64",
            name="ck_technology_screening_input_hash",
        ),
        CheckConstraint(
            "status IN ('ready', 'partial')",
            name="ck_technology_screening_status",
        ),
        UniqueConstraint(
            "project_id",
            "owner_id",
            "input_hash",
            name="uq_technology_screening_project_input",
        ),
        Index(
            "ix_technology_screening_project_created",
            "project_id",
            "owner_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    scenario_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("process_scenarios.id", ondelete="RESTRICT"),
        nullable=True,
    )
    basis_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stale_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
