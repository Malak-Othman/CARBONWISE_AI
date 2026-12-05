"""Add a shared engineering reference workbook catalog.

Revision ID: 20261130_11
Revises: 20261130_10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261130_11"
down_revision: Union[str, None] = "20261130_10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "engineering_reference_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("workbook_sha256", sa.String(length=64), nullable=False),
        sa.Column("reference_domain", sa.String(length=40), nullable=False),
        sa.Column("worksheet_name", sa.String(length=255), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("column_names", sa.JSON(), nullable=False),
        sa.Column("raw_values", sa.JSON(), nullable=False),
        sa.Column("search_text", sa.Text(), nullable=False),
        sa.Column(
            "is_current",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column(
            "review_status",
            sa.String(length=24),
            server_default="unreviewed",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_row_number >= 2",
            name="ck_eng_ref_source_row",
        ),
        sa.CheckConstraint(
            "length(workbook_sha256) = 64",
            name="ck_eng_ref_workbook_hash",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_filename",
            "workbook_sha256",
            "worksheet_name",
            "source_row_number",
            name="uq_eng_ref_source_sheet_row",
        ),
    )
    op.create_index(
        "ix_eng_ref_domain_current",
        "engineering_reference_records",
        ["reference_domain", "is_current"],
    )
    op.create_index(
        "ix_eng_ref_filename_current",
        "engineering_reference_records",
        ["source_filename", "is_current"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_eng_ref_filename_current",
        table_name="engineering_reference_records",
    )
    op.drop_index(
        "ix_eng_ref_domain_current",
        table_name="engineering_reference_records",
    )
    op.drop_table("engineering_reference_records")
