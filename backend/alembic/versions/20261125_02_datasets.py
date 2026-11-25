"""Add project-owned uploaded datasets.

Revision ID: 20261125_02
Revises: 20261125_01
Create Date: 2026-11-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261125_02"
down_revision: Union[str, None] = "20261125_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "datasets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_filename", sa.String(length=64), nullable=False),
        sa.Column("file_format", sa.String(length=8), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("column_count", sa.Integer(), nullable=False),
        sa.Column("validation_status", sa.String(length=24), nullable=False),
        sa.Column("structure", sa.JSON(), nullable=False),
        sa.CheckConstraint(
            "file_format IN ('csv', 'xlsx')",
            name="ck_datasets_file_format",
        ),
        sa.CheckConstraint("file_size > 0", name="ck_datasets_file_size"),
        sa.CheckConstraint(
            "row_count >= 0 AND column_count > 0",
            name="ck_datasets_dimensions",
        ),
        sa.CheckConstraint(
            "validation_status IN ('structurally_valid', 'needs_review')",
            name="ck_datasets_validation_status",
        ),
        sa.CheckConstraint(
            "length(content_sha256) = 64",
            name="ck_datasets_sha256_length",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_filename"),
    )
    op.create_index(
        "ix_datasets_project_owner_uploaded",
        "datasets",
        ["project_id", "owner_id", "uploaded_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_datasets_project_owner_uploaded", table_name="datasets")
    op.drop_table("datasets")
