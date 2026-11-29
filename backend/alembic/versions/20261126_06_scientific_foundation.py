"""Add scientific parameter registry and versioned design basis.

Revision ID: 20261126_06
Revises: 20261125_05
Create Date: 2026-11-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261126_06"
down_revision: Union[str, None] = "20261125_05"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scientific_parameter_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("literature_reference_case_id", sa.Uuid(), nullable=True),
        sa.Column("calculation_run_id", sa.Uuid(), nullable=True),
        sa.Column("parameter_name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("value_type", sa.String(length=16), nullable=False),
        sa.Column("unit", sa.String(length=120), nullable=True),
        sa.Column("source_classification", sa.String(length=40), nullable=False),
        sa.Column("source_doi", sa.String(length=500), nullable=True),
        sa.Column("document_identifier", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=2000), nullable=True),
        sa.Column("source_location", sa.String(length=500), nullable=True),
        sa.Column("acquisition_method", sa.Text(), nullable=True),
        sa.Column("confidence", sa.String(length=16), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("review_status", sa.String(length=16), nullable=False),
        sa.Column("context", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("reviewer_note", sa.Text(), nullable=True),
        sa.Column("reviewer_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "value_type IN ('numeric', 'qualitative')",
            name="ck_scientific_parameter_value_type",
        ),
        sa.CheckConstraint(
            "source_classification IN ('experimental_literature', "
            "'industrial_measurement', 'equipment_vendor_specification', "
            "'engineering_assumption', 'user_provided', 'calculated')",
            name="ck_scientific_parameter_source_classification",
        ),
        sa.CheckConstraint(
            "verification_status IN ('missing', 'assumed', 'literature_derived', "
            "'measured', 'calculated', 'unverified', 'partially_verified', 'verified')",
            name="ck_scientific_parameter_verification_status",
        ),
        sa.CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected', 'not_required')",
            name="ck_scientific_parameter_review_status",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["literature_reference_case_id"],
            ["literature_reference_cases.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["calculation_run_id"], ["calculation_runs.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_scientific_parameters_project_owner_name",
        "scientific_parameter_records",
        ["project_id", "owner_id", "parameter_name"],
    )
    op.create_index(
        "ix_scientific_parameters_project_status",
        "scientific_parameter_records",
        ["project_id", "verification_status"],
    )
    op.create_table(
        "engineering_design_basis_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("missing_required_count", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("version >= 1", name="ck_design_basis_version_positive"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "version", name="uq_design_basis_project_version"),
    )
    op.create_index(
        "ix_design_basis_project_owner_version",
        "engineering_design_basis_versions",
        ["project_id", "owner_id", "version"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_design_basis_project_owner_version",
        table_name="engineering_design_basis_versions",
    )
    op.drop_table("engineering_design_basis_versions")
    op.drop_index(
        "ix_scientific_parameters_project_status",
        table_name="scientific_parameter_records",
    )
    op.drop_index(
        "ix_scientific_parameters_project_owner_name",
        table_name="scientific_parameter_records",
    )
    op.drop_table("scientific_parameter_records")
