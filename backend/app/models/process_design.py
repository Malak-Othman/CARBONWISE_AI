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
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from backend.app.db.base import Base


class IndustryRegistry(Base):
    __tablename__ = "industry_registry"
    __table_args__ = (
        UniqueConstraint("name", name="uq_industry_registry_name"),
    )

    code: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    display_order: Mapped[int] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CaptureTechnologyRegistry(Base):
    __tablename__ = "capture_technology_registry"
    __table_args__ = (
        CheckConstraint(
            "(is_builtin = true AND project_id IS NULL AND owner_id IS NULL) OR "
            "(is_builtin = false AND project_id IS NOT NULL AND owner_id IS NOT NULL)",
            name="ck_capture_technology_scope",
        ),
        Index(
            "ix_capture_technology_project_owner",
            "project_id",
            "owner_id",
        ),
    )

    code: Mapped[str] = mapped_column(String(96), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    project_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=True
    )
    owner_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class ProcessSource(Base):
    __tablename__ = "process_sources"
    __table_args__ = (
        CheckConstraint("length(trim(name)) BETWEEN 1 AND 160", name="ck_process_sources_name"),
        Index(
            "ix_process_sources_project_owner_industry",
            "project_id",
            "owner_id",
            "industry_code",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    industry_code: Mapped[str] = mapped_column(
        String(48), ForeignKey("industry_registry.code", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_category: Mapped[str] = mapped_column(String(96), nullable=False)
    location: Mapped[str | None] = mapped_column(String(240), nullable=True)
    operator: Mapped[str | None] = mapped_column(String(240), nullable=True)
    metadata_values: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    data_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class GasStream(Base):
    __tablename__ = "gas_streams"
    __table_args__ = (
        CheckConstraint("length(trim(name)) BETWEEN 1 AND 160", name="ck_gas_streams_name"),
        CheckConstraint(
            "composition_basis IN ('wet', 'dry', 'unknown')",
            name="ck_gas_streams_composition_basis",
        ),
        CheckConstraint(
            "source_row_number IS NULL OR source_row_number >= 2",
            name="ck_gas_streams_source_row",
        ),
        CheckConstraint(
            "source_sha256 IS NULL OR length(source_sha256) = 64",
            name="ck_gas_streams_source_sha256",
        ),
        Index(
            "ix_gas_streams_project_owner_industry",
            "project_id",
            "owner_id",
            "industry_code",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    industry_code: Mapped[str] = mapped_column(
        String(48), ForeignKey("industry_registry.code", ondelete="RESTRICT"), nullable=False
    )
    source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("process_sources.id", ondelete="RESTRICT"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    composition_basis: Mapped[str] = mapped_column(String(16), nullable=False)
    components: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    conditions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    data_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    source_dataset_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("datasets.id", ondelete="RESTRICT"), nullable=True
    )
    processed_dataset_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processed_datasets.id", ondelete="RESTRICT"),
        nullable=True,
    )
    source_row_number: Mapped[int | None] = mapped_column(nullable=True)
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class LiteratureReferenceCase(Base):
    __tablename__ = "literature_reference_cases"
    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 160",
            name="ck_literature_reference_cases_name",
        ),
        CheckConstraint(
            "verification_status IN ('verified', 'partially_verified', 'unverified', "
            "'missing', 'user_supplied', 'scenario_assumption', 'not_applicable')",
            name="ck_literature_reference_cases_status",
        ),
        Index(
            "ix_literature_reference_cases_project_owner_industry",
            "project_id",
            "owner_id",
            "industry_code",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    industry_code: Mapped[str] = mapped_column(
        String(48), ForeignKey("industry_registry.code", ondelete="RESTRICT"), nullable=False
    )
    source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("process_sources.id", ondelete="RESTRICT"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    doi: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    full_citation: Mapped[str | None] = mapped_column(Text, nullable=True)
    parameters: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    experimental_conditions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    data_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    applicability: Mapped[str | None] = mapped_column(Text, nullable=True)
    uncertainty: Mapped[str | None] = mapped_column(Text, nullable=True)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class ProcessConfiguration(Base):
    __tablename__ = "process_configurations"
    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 160",
            name="ck_process_configurations_name",
        ),
        Index(
            "ix_process_configurations_project_owner_technology",
            "project_id",
            "owner_id",
            "technology_code",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    technology_code: Mapped[str] = mapped_column(
        String(96),
        ForeignKey("capture_technology_registry.code", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    adsorber_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cycle_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    operating_conditions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    data_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class ProcessScenario(Base):
    __tablename__ = "process_scenarios"
    __table_args__ = (
        CheckConstraint("length(trim(name)) BETWEEN 1 AND 160", name="ck_process_scenarios_name"),
        CheckConstraint(
            "status = 'draft'",
            name="ck_process_scenarios_status",
        ),
        CheckConstraint(
            "gas_stream_id IS NULL OR literature_case_id IS NULL",
            name="ck_process_scenarios_input_source",
        ),
        Index(
            "ix_process_scenarios_project_owner_updated",
            "project_id",
            "owner_id",
            "updated_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    industry_code: Mapped[str] = mapped_column(
        String(48), ForeignKey("industry_registry.code", ondelete="RESTRICT"), nullable=False
    )
    source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("process_sources.id", ondelete="RESTRICT"), nullable=True
    )
    gas_stream_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("gas_streams.id", ondelete="RESTRICT"), nullable=True
    )
    literature_case_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("literature_reference_cases.id", ondelete="RESTRICT"),
        nullable=True,
    )
    technology_code: Mapped[str] = mapped_column(
        String(96),
        ForeignKey("capture_technology_registry.code", ondelete="RESTRICT"),
        nullable=False,
    )
    configuration_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("process_configurations.id", ondelete="RESTRICT"),
        nullable=True,
    )
    material_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_records.id", ondelete="RESTRICT"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    validation_report: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class CCUSProcessSynthesisRun(Base):
    __tablename__ = "ccus_process_synthesis_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ready','completed_with_warnings','blocked','stale','failed')",
            name="ck_ccus_process_synthesis_status",
        ),
        Index(
            "ix_ccus_process_synthesis_project_scenario",
            "project_id",
            "owner_id",
            "scenario_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    scenario_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("process_scenarios.id", ondelete="RESTRICT"), nullable=False)
    engineering_model_run_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    engineering_basis_version: Mapped[str] = mapped_column(String(64), nullable=False)
    basis_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    unit_operations: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    streams: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    equipment: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    balance_status: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    missing_inputs: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stale_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class CCUSPilotRun(Base):
    __tablename__ = "ccus_pilot_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ready','completed_with_warnings','blocked','failed')",
            name="ck_ccus_pilot_status",
        ),
        Index(
            "ix_ccus_pilot_project_scenario",
            "project_id",
            "owner_id",
            "scenario_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    scenario_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("process_scenarios.id", ondelete="RESTRICT"), nullable=False)
    engineering_model_run_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    basis_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    results: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    assumptions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    missing_inputs: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class CCUSWorkflowRun(Base):
    __tablename__ = "ccus_workflow_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','running','completed','completed_with_warnings','blocked','failed')",
            name="ck_ccus_workflow_status",
        ),
        Index(
            "ix_ccus_workflow_project_scenario",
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
    engineering_basis_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    basis_revision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    stages: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    blocking_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
