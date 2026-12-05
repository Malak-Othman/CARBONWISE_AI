"""Add structured material evidence and scenario assessments.

Revision ID: 20261203_14
Revises: 20261203_13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261203_14"
down_revision: Union[str, None] = "20261203_13"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "material_records",
        sa.Column("material_family", sa.String(length=48), server_default="unclassified", nullable=False),
    )
    op.add_column(
        "material_records",
        sa.Column("supported_technologies", sa.JSON(), server_default="[]", nullable=False),
    )
    op.create_table(
        "material_property_evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("material_id", sa.Uuid(), nullable=False),
        sa.Column("property_name", sa.String(length=120), nullable=False),
        sa.Column("raw_value", sa.Text(), nullable=False),
        sa.Column("raw_unit", sa.String(length=80), nullable=True),
        sa.Column("normalized_value", sa.Float(), nullable=True),
        sa.Column("normalized_unit", sa.String(length=80), nullable=True),
        sa.Column("conditions", sa.JSON(), nullable=False),
        sa.Column("applicable_technology", sa.String(length=48), nullable=True),
        sa.Column("validity_range", sa.JSON(), nullable=False),
        sa.Column("evidence_category", sa.String(length=48), nullable=False),
        sa.Column("review_status", sa.String(length=24), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("source_title", sa.String(length=500), nullable=True),
        sa.Column("source_publisher", sa.String(length=255), nullable=True),
        sa.Column("source_authors", sa.String(length=500), nullable=True),
        sa.Column("source_doi", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=2000), nullable=True),
        sa.Column("source_location", sa.String(length=255), nullable=True),
        sa.Column("data_classification", sa.String(length=40), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("review_status IN ('unreviewed','verified','partially_verified','rejected')", name="ck_material_property_evidence_review_status"),
        sa.ForeignKeyConstraint(["material_id"], ["material_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_material_property_evidence_material_property",
        "material_property_evidence",
        ["material_id", "property_name"],
    )
    op.create_table(
        "material_selection_assessments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("basis_revision", sa.String(length=64), nullable=False),
        sa.Column("reference_revision", sa.String(length=64), nullable=False),
        sa.Column("model_id", sa.String(length=96), nullable=True),
        sa.Column("technology_id", sa.String(length=96), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("selected_material_id", sa.Uuid(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("is_stale", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("stale_reason", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("length(input_hash) = 64", name="ck_material_selection_input_hash"),
        sa.CheckConstraint("length(basis_revision) = 64", name="ck_material_selection_basis_revision"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["scenario_id"], ["process_scenarios.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["selected_material_id"], ["material_records.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "owner_id", "scenario_id", "input_hash", name="uq_material_selection_input"),
    )
    op.create_index(
        "ix_material_selection_scenario_created",
        "material_selection_assessments",
        ["project_id", "owner_id", "scenario_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_material_selection_scenario_created", table_name="material_selection_assessments")
    op.drop_table("material_selection_assessments")
    op.drop_index("ix_material_property_evidence_material_property", table_name="material_property_evidence")
    op.drop_table("material_property_evidence")
    op.drop_column("material_records", "supported_technologies")
    op.drop_column("material_records", "material_family")
