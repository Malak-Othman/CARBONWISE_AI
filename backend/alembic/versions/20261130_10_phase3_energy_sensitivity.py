"""Add Phase 3 energy and sensitivity runs.

Revision ID: 20261130_10
Revises: 20261129_09
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261130_10"
down_revision: Union[str, None] = "20261129_09"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table_name, status_name, index_name in (
        ("mp3_energy_runs", "ck_mp3_energy_status", "ix_mp3_energy_project_owner"),
        ("mp3_sensitivity_runs", "ck_mp3_sensitivity_status", "ix_mp3_sensitivity_project_owner"),
    ):
        op.create_table(
            table_name,
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("project_id", sa.Uuid(), nullable=False),
            sa.Column("owner_id", sa.Uuid(), nullable=False),
            sa.Column("scenario_id", sa.Uuid(), nullable=True),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("input_snapshot", sa.JSON(), nullable=False),
            sa.Column("input_hash", sa.String(length=64), nullable=False),
            sa.Column("method", sa.JSON(), nullable=False),
            sa.Column("results", sa.JSON(), nullable=False),
            sa.Column("missing_inputs", sa.JSON(), nullable=False),
            sa.Column("warnings", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.CheckConstraint("status IN ('ready', 'blocked')", name=status_name),
            sa.CheckConstraint("length(input_hash) = 64", name=f"{status_name.replace('_status', '_hash')}"),
            sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["scenario_id"], ["process_scenarios.id"], ondelete="RESTRICT"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(index_name, table_name, ["project_id", "owner_id"])


def downgrade() -> None:
    op.drop_index("ix_mp3_sensitivity_project_owner", table_name="mp3_sensitivity_runs")
    op.drop_table("mp3_sensitivity_runs")
    op.drop_index("ix_mp3_energy_project_owner", table_name="mp3_energy_runs")
    op.drop_table("mp3_energy_runs")
