"""Add project-owned scientific ML dataset approval and training workflow.

Revision ID: 20261128_08
Revises: 20261127_07
Create Date: 2026-11-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261128_08"
down_revision: Union[str, None] = "20261127_07"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ml_dataset_approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_identifier", sa.String(length=160), nullable=False),
        sa.Column("dataset_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("target_definition", sa.JSON(), nullable=False),
        sa.Column("feature_manifest", sa.JSON(), nullable=False),
        sa.Column("source_verification", sa.JSON(), nullable=False),
        sa.Column("unresolved_evidence", sa.JSON(), nullable=False),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("reviewer_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status IN ('not_requested', 'pending_review', 'approved', 'rejected')", name="ck_ml_dataset_approval_status"),
        sa.CheckConstraint("length(dataset_sha256) = 64", name="ck_ml_dataset_approval_sha256"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "dataset_identifier", "dataset_sha256", name="uq_ml_dataset_approval"),
    )
    op.create_index("ix_ml_dataset_approval_project_status", "ml_dataset_approvals", ["project_id", "status"])

    op.create_table(
        "ml_training_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_identifier", sa.String(length=160), nullable=False),
        sa.Column("dataset_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("approval_gate", sa.String(length=500), nullable=False),
        sa.Column("cohort_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("feature_manifest", sa.JSON(), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("fold_metrics", sa.JSON(), nullable=False),
        sa.Column("summary_metrics", sa.JSON(), nullable=False),
        sa.Column("baseline_comparison", sa.JSON(), nullable=False),
        sa.Column("explainability", sa.JSON(), nullable=False),
        sa.Column("applicability_domain", sa.JSON(), nullable=False),
        sa.Column("reproducibility", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status IN ('blocked', 'completed', 'failed')", name="ck_ml_training_run_status"),
        sa.CheckConstraint("length(dataset_sha256) = 64", name="ck_ml_training_dataset_sha256"),
        sa.CheckConstraint("length(cohort_fingerprint) = 64", name="ck_ml_training_cohort_sha256"),
        sa.CheckConstraint("length(input_hash) = 64", name="ck_ml_training_input_sha256"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ml_training_project_owner_created", "ml_training_runs", ["project_id", "owner_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_ml_training_project_owner_created", table_name="ml_training_runs")
    op.drop_table("ml_training_runs")
    op.drop_index("ix_ml_dataset_approval_project_status", table_name="ml_dataset_approvals")
    op.drop_table("ml_dataset_approvals")
