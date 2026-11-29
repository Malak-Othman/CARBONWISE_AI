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
            "alembic_version",
        }.issubset(tables)
        assert "email" in {
            column["name"] for column in inspect(engine).get_columns("users")
        }
        assert "owner_id" in {
            column["name"] for column in inspect(engine).get_columns("projects")
        }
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
    finally:
        engine.dispose()
