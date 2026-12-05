"""Align equation catalog indexes with SQLAlchemy metadata.

Revision ID: 20261204_18
Revises: 20261204_17
"""
from typing import Sequence, Union

from alembic import op


revision: str = "20261204_18"
down_revision: Union[str, None] = "20261204_17"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index(
        "ix_engineering_equation_domain_subdomain",
        table_name="engineering_equation_records",
    )
    op.drop_index(
        "ix_engineering_equation_source_link_source",
        table_name="engineering_equation_source_links",
    )


def downgrade() -> None:
    op.create_index(
        "ix_engineering_equation_domain_subdomain",
        "engineering_equation_records",
        ["domain", "subdomain"],
    )
    op.create_index(
        "ix_engineering_equation_source_link_source",
        "engineering_equation_source_links",
        ["source_id"],
    )
