from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.session import make_engine
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.services.builtin_equation_catalog import (
    EQUATIONS,
    SOURCES,
    register_builtin_equation_catalog,
)
from backend.app.services.engineering_equation_catalog import equation_records_for_ids

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_initial_migration_upgrades_and_downgrades_sqlite(tmp_path: Path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'migration-test.sqlite3'}"
    config = Config(str(PROJECT_ROOT / "backend" / "alembic.ini"))
    config.attributes["database_url"] = database_url

    command.upgrade(config, "head")
    engine = make_engine(database_url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert {
            "users",
            "projects",
            "datasets",
            "processed_datasets",
            "dataset_validation_reports",
            "processing_steps",
            "material_records",
            "material_record_versions",
            "material_property_evidence",
            "material_evidence_sources",
            "material_evidence_review_events",
            "material_selection_assessments",
            "model_registry",
            "model_evaluations",
            "model_comparisons",
            "industry_registry",
            "capture_technology_registry",
            "process_sources",
            "gas_streams",
            "literature_reference_cases",
            "process_configurations",
            "process_scenarios",
            "calculation_runs",
            "scientific_parameter_records",
            "engineering_design_basis_versions",
            "mp8_adsorbent_candidates",
            "mp8_optimization_runs",
            "mp8_uncertainty_runs",
            "mp8_decision_reports",
            "ml_dataset_approvals",
            "ml_training_runs",
            "mp3_tea_runs",
            "mp3_carbon_runs",
            "mp3_energy_runs",
            "mp3_sensitivity_runs",
            "engineering_reference_records",
            "engineering_equation_sources",
            "engineering_equation_records",
            "engineering_equation_source_links",
            "ccus_process_synthesis_runs",
            "ccus_workflow_runs",
            "technology_screening_runs",
            "alembic_version",
        }.issubset(tables)
        assert "email" in {
            column["name"] for column in inspect(engine).get_columns("users")
        }
        assert "owner_id" in {
            column["name"] for column in inspect(engine).get_columns("projects")
        }
        assert {
            "material_family",
            "supported_technologies",
        }.issubset({column["name"] for column in inspect(engine).get_columns("material_records")})
        assert {
            "reviewed_by_user_id",
            "reviewed_at",
            "review_note",
            "source_record_id",
            "lifecycle_status",
            "conversion_validation_status",
            "pressure_basis",
            "gas_mixture_type",
            "derived_value",
        }.issubset({column["name"] for column in inspect(engine).get_columns("material_property_evidence")})
        assert {
            "storage_filename",
            "content_sha256",
            "structure",
        }.issubset(
            {column["name"] for column in inspect(engine).get_columns("datasets")}
        )
        assert "is_scientific_reviewer" in {
            column["name"] for column in inspect(engine).get_columns("users")
        }
        with engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT COUNT(*) FROM industry_registry"
            ).scalar_one() == 7
            assert connection.exec_driver_sql(
                "SELECT COUNT(*) FROM capture_technology_registry WHERE is_builtin = 1"
            ).scalar_one() == 1
        with Session(engine) as session:
            first_import = register_builtin_equation_catalog(session)
            session.commit()
            second_import = register_builtin_equation_catalog(session)
            session.commit()
            assert first_import == {"sources": 2, "equations": 4, "source_links": 4}
            assert second_import == {"sources": 0, "equations": 0, "source_links": 0}
            assert session.connection().exec_driver_sql(
                "SELECT COUNT(*) FROM engineering_equation_records"
            ).scalar_one() == len(EQUATIONS)
            assert session.connection().exec_driver_sql(
                "SELECT COUNT(*) FROM engineering_equation_sources"
            ).scalar_one() == len(SOURCES)
            catalog_records = equation_records_for_ids(
                session,
                [
                    "EQ-GAS-IDEAL-001",
                    "EQ-HFMC-CONTINUITY-001",
                    "EQ-HFMC-SPECIES-TRANSPORT-001",
                    "EQ-HFMC-REMOVAL-EFFICIENCY-001",
                ],
            )
            assert {record["equation_id"] for record in catalog_records} == {
                "EQ-GAS-IDEAL-001",
                "EQ-HFMC-CONTINUITY-001",
                "EQ-HFMC-SPECIES-TRANSPORT-001",
                "EQ-HFMC-REMOVAL-EFFICIENCY-001",
            }
            hfmc = next(
                record for record in catalog_records
                if record["equation_id"] == "EQ-HFMC-CONTINUITY-001"
            )
            assert hfmc["sources"][0]["source_location"].endswith("Equation (1).")
            assert hfmc["validation_status"] == [
                "SOURCE_VERIFIED",
                "REGISTERED",
                "FRONTEND_VISIBLE",
                "BLOCKED",
            ]
            species_transport = next(
                record for record in catalog_records
                if record["equation_id"] == "EQ-HFMC-SPECIES-TRANSPORT-001"
            )
            assert species_transport["formula"] == (
                "∂c_j/∂t + ∇·(-D_{j,L} ∇c_j) + u·∇c_j = R_j"
            )
            assert species_transport["sources"][0]["source_location"].endswith(
                "Equation (9)."
            )
            removal_efficiency = next(
                record for record in catalog_records
                if record["equation_id"] == "EQ-HFMC-REMOVAL-EFFICIENCY-001"
            )
            assert removal_efficiency["sources"][0]["source_location"].endswith(
                "Section 3.1."
            )
            assert "BLOCKED" in removal_efficiency["validation_status"]

        with Session(engine) as session:
            owner = User(email="migration@example.com", password_hash="test-hash")
            session.add(owner)
            session.commit()
            session.add(User(email="migration@example.com", password_hash="duplicate"))
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(
                Project(
                    owner_id=uuid4(),
                    name="Orphan",
                    description=None,
                    status="active",
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()

        command.downgrade(config, "base")
        tables_after_rollback = set(inspect(engine).get_table_names())
        assert "users" not in tables_after_rollback
        assert "projects" not in tables_after_rollback
        assert "datasets" not in tables_after_rollback
        assert "processed_datasets" not in tables_after_rollback
        assert "material_records" not in tables_after_rollback
        assert "material_property_evidence" not in tables_after_rollback
        assert "material_evidence_sources" not in tables_after_rollback
        assert "material_evidence_review_events" not in tables_after_rollback
        assert "material_selection_assessments" not in tables_after_rollback
        assert "model_registry" not in tables_after_rollback
        assert "industry_registry" not in tables_after_rollback
        assert "process_scenarios" not in tables_after_rollback
        assert "scientific_parameter_records" not in tables_after_rollback
        assert "engineering_design_basis_versions" not in tables_after_rollback
        assert "mp8_adsorbent_candidates" not in tables_after_rollback
        assert "mp8_optimization_runs" not in tables_after_rollback
        assert "mp8_uncertainty_runs" not in tables_after_rollback
        assert "mp8_decision_reports" not in tables_after_rollback
        assert "ml_dataset_approvals" not in tables_after_rollback
        assert "ml_training_runs" not in tables_after_rollback
        assert "mp3_tea_runs" not in tables_after_rollback
        assert "mp3_carbon_runs" not in tables_after_rollback
        assert "mp3_energy_runs" not in tables_after_rollback
        assert "mp3_sensitivity_runs" not in tables_after_rollback
        assert "technology_screening_runs" not in tables_after_rollback
        assert "engineering_equation_sources" not in tables_after_rollback
        assert "engineering_equation_records" not in tables_after_rollback
        assert "engineering_equation_source_links" not in tables_after_rollback
    finally:
        engine.dispose()
