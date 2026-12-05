"""Persist pilot-scale and scale-up assessments.

Revision ID: 20261204_19
Revises: 20261204_18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261204_19"
down_revision: Union[str, None] = "20261204_18"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ccus_pilot_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("engineering_model_run_id", sa.Uuid(), nullable=True),
        sa.Column("basis_revision", sa.String(length=64), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("input_snapshot", sa.JSON(), nullable=False),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.Column("assumptions", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("missing_inputs", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status IN ('ready','completed_with_warnings','blocked','failed')", name="ck_ccus_pilot_status"),
        sa.CheckConstraint("length(basis_revision) = 64", name="ck_ccus_pilot_basis_revision"),
        sa.CheckConstraint("length(input_hash) = 64", name="ck_ccus_pilot_input_hash"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["scenario_id"], ["process_scenarios.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ccus_pilot_project_scenario",
        "ccus_pilot_runs",
        ["project_id", "owner_id", "scenario_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_ccus_pilot_project_scenario", table_name="ccus_pilot_runs")
    op.drop_table("ccus_pilot_runs")
