"""Persist executable technology engineering model runs.

Revision ID: 20261203_13
Revises: 20261202_12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261203_13"
down_revision: Union[str, None] = "20261202_12"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "engineering_model_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=True),
        sa.Column("engineering_basis_version", sa.String(length=64), nullable=False),
        sa.Column("basis_revision", sa.String(length=64), nullable=False),
        sa.Column("model_id", sa.String(length=96), nullable=False),
        sa.Column("model_version", sa.String(length=96), nullable=False),
        sa.Column("technology_id", sa.String(length=96), nullable=False),
        sa.Column("material_id", sa.Uuid(), nullable=True),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("input_values", sa.JSON(), nullable=False),
        sa.Column("input_units", sa.JSON(), nullable=False),
        sa.Column("input_source_ids", sa.JSON(), nullable=False),
        sa.Column("assumptions", sa.JSON(), nullable=False),
        sa.Column("output_values", sa.JSON(), nullable=False),
        sa.Column("output_units", sa.JSON(), nullable=False),
        sa.Column("balance_errors", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("missing_inputs", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("evidence_references", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("is_stale", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("stale_reason", sa.String(length=500), nullable=True),
        sa.Column("execution_timestamp", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("length(basis_revision) = 64", name="ck_engineering_model_run_basis_revision"),
        sa.CheckConstraint("length(input_hash) = 64", name="ck_engineering_model_run_input_hash"),
        sa.CheckConstraint("status IN ('ready','preliminary','blocked','unsupported','out_of_domain','invalid_inputs','balance_failed')", name="ck_engineering_model_run_status"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["scenario_id"], ["process_scenarios.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_engineering_model_runs_project_scenario",
        "engineering_model_runs",
        ["project_id", "owner_id", "scenario_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_engineering_model_runs_project_scenario", table_name="engineering_model_runs")
    op.drop_table("engineering_model_runs")
