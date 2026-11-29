import hashlib
import os
import secrets
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import delete, inspect, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings, get_settings
from backend.app.core.security import verify_password
from backend.app.db.session import make_engine
from backend.app.models.dataset import Dataset
from backend.app.models.ml import ModelComparison, ModelEvaluation, ModelRegistryEntry
from backend.app.models.pipeline import (
    DatasetValidationReport,
    MaterialRecord,
    ProcessedDataset,
    ProcessingStep,
)
from backend.app.models.process_design import (
    CaptureTechnologyRegistry,
    GasStream,
    LiteratureReferenceCase,
    ProcessConfiguration,
    ProcessScenario,
    ProcessSource,
)
from backend.app.models.project import Project
from backend.app.models.user import User
from fastapi import FastAPI


pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_POSTGRES_INTEGRATION") != "1",
    reason="Set RUN_POSTGRES_INTEGRATION=1 to opt into local PostgreSQL tests.",
)


@dataclass
class PostgresRuntime:
    settings: Settings
    engine: Engine
    session_factory: sessionmaker[Session]
    app: FastAPI
    user_ids: set[UUID] = field(default_factory=set)
    user_emails: set[str] = field(default_factory=set)


@pytest.fixture
def postgres_runtime(tmp_path: Path) -> Iterator[PostgresRuntime]:
    try:
        settings = get_settings().model_copy(
            update={"dataset_storage_dir": tmp_path / "postgres-datasets"}
        )
    except ValidationError as exc:
        fields = sorted({str(error["loc"][0]) for error in exc.errors()})
        pytest.fail(
            "Required local settings are missing or invalid: " + ", ".join(fields),
            pytrace=False,
        )

    try:
        url = make_url(settings.database_url)
    except ArgumentError as exc:
        pytest.fail(
            f"DATABASE_URL is invalid ({type(exc).__name__}); value suppressed.",
            pytrace=False,
        )

    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "localhost"
        or (url.port or 5432) != 5432
        or url.database != "carbonwise_ai"
        or url.username != "postgres"
        or not url.password
    ):
        pytest.fail(
            "Refusing integration tests: DATABASE_URL must target the configured "
            "local carbonwise_ai PostgreSQL database; connection details suppressed.",
            pytrace=False,
        )

    engine = make_engine(settings.database_url)
    try:
        with engine.connect() as connection:
            database, username, port = connection.execute(
                text("SELECT current_database(), current_user, inet_server_port()")
            ).one()
            tables = set(inspect(connection).get_table_names())
            revision = (
                connection.execute(text("SELECT version_num FROM alembic_version"))
                .scalar_one_or_none()
                if "alembic_version" in tables
                else None
            )
    except SQLAlchemyError as exc:
        engine.dispose()
        original = getattr(exc, "orig", None)
        sqlstate = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
        pytest.fail(
            f"PostgreSQL preflight failed ({type(exc).__name__}, "
            f"SQLSTATE {sqlstate or 'unavailable'}); credentials suppressed.",
            pytrace=False,
        )

    if (
        database != "carbonwise_ai"
        or username != "postgres"
        or port != 5432
        or                 revision != "20261125_05"
        or not {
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
            "alembic_version",
        }.issubset(tables)
    ):
        engine.dispose()
        pytest.fail(
            "PostgreSQL preflight found an unexpected database identity or schema; "
            "no test records were created.",
            pytrace=False,
        )

    from backend.app.main import create_app

    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    runtime = PostgresRuntime(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        app=create_app(settings, session_factory),
    )

    yield runtime

    if runtime.user_ids or runtime.user_emails:
        stored_filenames: list[str] = []
        artifact_filenames: list[str] = []
        try:
            with Session(engine) as session:
                user_ids = set(runtime.user_ids)
                if runtime.user_emails:
                    user_ids.update(
                        session.scalars(
                            select(User.id).where(User.email.in_(runtime.user_emails))
                        )
                    )
                if user_ids:
                    session.execute(
                        delete(ProcessScenario).where(
                            ProcessScenario.owner_id.in_(user_ids)
                        )
                    )
                    session.execute(
                        delete(ProcessConfiguration).where(
                            ProcessConfiguration.owner_id.in_(user_ids)
                        )
                    )
                    session.execute(
                        delete(GasStream).where(GasStream.owner_id.in_(user_ids))
                    )
                    session.execute(
                        delete(LiteratureReferenceCase).where(
                            LiteratureReferenceCase.owner_id.in_(user_ids)
                        )
                    )
                    session.execute(
                        delete(ProcessSource).where(
                            ProcessSource.owner_id.in_(user_ids)
                        )
                    )
                    session.execute(
                        delete(CaptureTechnologyRegistry).where(
                            CaptureTechnologyRegistry.owner_id.in_(user_ids)
                        )
                    )
                    stored_filenames = list(
                        session.scalars(
                            select(Dataset.storage_filename).where(
                                Dataset.owner_id.in_(user_ids)
                            )
                        )
                    )
                    processed_rows = list(
                        session.scalars(
                            select(ProcessedDataset).where(
                                ProcessedDataset.owner_id.in_(user_ids)
                            )
                        )
                    )
                    artifact_filenames = [
                        processed.artifact_filename for processed in processed_rows
                    ]
                    processed_ids = [processed.id for processed in processed_rows]
                    session.execute(
                        delete(MaterialRecord).where(MaterialRecord.owner_id.in_(user_ids))
                    )
                    if processed_ids:
                        session.execute(
                            delete(DatasetValidationReport).where(
                                DatasetValidationReport.processed_dataset_id.in_(processed_ids)
                            )
                        )
                        session.execute(
                            delete(ProcessingStep).where(
                                ProcessingStep.processed_dataset_id.in_(processed_ids)
                            )
                        )
                    session.execute(
                        delete(ProcessedDataset).where(
                            ProcessedDataset.owner_id.in_(user_ids)
                        )
                    )
                    session.execute(delete(Dataset).where(Dataset.owner_id.in_(user_ids)))
                    session.execute(
                        delete(Project).where(Project.owner_id.in_(user_ids))
                    )
                    model_ids = list(
                        session.scalars(
                            select(ModelRegistryEntry.id).where(
                                ModelRegistryEntry.created_by_user_id.in_(user_ids)
                            )
                        )
                    )
                    session.execute(
                        delete(ModelComparison).where(
                            ModelComparison.created_by_user_id.in_(user_ids)
                        )
                    )
                    if model_ids:
                        session.execute(
                            delete(ModelEvaluation).where(
                                ModelEvaluation.model_id.in_(model_ids)
                            )
                        )
                    session.execute(
                        delete(ModelRegistryEntry).where(
                            ModelRegistryEntry.created_by_user_id.in_(user_ids)
                        )
                    )
                    session.execute(delete(User).where(User.id.in_(user_ids)))
                    session.commit()
                    remaining = session.scalar(
                        select(User.id).where(User.id.in_(user_ids)).limit(1)
                    )
                else:
                    remaining = None
                if remaining is not None:
                    pytest.fail(
                        "PostgreSQL test cleanup left a test-owned account behind.",
                        pytrace=False,
                    )
        except SQLAlchemyError as exc:
            original = getattr(exc, "orig", None)
            sqlstate = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
            pytest.fail(
                f"PostgreSQL test cleanup failed ({type(exc).__name__}, "
                f"SQLSTATE {sqlstate or 'unavailable'}); credentials suppressed.",
                pytrace=False,
            )
        storage_root = settings.dataset_storage_dir.resolve()
        for filename in stored_filenames:
            path = (storage_root / filename).resolve()
            if path.parent == storage_root and path.is_file():
                path.unlink()
        processed_root = (storage_root / "processed").resolve()
        for filename in artifact_filenames:
            path = (processed_root / filename).resolve()
            if path.parent == processed_root and path.is_file():
                path.unlink()
    engine.dispose()


