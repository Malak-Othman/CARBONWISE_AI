"""Add material evidence sources, lifecycle, review audit, and derivations.

Revision ID: 20261203_15
Revises: 20261203_14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261203_15"
down_revision: Union[str, None] = "20261203_14"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "material_evidence_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("identity_key", sa.String(length=800), nullable=False),
        sa.Column("source_title", sa.String(length=500), nullable=False),
        sa.Column("authors", sa.Text(), nullable=True),
        sa.Column("organization", sa.String(length=500), nullable=True),
        sa.Column("publication_year", sa.Integer(), nullable=True),
        sa.Column("version", sa.String(length=160), nullable=True),
        sa.Column("doi", sa.String(length=500), nullable=True),
        sa.Column("normalized_doi", sa.String(length=500), nullable=True),
        sa.Column("url", sa.String(length=2000), nullable=True),
        sa.Column("normalized_url", sa.String(length=2000), nullable=True),
        sa.Column("stable_identifier", sa.String(length=500), nullable=True),
        sa.Column("publisher", sa.String(length=500), nullable=True),
        sa.Column("source_type", sa.String(length=48), nullable=False),
        sa.Column("document_access_status", sa.String(length=40), nullable=False),
        sa.Column("license_metadata", sa.String(length=500), nullable=True),
        sa.Column("retrieval_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_file_sha256", sa.String(length=64), nullable=True),
        sa.Column("metadata_values", sa.JSON(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("source_file_sha256 IS NULL OR length(source_file_sha256) = 64", name="ck_material_evidence_source_file_hash"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("identity_key", name="uq_material_evidence_source_identity"),
    )
    op.create_index(
        "ix_material_evidence_source_doi",
        "material_evidence_sources",
        ["normalized_doi"],
    )
    op.create_index(
        "ix_material_evidence_source_url",
        "material_evidence_sources",
        ["normalized_url"],
    )

    with op.batch_alter_table("material_property_evidence") as batch:
        batch.add_column(sa.Column("source_record_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("property_key", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("normalization_method", sa.String(length=160), nullable=True))
        batch.add_column(sa.Column("conversion_factor", sa.Float(), nullable=True))
        batch.add_column(sa.Column("conversion_offset", sa.Float(), nullable=True))
        batch.add_column(sa.Column("conversion_validation_status", sa.String(length=24), server_default="not_provided", nullable=False))
        batch.add_column(sa.Column("measurement_method", sa.String(length=500), nullable=True))
        batch.add_column(sa.Column("measurement_temperature_value", sa.Float(), nullable=True))
        batch.add_column(sa.Column("measurement_temperature_unit", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("measurement_pressure_value", sa.Float(), nullable=True))
        batch.add_column(sa.Column("measurement_pressure_unit", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("pressure_basis", sa.String(length=48), nullable=True))
        batch.add_column(sa.Column("gas_composition", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("gas_mixture_type", sa.String(length=24), nullable=True))
        batch.add_column(sa.Column("humidity_value", sa.Float(), nullable=True))
        batch.add_column(sa.Column("humidity_unit", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("concentration_basis", sa.String(length=80), nullable=True))
        batch.add_column(sa.Column("operating_mode", sa.String(length=48), nullable=True))
        batch.add_column(sa.Column("cycle_number", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("test_duration_value", sa.Float(), nullable=True))
        batch.add_column(sa.Column("test_duration_unit", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("uncertainty", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("lifecycle_status", sa.String(length=24), server_default="NEEDS_REVIEW", nullable=False))
        batch.add_column(sa.Column("review_checklist", sa.JSON(), server_default="{}", nullable=False))
        batch.add_column(sa.Column("supporting_excerpt", sa.Text(), nullable=True))
        batch.add_column(sa.Column("evidence_fingerprint", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("evidence_version", sa.Integer(), server_default="1", nullable=False))
        batch.add_column(sa.Column("superseded_by_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("derived_value", sa.Float(), nullable=True))
        batch.add_column(sa.Column("derived_unit", sa.String(length=80), nullable=True))
        batch.add_column(sa.Column("derivation_equation", sa.Text(), nullable=True))
        batch.add_column(sa.Column("derivation_input_evidence_ids", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("derivation_assumptions", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("derivation_applicability", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("derived_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("derivation_version", sa.String(length=80), nullable=True))
        batch.create_foreign_key(
            "fk_material_evidence_source_record",
            "material_evidence_sources",
            ["source_record_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_foreign_key(
            "fk_material_evidence_superseded_by",
            "material_property_evidence",
            ["superseded_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_check_constraint(
            "ck_material_property_evidence_lifecycle_status",
            "lifecycle_status IN ('DISCOVERED','EXTRACTED','NEEDS_REVIEW','ACCEPTED','REJECTED','SUPERSEDED')",
        )
        batch.create_check_constraint(
            "ck_material_property_evidence_conversion_status",
            "conversion_validation_status IN ('not_provided','validated','unverified','failed')",
        )
        batch.create_check_constraint(
            "ck_material_property_evidence_fingerprint",
            "evidence_fingerprint IS NULL OR length(evidence_fingerprint) = 64",
        )
    op.execute(
        """
        UPDATE material_property_evidence
        SET lifecycle_status = CASE
            WHEN review_status = 'rejected'
             AND reviewed_by_user_id IS NOT NULL
             AND reviewed_at IS NOT NULL
                THEN 'REJECTED'
            ELSE 'NEEDS_REVIEW'
        END
        """
    )
    op.create_index(
        "ix_material_property_evidence_lifecycle",
        "material_property_evidence",
        ["material_id", "lifecycle_status"],
    )
    op.create_index(
        "uq_material_property_evidence_fingerprint",
        "material_property_evidence",
        ["material_id", "evidence_fingerprint"],
        unique=True,
    )
    op.create_table(
        "material_evidence_review_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("checklist", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("action IN ('ACCEPTED','REJECTED','SUPERSEDED')", name="ck_material_evidence_review_action"),
        sa.ForeignKeyConstraint(["evidence_id"], ["material_property_evidence.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_material_evidence_review_evidence_created",
        "material_evidence_review_events",
        ["evidence_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_material_evidence_review_evidence_created",
        table_name="material_evidence_review_events",
    )
    op.drop_table("material_evidence_review_events")
    op.drop_index(
        "uq_material_property_evidence_fingerprint",
        table_name="material_property_evidence",
    )
    op.drop_index(
        "ix_material_property_evidence_lifecycle",
        table_name="material_property_evidence",
    )
    with op.batch_alter_table("material_property_evidence") as batch:
        batch.drop_constraint("ck_material_property_evidence_fingerprint", type_="check")
        batch.drop_constraint("ck_material_property_evidence_conversion_status", type_="check")
        batch.drop_constraint("ck_material_property_evidence_lifecycle_status", type_="check")
        batch.drop_constraint("fk_material_evidence_superseded_by", type_="foreignkey")
        batch.drop_constraint("fk_material_evidence_source_record", type_="foreignkey")
        for column in (
            "derivation_version",
            "derived_at",
            "derivation_applicability",
            "derivation_assumptions",
            "derivation_input_evidence_ids",
            "derivation_equation",
            "derived_unit",
            "derived_value",
            "superseded_by_id",
            "evidence_version",
            "evidence_fingerprint",
            "supporting_excerpt",
            "review_checklist",
            "lifecycle_status",
            "uncertainty",
            "test_duration_unit",
            "test_duration_value",
            "cycle_number",
            "operating_mode",
            "concentration_basis",
            "humidity_unit",
            "humidity_value",
            "gas_composition",
            "measurement_pressure_unit",
            "measurement_pressure_value",
            "pressure_basis",
            "gas_mixture_type",
            "measurement_temperature_unit",
            "measurement_temperature_value",
            "measurement_method",
            "conversion_validation_status",
            "conversion_offset",
            "conversion_factor",
            "normalization_method",
            "property_key",
            "source_record_id",
        ):
            batch.drop_column(column)
    op.drop_index(
        "ix_material_evidence_source_url",
        table_name="material_evidence_sources",
    )
    op.drop_index(
        "ix_material_evidence_source_doi",
        table_name="material_evidence_sources",
    )
    op.drop_table("material_evidence_sources")
