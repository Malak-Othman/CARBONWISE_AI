"""Allow JSON engineering dataset uploads alongside CSV and XLSX.

Revision ID: 20261207_20
Revises: 20261204_19
"""
from typing import Sequence, Union

from alembic import op


revision: str = "20261207_20"
down_revision: Union[str, None] = "20261204_19"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("datasets") as batch_op:
        batch_op.drop_constraint("ck_datasets_file_format", type_="check")
        batch_op.create_check_constraint(
            "ck_datasets_file_format",
            "file_format IN ('csv', 'xlsx', 'json')",
        )


def downgrade() -> None:
    with op.batch_alter_table("datasets") as batch_op:
        batch_op.drop_constraint("ck_datasets_file_format", type_="check")
        batch_op.create_check_constraint(
            "ck_datasets_file_format",
            "file_format IN ('csv', 'xlsx')",
        )