def obtain_csrf_token(client: TestClient) -> str:
    response = client.get("/api/auth/csrf")
    if response.status_code != 200:
        pytest.fail(
            f"Could not initialize CSRF for integration test (HTTP {response.status_code}).",
            pytrace=False,
        )
    return response.json()["csrf_token"]


def register_and_login(
    client: TestClient,
    runtime: PostgresRuntime,
) -> tuple[dict[str, str], str, str]:
    email = f"cw_pg_it_{uuid4().hex}@example.com"
    password = secrets.token_urlsafe(32)
    registration = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": obtain_csrf_token(client)},
        json={"email": email, "password": password},
    )
    if registration.status_code != 201:
        pytest.fail(
            f"PostgreSQL test account registration failed "
            f"(HTTP {registration.status_code}); response suppressed.",
            pytrace=False,
        )
    runtime.user_emails.add(email)
    user = registration.json()
    runtime.user_ids.add(UUID(user["id"]))

    with Session(runtime.engine) as session:
        stored_user = session.get(User, UUID(user["id"]))
        if (
            stored_user is None
            or stored_user.password_hash == password
            or not verify_password(password, stored_user.password_hash)
        ):
            pytest.fail(
                "Registration did not persist a valid password hash; values suppressed.",
                pytrace=False,
            )

    login = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": obtain_csrf_token(client)},
        json={"email": email, "password": password},
    )
    if login.status_code != 200:
        pytest.fail(
            f"PostgreSQL test account login failed (HTTP {login.status_code}); "
            "response suppressed.",
            pytrace=False,
        )
    return login.json()["user"], password, login.json()["csrf_token"]


