"""Create normalized engineering equation and source catalog tables.

Revision ID: 20261204_16
Revises: 20261203_15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261204_16"
down_revision: Union[str, None] = "20261203_15"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "engineering_equation_sources",
        sa.Column("source_id", sa.String(length=96), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("authors", sa.Text(), nullable=False),
        sa.Column("publication_year", sa.Integer(), nullable=False),
        sa.Column("publisher", sa.String(length=300), nullable=False),
        sa.Column("doi", sa.String(length=300), nullable=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("license", sa.String(length=200), nullable=True),
        sa.Column("retrieval_status", sa.String(length=40), nullable=False),
        sa.Column("retrieved_and_inspected", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("source_id"),
    )
    op.create_table(
        "engineering_equation_records",
        sa.Column("equation_id", sa.String(length=96), nullable=False),
        sa.Column("domain", sa.String(length=120), nullable=False),
        sa.Column("subdomain", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("formula", sa.Text(), nullable=False),
        sa.Column("formula_notation", sa.Text(), nullable=False),
        sa.Column("variables", sa.JSON(), nullable=False),
        sa.Column("required_inputs", sa.JSON(), nullable=False),
        sa.Column("calculated_outputs", sa.JSON(), nullable=False),
        sa.Column("engineering_purpose", sa.Text(), nullable=False),
        sa.Column("applicable_technology", sa.JSON(), nullable=False),
        sa.Column("workflow_stages", sa.JSON(), nullable=False),
        sa.Column("assumptions", sa.JSON(), nullable=False),
        sa.Column("validity_range", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("implementation_path", sa.String(length=500), nullable=False),
        sa.Column("implementation_function", sa.String(length=200), nullable=False),
        sa.Column("validation_status", sa.JSON(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("version", sa.String(length=48), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("equation_id"),
    )
    op.create_index(
        "ix_engineering_equation_domain_subdomain",
        "engineering_equation_records",
        ["domain", "subdomain"],
    )
    op.create_table(
        "engineering_equation_source_links",
        sa.Column("equation_id", sa.String(length=96), nullable=False),
        sa.Column("source_id", sa.String(length=96), nullable=False),
        sa.Column("source_location", sa.Text(), nullable=False),
        sa.Column("source_verification_status", sa.String(length=40), nullable=False),
        sa.Column("independent_validation_status", sa.String(length=40), nullable=False),
        sa.Column("benchmark_reference", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["equation_id"],
            ["engineering_equation_records.equation_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["engineering_equation_sources.source_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("equation_id", "source_id"),
    )
    op.create_index(
        "ix_engineering_equation_source_link_source",
        "engineering_equation_source_links",
        ["source_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_engineering_equation_source_link_source",
        table_name="engineering_equation_source_links",
    )
    op.drop_table("engineering_equation_source_links")
    op.drop_index(
        "ix_engineering_equation_domain_subdomain",
        table_name="engineering_equation_records",
    )
    op.drop_table("engineering_equation_records")
    op.drop_table("engineering_equation_sources")
