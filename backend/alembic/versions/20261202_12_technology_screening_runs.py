"""Persist project-specific technology screening assessments.

Revision ID: 20261202_12
Revises: 20261130_11
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261202_12"
down_revision: Union[str, None] = "20261130_11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "technology_screening_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=True),
        sa.Column("basis_revision", sa.String(length=64), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "is_stale",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column("stale_reason", sa.String(length=500), nullable=True),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(basis_revision) = 64",
            name="ck_technology_screening_basis_revision",
        ),
        sa.CheckConstraint(
            "length(input_hash) = 64",
            name="ck_technology_screening_input_hash",
        ),
        sa.CheckConstraint(
            "status IN ('ready', 'partial')",
            name="ck_technology_screening_status",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["scenario_id"], ["process_scenarios.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id",
            "owner_id",
            "input_hash",
            name="uq_technology_screening_project_input",
        ),
    )
    op.create_index(
        "ix_technology_screening_project_created",
        "technology_screening_runs",
        ["project_id", "owner_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_technology_screening_project_created",
        table_name="technology_screening_runs",
    )
    op.drop_table("technology_screening_runs")
