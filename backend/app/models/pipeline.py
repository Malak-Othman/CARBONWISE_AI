from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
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


class ProcessedDataset(Base):
    __tablename__ = "processed_datasets"
    __table_args__ = (
        CheckConstraint("version > 0", name="ck_processed_datasets_version"),
        CheckConstraint(
            "status IN ('completed', 'completed_with_warnings')",
            name="ck_processed_datasets_status",
        ),
        CheckConstraint(
            "length(source_sha256) = 64 AND length(artifact_sha256) = 64",
            name="ck_processed_datasets_hashes",
        ),
        UniqueConstraint("dataset_id", "version", name="uq_processed_dataset_version"),
        UniqueConstraint("artifact_filename", name="uq_processed_dataset_artifact"),
        Index(
            "ix_processed_datasets_project_owner_created",
            "project_id",
            "owner_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    dataset_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("datasets.id", ondelete="RESTRICT"), nullable=False
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    pipeline_version: Mapped[str] = mapped_column(String(32), nullable=False)
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_filename: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    column_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    column_mappings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DatasetValidationReport(Base):
    __tablename__ = "dataset_validation_reports"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    processed_dataset_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processed_datasets.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    report: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ProcessingStep(Base):
    __tablename__ = "processing_steps"
    __table_args__ = (
        UniqueConstraint(
            "processed_dataset_id",
            "sequence",
            name="uq_processing_step_sequence",
        ),
        CheckConstraint("sequence > 0", name="ck_processing_steps_sequence"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    processed_dataset_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processed_datasets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    operation: Mapped[str] = mapped_column(String(80), nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    output_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MaterialRecord(Base):
    __tablename__ = "material_records"
    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 160",
            name="ck_material_records_name_length",
        ),
        CheckConstraint("version > 0", name="ck_material_records_version"),
        CheckConstraint(
            "source_row_number IS NULL OR source_row_number >= 2",
            name="ck_material_records_source_row",
        ),
        Index(
            "ix_material_records_project_owner_updated",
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
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    properties: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    material_family: Mapped[str] = mapped_column(String(48), nullable=False, default="unclassified")
    supported_technologies: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    source_reference: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_dataset_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("datasets.id", ondelete="RESTRICT"), nullable=True
    )
    processed_dataset_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processed_datasets.id", ondelete="RESTRICT"),
        nullable=True,
    )
    source_row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mapping_approved_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    mapping_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class MaterialRecordVersion(Base):
    __tablename__ = "material_record_versions"
    __table_args__ = (
        UniqueConstraint("material_id", "version", name="uq_material_record_version"),
        CheckConstraint("version > 0", name="ck_material_record_versions_version"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    material_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_records.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    changed_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MaterialPropertyEvidence(Base):
    __tablename__ = "material_property_evidence"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('unreviewed','verified','partially_verified','rejected')",
            name="ck_material_property_evidence_review_status",
        ),
        CheckConstraint(
            "lifecycle_status IN ('DISCOVERED','EXTRACTED','NEEDS_REVIEW','ACCEPTED','REJECTED','SUPERSEDED')",
            name="ck_material_property_evidence_lifecycle_status",
        ),
        CheckConstraint(
            "conversion_validation_status IN ('not_provided','validated','unverified','failed')",
            name="ck_material_property_evidence_conversion_status",
        ),
        CheckConstraint(
            "evidence_fingerprint IS NULL OR length(evidence_fingerprint) = 64",
            name="ck_material_property_evidence_fingerprint",
        ),
        Index(
            "uq_material_property_evidence_fingerprint",
            "material_id",
            "evidence_fingerprint",
            unique=True,
        ),
        Index(
            "ix_material_property_evidence_material_property",
            "material_id",
            "property_name",
        ),
        Index(
            "ix_material_property_evidence_lifecycle",
            "material_id",
            "lifecycle_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    material_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_records.id", ondelete="CASCADE"), nullable=False
    )
    source_record_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_evidence_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    property_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    property_name: Mapped[str] = mapped_column(String(120), nullable=False)
    raw_value: Mapped[str] = mapped_column(Text, nullable=False)
    raw_unit: Mapped[str | None] = mapped_column(String(80), nullable=True)
    normalized_value: Mapped[float | None] = mapped_column(nullable=True)
    normalized_unit: Mapped[str | None] = mapped_column(String(80), nullable=True)
    normalization_method: Mapped[str | None] = mapped_column(String(160), nullable=True)
    conversion_factor: Mapped[float | None] = mapped_column(Float, nullable=True)
    conversion_offset: Mapped[float | None] = mapped_column(Float, nullable=True)
    conversion_validation_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="not_provided"
    )
    conditions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    measurement_method: Mapped[str | None] = mapped_column(String(500), nullable=True)
    measurement_temperature_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    measurement_temperature_unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    measurement_pressure_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    measurement_pressure_unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    pressure_basis: Mapped[str | None] = mapped_column(String(48), nullable=True)
    gas_composition: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    gas_mixture_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    humidity_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity_unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    concentration_basis: Mapped[str | None] = mapped_column(String(80), nullable=True)
    operating_mode: Mapped[str | None] = mapped_column(String(48), nullable=True)
    cycle_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    test_duration_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    test_duration_unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    uncertainty: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    applicable_technology: Mapped[str | None] = mapped_column(String(48), nullable=True)
    validity_range: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    evidence_category: Mapped[str] = mapped_column(String(48), nullable=False, default="unverified_or_incomplete")
    review_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unreviewed")
    lifecycle_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="NEEDS_REVIEW", server_default="NEEDS_REVIEW"
    )
    review_checklist: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_publisher: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_authors: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_doi: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    source_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    supporting_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evidence_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    superseded_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_property_evidence.id", ondelete="SET NULL"),
        nullable=True,
    )
    derived_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    derived_unit: Mapped[str | None] = mapped_column(String(80), nullable=True)
    derivation_equation: Mapped[str | None] = mapped_column(Text, nullable=True)
    derivation_input_evidence_ids: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    derivation_assumptions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    derivation_applicability: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    derived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    derivation_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    data_classification: Mapped[str] = mapped_column(String(40), nullable=False, default="unknown")
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
