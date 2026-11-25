"""Add scientific processing, material records, and ML registry metadata.

Revision ID: 20261125_03
Revises: 20261125_02
Create Date: 2026-11-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261125_03"
down_revision: Union[str, None] = "20261125_02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_scientific_reviewer",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )

    op.create_table(
        "processed_datasets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("pipeline_version", sa.String(length=32), nullable=False),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column("artifact_filename", sa.String(length=64), nullable=False),
        sa.Column("artifact_sha256", sa.String(length=64), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("column_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("column_mappings", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("version > 0", name="ck_processed_datasets_version"),
        sa.CheckConstraint(
            "status IN ('completed', 'completed_with_warnings')",
            name="ck_processed_datasets_status",
        ),
        sa.CheckConstraint(
            "length(source_sha256) = 64 AND length(artifact_sha256) = 64",
            name="ck_processed_datasets_hashes",
        ),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dataset_id", "version", name="uq_processed_dataset_version"),
        sa.UniqueConstraint("artifact_filename", name="uq_processed_dataset_artifact"),
    )
    op.create_index(
        "ix_processed_datasets_project_owner_created",
        "processed_datasets",
        ["project_id", "owner_id", "created_at"],
    )

    op.create_table(
        "dataset_validation_reports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("processed_dataset_id", sa.Uuid(), nullable=False),
        sa.Column("report", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["processed_dataset_id"],
            ["processed_datasets.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("processed_dataset_id"),
    )

    op.create_table(
        "processing_steps",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("processed_dataset_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("operation", sa.String(length=80), nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("output_sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("sequence > 0", name="ck_processing_steps_sequence"),
        sa.ForeignKeyConstraint(
            ["processed_dataset_id"],
            ["processed_datasets.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "processed_dataset_id",
            "sequence",
            name="uq_processing_step_sequence",
        ),
    )

    op.create_table(
        "material_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("properties", sa.JSON(), nullable=False),
        sa.Column("source_reference", sa.String(length=1000), nullable=True),
        sa.Column("source_dataset_id", sa.Uuid(), nullable=True),
        sa.Column("processed_dataset_id", sa.Uuid(), nullable=True),
        sa.Column("source_row_number", sa.Integer(), nullable=True),
        sa.Column("source_filename", sa.String(length=255), nullable=True),
        sa.Column("source_sha256", sa.String(length=64), nullable=True),
        sa.Column("mapping_approved_by_id", sa.Uuid(), nullable=True),
        sa.Column("mapping_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 160",
            name="ck_material_records_name_length",
        ),
        sa.CheckConstraint("version > 0", name="ck_material_records_version"),
        sa.CheckConstraint(
            "source_row_number IS NULL OR source_row_number >= 2",
            name="ck_material_records_source_row",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["source_dataset_id"], ["datasets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["processed_dataset_id"],
            ["processed_datasets.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["mapping_approved_by_id"],
            ["users.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_material_records_project_owner_updated",
        "material_records",
        ["project_id", "owner_id", "updated_at"],
    )

    op.create_table(
        "material_record_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("material_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("changed_by_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "version > 0",
            name="ck_material_record_versions_version",
        ),
        sa.ForeignKeyConstraint(["material_id"], ["material_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["changed_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("material_id", "version", name="uq_material_record_version"),
    )

    op.create_table(
        "model_registry",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("version", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("framework", sa.String(length=80), nullable=True),
        sa.Column("artifact_format", sa.String(length=80), nullable=True),
        sa.Column("artifact_sha256", sa.String(length=64), nullable=True),
        sa.Column("feature_schema", sa.JSON(), nullable=False),
        sa.Column("target_definition", sa.JSON(), nullable=False),
        sa.Column("training_configuration", sa.JSON(), nullable=False),
        sa.Column("validation_configuration", sa.JSON(), nullable=False),
        sa.Column("reproducibility_metadata", sa.JSON(), nullable=False),
        sa.Column("evaluation_metrics", sa.JSON(), nullable=False),
        sa.Column("applicability_domain", sa.JSON(), nullable=False),
        sa.Column("uncertainty_metadata", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approval_note", sa.Text(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending_review', 'approved', 'rejected', 'retired')",
            name="ck_model_registry_status",
        ),
        sa.CheckConstraint(
            "artifact_sha256 IS NULL OR length(artifact_sha256) = 64",
            name="ck_model_registry_artifact_sha256",
        ),
        sa.CheckConstraint(
            "status != 'approved' OR (approved_at IS NOT NULL AND approved_by_user_id IS NOT NULL)",
            name="ck_model_registry_approval_fields",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", "version", name="uq_model_registry_name_version"),
    )
    op.create_index(
        "ix_model_registry_status_created",
        "model_registry",
        ["status", "created_at"],
    )

    op.create_table(
        "model_evaluations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("model_id", sa.Uuid(), nullable=False),
        sa.Column("cohort_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("validation_configuration", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("reproducibility_metadata", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("review_status", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "review_status IN ('unreviewed', 'approved', 'rejected')",
            name="ck_model_evaluations_review_status",
        ),
        sa.ForeignKeyConstraint(["model_id"], ["model_registry.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_model_evaluations_model_created",
        "model_evaluations",
        ["model_id", "created_at"],
    )

    op.create_table(
        "model_comparisons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("evaluation_ids", sa.JSON(), nullable=False),
        sa.Column("comparison_configuration", sa.JSON(), nullable=False),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 120",
            name="ck_model_comparisons_name",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_model_comparisons_created", "model_comparisons", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_model_comparisons_created", table_name="model_comparisons")
    op.drop_table("model_comparisons")
    op.drop_index("ix_model_evaluations_model_created", table_name="model_evaluations")
    op.drop_table("model_evaluations")
    op.drop_index("ix_model_registry_status_created", table_name="model_registry")
    op.drop_table("model_registry")
    op.drop_table("material_record_versions")
    op.drop_index("ix_material_records_project_owner_updated", table_name="material_records")
    op.drop_table("material_records")
    op.drop_table("processing_steps")
    op.drop_table("dataset_validation_reports")
    op.drop_index(
        "ix_processed_datasets_project_owner_created",
        table_name="processed_datasets",
    )
    op.drop_table("processed_datasets")
    op.drop_column("users", "is_scientific_reviewer")
