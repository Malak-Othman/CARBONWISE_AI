"""Add process registries, inputs, and project scenarios.

Revision ID: 20261125_04
Revises: 20261125_03
Create Date: 2026-11-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261125_04"
down_revision: Union[str, None] = "20261125_03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "industry_registry",
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("code"),
        sa.UniqueConstraint("name", name="uq_industry_registry_name"),
    )
    industries = sa.table(
        "industry_registry",
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("display_order", sa.Integer()),
    )
    op.bulk_insert(
        industries,
        [
            {"code": "steel", "name": "Steel", "display_order": 1},
            {"code": "cement", "name": "Cement", "display_order": 2},
            {"code": "natural_gas", "name": "Natural Gas", "display_order": 3},
            {"code": "coal_power", "name": "Coal Power", "display_order": 4},
            {
                "code": "refinery_petrochemical",
                "name": "Refinery/Petrochemical",
                "display_order": 5,
            },
            {
                "code": "chemical_industry",
                "name": "Chemical Industry",
                "display_order": 6,
            },
            {"code": "other_custom", "name": "Other/Custom", "display_order": 7},
        ],
    )

    op.create_table(
        "capture_technology_registry",
        sa.Column("code", sa.String(length=96), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(is_builtin = true AND project_id IS NULL AND owner_id IS NULL) OR "
            "(is_builtin = false AND project_id IS NOT NULL AND owner_id IS NOT NULL)",
            name="ck_capture_technology_scope",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_index(
        "ix_capture_technology_project_owner",
        "capture_technology_registry",
        ["project_id", "owner_id"],
    )
    technologies = sa.table(
        "capture_technology_registry",
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("is_builtin", sa.Boolean()),
    )
    op.bulk_insert(
        technologies,
        [
            {
                "code": "amine-impregnated-solid-adsorbents",
                "name": "Amine-impregnated solid adsorbents",
                "description": "Initial capture-material scope; no performance values supplied.",
                "is_builtin": True,
            }
        ],
    )

    op.create_table(
        "process_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("industry_code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("source_category", sa.String(length=96), nullable=False),
        sa.Column("location", sa.String(length=240), nullable=True),
        sa.Column("operator", sa.String(length=240), nullable=True),
        sa.Column("metadata_values", sa.JSON(), nullable=False),
        sa.Column("data_classification", sa.String(length=40), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("source_reference", sa.String(length=2000), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 160",
            name="ck_process_sources_name",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["industry_code"], ["industry_registry.code"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_process_sources_project_owner_industry",
        "process_sources",
        ["project_id", "owner_id", "industry_code"],
    )

    op.create_table(
        "gas_streams",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("industry_code", sa.String(length=48), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("composition_basis", sa.String(length=16), nullable=False),
        sa.Column("components", sa.JSON(), nullable=False),
        sa.Column("conditions", sa.JSON(), nullable=False),
        sa.Column("data_classification", sa.String(length=40), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("source_reference", sa.String(length=2000), nullable=True),
        sa.Column("source_dataset_id", sa.Uuid(), nullable=True),
        sa.Column("processed_dataset_id", sa.Uuid(), nullable=True),
        sa.Column("source_row_number", sa.Integer(), nullable=True),
        sa.Column("source_filename", sa.String(length=255), nullable=True),
        sa.Column("source_sha256", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("length(trim(name)) BETWEEN 1 AND 160", name="ck_gas_streams_name"),
        sa.CheckConstraint(
            "composition_basis IN ('wet', 'dry', 'unknown')",
            name="ck_gas_streams_composition_basis",
        ),
        sa.CheckConstraint(
            "source_row_number IS NULL OR source_row_number >= 2",
            name="ck_gas_streams_source_row",
        ),
        sa.CheckConstraint(
            "source_sha256 IS NULL OR length(source_sha256) = 64",
            name="ck_gas_streams_source_sha256",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["industry_code"], ["industry_registry.code"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["process_sources.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["source_dataset_id"], ["datasets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["processed_dataset_id"], ["processed_datasets.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_gas_streams_project_owner_industry",
        "gas_streams",
        ["project_id", "owner_id", "industry_code"],
    )

    op.create_table(
        "literature_reference_cases",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("industry_code", sa.String(length=48), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("doi", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=2000), nullable=True),
        sa.Column("full_citation", sa.Text(), nullable=True),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("experimental_conditions", sa.JSON(), nullable=False),
        sa.Column("data_classification", sa.String(length=40), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("applicability", sa.Text(), nullable=True),
        sa.Column("uncertainty", sa.Text(), nullable=True),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("verification_note", sa.Text(), nullable=True),
        sa.Column("verified_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 160",
            name="ck_literature_reference_cases_name",
        ),
        sa.CheckConstraint(
            "verification_status IN ('verified', 'partially_verified', 'unverified', "
            "'missing', 'user_supplied', 'scenario_assumption', 'not_applicable')",
            name="ck_literature_reference_cases_status",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["industry_code"], ["industry_registry.code"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["process_sources.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_literature_reference_cases_project_owner_industry",
        "literature_reference_cases",
        ["project_id", "owner_id", "industry_code"],
    )

    op.create_table(
        "process_configurations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("technology_code", sa.String(length=96), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("adsorber_type", sa.String(length=120), nullable=True),
        sa.Column("cycle_metadata", sa.JSON(), nullable=False),
        sa.Column("operating_conditions", sa.JSON(), nullable=False),
        sa.Column("data_classification", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 160",
            name="ck_process_configurations_name",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["technology_code"],
            ["capture_technology_registry.code"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_process_configurations_project_owner_technology",
        "process_configurations",
        ["project_id", "owner_id", "technology_code"],
    )

    op.create_table(
        "process_scenarios",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("industry_code", sa.String(length=48), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("gas_stream_id", sa.Uuid(), nullable=True),
        sa.Column("literature_case_id", sa.Uuid(), nullable=True),
        sa.Column("technology_code", sa.String(length=96), nullable=False),
        sa.Column("configuration_id", sa.Uuid(), nullable=True),
        sa.Column("material_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("input_snapshot", sa.JSON(), nullable=False),
        sa.Column("validation_report", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("length(trim(name)) BETWEEN 1 AND 160", name="ck_process_scenarios_name"),
        sa.CheckConstraint(
            "status = 'draft'",
            name="ck_process_scenarios_status",
        ),
        sa.CheckConstraint(
            "gas_stream_id IS NULL OR literature_case_id IS NULL",
            name="ck_process_scenarios_input_source",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["industry_code"], ["industry_registry.code"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["process_sources.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["gas_stream_id"], ["gas_streams.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["literature_case_id"],
            ["literature_reference_cases.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["technology_code"],
            ["capture_technology_registry.code"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["configuration_id"], ["process_configurations.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["material_id"], ["material_records.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_process_scenarios_project_owner_updated",
        "process_scenarios",
        ["project_id", "owner_id", "updated_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_process_scenarios_project_owner_updated", table_name="process_scenarios")
    op.drop_table("process_scenarios")
    op.drop_index(
        "ix_process_configurations_project_owner_technology",
        table_name="process_configurations",
    )
    op.drop_table("process_configurations")
    op.drop_index(
        "ix_literature_reference_cases_project_owner_industry",
        table_name="literature_reference_cases",
    )
    op.drop_table("literature_reference_cases")
    op.drop_index("ix_gas_streams_project_owner_industry", table_name="gas_streams")
    op.drop_table("gas_streams")
    op.drop_index("ix_process_sources_project_owner_industry", table_name="process_sources")
    op.drop_table("process_sources")
    op.drop_index(
        "ix_capture_technology_project_owner",
        table_name="capture_technology_registry",
    )
    op.drop_table("capture_technology_registry")
    op.drop_table("industry_registry")