def test_postgres_user_registration_and_login(postgres_runtime: PostgresRuntime):
    with TestClient(postgres_runtime.app) as client:
        user, _password, _csrf = register_and_login(client, postgres_runtime)
        assert user["status"] == "active"
        assert client.get("/api/auth/me").json()["id"] == user["id"]


def test_postgres_project_crud(postgres_runtime: PostgresRuntime):
    with TestClient(postgres_runtime.app) as client:
        _user, _password, csrf_token = register_and_login(client, postgres_runtime)
        created = client.post(
            "/api/projects",
            headers={"X-CSRF-Token": csrf_token},
            json={"name": "PostgreSQL integration project", "description": "Test-owned"},
        )
        if created.status_code == 201:
            project_id = created.json()["id"]
        else:
            pytest.fail(
                f"PostgreSQL project creation failed (HTTP {created.status_code}); "
                "response suppressed.",
                pytrace=False,
            )

        assert created.json()["owner_id"] == _user["id"]
        listed = client.get("/api/projects")
        assert listed.status_code == 200
        assert [project["id"] for project in listed.json()] == [project_id]

        retrieved = client.get(f"/api/projects/{project_id}")
        assert retrieved.status_code == 200
        assert retrieved.json()["name"] == "PostgreSQL integration project"

        updated = client.patch(
            f"/api/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_token},
            json={"name": "Updated PostgreSQL project", "description": "Updated"},
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Updated PostgreSQL project"
        assert updated.json()["description"] == "Updated"

        deleted = client.delete(
            f"/api/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_token},
        )
        assert deleted.status_code == 204
        assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_postgres_project_owner_isolation(postgres_runtime: PostgresRuntime):
    with TestClient(postgres_runtime.app) as client_a, TestClient(
        postgres_runtime.app
    ) as client_b:
        user_a, _password_a, csrf_a = register_and_login(client_a, postgres_runtime)
        _user_b, _password_b, csrf_b = register_and_login(client_b, postgres_runtime)
        created = client_a.post(
            "/api/projects",
            headers={"X-CSRF-Token": csrf_a},
            json={"name": "Private PostgreSQL project"},
        )
        if created.status_code != 201:
            pytest.fail(
                f"PostgreSQL project setup failed (HTTP {created.status_code}); "
                "response suppressed.",
                pytrace=False,
            )
        project_id = created.json()["id"]
        assert created.json()["owner_id"] == user_a["id"]

        assert client_b.get("/api/projects").json() == []
        assert client_b.get(f"/api/projects/{project_id}").status_code == 404
        assert client_b.patch(
            f"/api/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_b},
            json={"name": "Unauthorized edit"},
        ).status_code == 404
        assert client_b.delete(
            f"/api/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_b},
        ).status_code == 404
        assert client_a.get(f"/api/projects/{project_id}").status_code == 200


def test_postgres_dataset_upload_preview_and_owner_isolation(
    postgres_runtime: PostgresRuntime,
):
    with TestClient(postgres_runtime.app) as owner, TestClient(
        postgres_runtime.app
    ) as other_user:
        _owner, _password, owner_csrf = register_and_login(owner, postgres_runtime)
        _other, _other_password, other_csrf = register_and_login(
            other_user, postgres_runtime
        )
        created = owner.post(
            "/api/projects",
            headers={"X-CSRF-Token": owner_csrf},
            json={"name": "PostgreSQL dataset project"},
        )
        assert created.status_code == 201
        project_id = created.json()["id"]
        content = b"record,value\nA,1.5\nB,2.0\n"
        uploaded = owner.post(
            f"/api/projects/{project_id}/datasets",
            headers={"X-CSRF-Token": owner_csrf},
            files={"file": ("integration.csv", content, "text/csv")},
        )
        if uploaded.status_code != 201:
            pytest.fail(
                f"PostgreSQL dataset upload failed (HTTP {uploaded.status_code}); "
                "response suppressed.",
                pytrace=False,
            )

        dataset_id = UUID(uploaded.json()["id"])
        preview = owner.get(f"/api/datasets/{dataset_id}/preview")
        assert preview.status_code == 200
        assert preview.json()["row_count"] == 2
        assert preview.json()["column_count"] == 2
        assert preview.json()["columns"][1]["detected_type"] == "number"

        with Session(postgres_runtime.engine) as session:
            dataset = session.get(Dataset, dataset_id)
            assert dataset is not None
            stored_path = (
                postgres_runtime.settings.dataset_storage_dir / dataset.storage_filename
            )
            assert stored_path.read_bytes() == content

        assert other_user.get(
            f"/api/projects/{project_id}/datasets"
        ).status_code == 404
        assert other_user.get(f"/api/datasets/{dataset_id}").status_code == 404
        assert other_user.get(f"/api/datasets/{dataset_id}/preview").status_code == 404
        assert other_user.delete(
            f"/api/datasets/{dataset_id}",
            headers={"X-CSRF-Token": other_csrf},
        ).status_code == 404

        deleted = owner.delete(
            f"/api/datasets/{dataset_id}",
            headers={"X-CSRF-Token": owner_csrf},
        )
        assert deleted.status_code == 204
        assert not stored_path.exists()


def test_postgres_scientific_pipeline_materials_and_owner_isolation(
    postgres_runtime: PostgresRuntime,
):
    with TestClient(postgres_runtime.app) as owner, TestClient(
        postgres_runtime.app
    ) as other_user:
        owner_user, _password, owner_csrf = register_and_login(owner, postgres_runtime)
        _other_user, _other_password, other_csrf = register_and_login(
            other_user, postgres_runtime
        )
        project = owner.post(
            "/api/projects",
            headers={"X-CSRF-Token": owner_csrf},
            json={"name": "PostgreSQL scientific pipeline test"},
        )
        assert project.status_code == 201
        project_id = project.json()["id"]
        source_bytes = b"sample,area,note\nA,10.00,\nB,bad,kept\n"
        uploaded = owner.post(
            f"/api/projects/{project_id}/datasets",
            headers={"X-CSRF-Token": owner_csrf},
            files={"file": ("synthetic-integration.csv", source_bytes, "text/csv")},
        )
        assert uploaded.status_code == 201
        dataset_id = uploaded.json()["id"]

        processed_response = owner.post(
            f"/api/projects/{project_id}/datasets/{dataset_id}/processing-versions",
            headers={"X-CSRF-Token": owner_csrf},
            json={
                "mappings": [
                    {
                        "source_column_index": 1,
                        "source_column_name": "area",
                        "meaning_label": "Synthetic test area",
                        "role": "material_property",
                        "expected_type": "numeric",
                        "data_classification": "user_input",
                        "unit": "test-unit",
                        "unit_source": "Synthetic integration fixture",
                        "source_reference": None,
                    }
                ]
            },
        )
        assert processed_response.status_code == 201
        processed = processed_response.json()
        assert processed["source_sha256"]
        assert processed["status"] == "completed_with_warnings"
        report_response = owner.get(
            f"/api/processed-datasets/{processed['id']}/validation-report"
        )
        assert report_response.status_code == 200
        assert report_response.json()["report"]["scientifically_verified"] is False
        assert report_response.json()["report"]["mappings"][0]["invalid_value_count"] == 1

        with Session(postgres_runtime.engine) as session:
            stored_dataset = session.get(Dataset, UUID(dataset_id))
            stored_processed = session.get(ProcessedDataset, UUID(processed["id"]))
            assert stored_dataset is not None
            assert stored_processed is not None
            original_path = (
                postgres_runtime.settings.dataset_storage_dir
                / stored_dataset.storage_filename
            )
            derived_path = (
                postgres_runtime.settings.dataset_storage_dir
                / "processed"
                / stored_processed.artifact_filename
            )
            assert original_path.read_bytes() == source_bytes
            assert derived_path.is_file()
            assert hashlib.sha256(original_path.read_bytes()).hexdigest() == processed["source_sha256"]

        material = owner.post(
            f"/api/processed-datasets/{processed['id']}/materials",
            headers={"X-CSRF-Token": owner_csrf},
            json={
                "source_row_number": 2,
                "material_name": "Synthetic material row",
                "mapping_confirmed": True,
            },
        )
        assert material.status_code == 201
        material_id = material.json()["id"]
        assert material.json()["source_row_number"] == 2
        assert material.json()["properties"][0]["value"] == "10.00"
        assert material.json()["properties"][0]["unit"] == "test-unit"

        manual_material = owner.post(
            f"/api/projects/{project_id}/materials",
            headers={"X-CSRF-Token": owner_csrf},
            json={
                "name": "Synthetic manual record",
                "description": "Software integration test data only",
                "properties": [
                    {
                        "label": "Unconverted test value",
                        "value": "5.0",
                        "is_quantitative": True,
                        "unit": None,
                        "unit_source": None,
                        "classification": "user_input",
                        "provenance": "Synthetic integration fixture",
                    }
                ],
                "source_reference": None,
            },
        )
        assert manual_material.status_code == 201
        manual_id = manual_material.json()["id"]
        assert manual_material.json()["warnings"] == [
            "Unconverted test value has no stated unit."
        ]

        updated = owner.patch(
            f"/api/materials/{manual_id}",
            headers={"X-CSRF-Token": owner_csrf},
            json={"name": "Synthetic revised record"},
        )
        assert updated.status_code == 200
        assert updated.json()["version"] == 2
        assert owner.get(f"/api/materials/{manual_id}/versions").status_code == 200
        assert owner.get(f"/api/projects/{project_id}/materials").status_code == 200

        other_project = other_user.post(
            "/api/projects",
            headers={"X-CSRF-Token": other_csrf},
            json={"name": "Other integration test project"},
        )
        assert other_project.status_code == 201
        other_project_id = other_project.json()["id"]
        assert other_user.get(
            f"/api/projects/{other_project_id}/datasets/{dataset_id}/processing-versions"
        ).status_code == 404
        assert other_user.get(
            f"/api/processed-datasets/{processed['id']}"
        ).status_code == 404
        assert other_user.get(f"/api/materials/{material_id}").status_code == 404
        assert other_user.patch(
            f"/api/materials/{material_id}",
            headers={"X-CSRF-Token": other_csrf},
            json={"name": "Unauthorized edit"},
        ).status_code == 404
        assert other_user.delete(
            f"/api/materials/{material_id}",
            headers={"X-CSRF-Token": other_csrf},
        ).status_code == 404
        assert owner.get(f"/api/materials/{material_id}").status_code == 200

        deleted = owner.delete(
            f"/api/materials/{manual_id}",
            headers={"X-CSRF-Token": owner_csrf},
        )
        assert deleted.status_code == 204
        assert owner.get(f"/api/materials/{manual_id}").status_code == 404
        assert owner.get(f"/api/materials/{material_id}").status_code == 200

        assert owner_user["id"] != other_user.get("/api/auth/me").json()["id"]


def test_postgres_process_designer_records_and_owner_isolation(
    postgres_runtime: PostgresRuntime,
):
    with TestClient(postgres_runtime.app) as owner, TestClient(
        postgres_runtime.app
    ) as other_user:
        owner_info, _password, owner_csrf = register_and_login(owner, postgres_runtime)
        _other_info, _other_password, other_csrf = register_and_login(
            other_user, postgres_runtime
        )
        project = owner.post(
            "/api/projects",
            headers={"X-CSRF-Token": owner_csrf},
            json={"name": "PostgreSQL process designer integration"},
        )
        assert project.status_code == 201
        project_id = project.json()["id"]
        other_project = other_user.post(
            "/api/projects",
            headers={"X-CSRF-Token": other_csrf},
            json={"name": "PostgreSQL process isolation integration"},
        )
        assert other_project.status_code == 201
        other_project_id = other_project.json()["id"]

        industries = owner.get("/api/process/industries")
        assert industries.status_code == 200
        assert len(industries.json()) == 7
        technologies = owner.get(
            f"/api/process/projects/{project_id}/technologies"
        )
        assert technologies.status_code == 200
        assert any(
            item["code"] == "amine-impregnated-solid-adsorbents"
            for item in technologies.json()
        )

        source = owner.post(
            f"/api/process/projects/{project_id}/sources",
            headers={"X-CSRF-Token": owner_csrf},
            json={
                "industry_code": "steel",
                "name": "Synthetic PostgreSQL source",
                "source_category": "Integration test input",
            },
        )
        assert source.status_code == 201, source.text
        stream = owner.post(
            f"/api/process/projects/{project_id}/gas-streams",
            headers={"X-CSRF-Token": owner_csrf},
            json={
                "industry_code": "steel",
                "source_id": source.json()["id"],
                "name": "Synthetic PostgreSQL gas stream",
                "composition_basis": "unknown",
                "components": [
                    {
                        "component_code": "co2",
                        "value": "42",
                        "unit": "test-only unit",
                    }
                ],
            },
        )
        assert stream.status_code == 201, stream.text
        assert stream.json()["components"][0]["value"] == "42"
        assert stream.json()["components"][0]["unit"] == "test-only unit"

        scenario = owner.post(
            f"/api/process/projects/{project_id}/scenarios",
            headers={"X-CSRF-Token": owner_csrf},
            json={
                "name": "Incomplete PostgreSQL scenario",
                "industry_code": "steel",
                "source_id": source.json()["id"],
                "gas_stream_id": stream.json()["id"],
                "technology_code": "amine-impregnated-solid-adsorbents",
                "notes": "Synthetic PostgreSQL integration test record.",
            },
        )
        assert scenario.status_code == 201, scenario.text
        scenario_id = scenario.json()["id"]
        assert scenario.json()["validation_report"]["completeness"] == "incomplete"
        assert other_user.get(
            f"/api/process/projects/{other_project_id}/scenarios/{scenario_id}"
        ).status_code == 404
        assert other_user.post(
            f"/api/process/projects/{other_project_id}/scenarios",
            headers={"X-CSRF-Token": other_csrf},
            json={
                "name": "Unauthorized PostgreSQL scenario",
                "industry_code": "steel",
                "source_id": source.json()["id"],
                "technology_code": "amine-impregnated-solid-adsorbents",
            },
        ).status_code == 404
        assert owner.get(
            f"/api/process/projects/{project_id}/scenarios/{scenario_id}"
        ).status_code == 200

        with Session(postgres_runtime.engine) as session:
            owner_id = UUID(owner_info["id"])
            assert session.scalar(
                select(ProcessScenario.id).where(
                    ProcessScenario.owner_id == owner_id,
                    ProcessScenario.id == UUID(scenario_id),
                )
            ) is not None
