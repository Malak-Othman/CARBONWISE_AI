from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.main import create_app
from backend.app.models.process_design import CaptureTechnologyRegistry, IndustryRegistry

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MASTER_WORKBOOK = PROJECT_ROOT / "industrial_data" / "CARBONWISE_MASTER_ENGINEERING_DATABASE.xlsx"
BENCHMARK_WORKBOOK = PROJECT_ROOT / "industrial_data" / "CO2_Capture_Verified_Benchmark_Data (1).xlsx"
SUPPLEMENTARY_JSON = PROJECT_ROOT / "data" / "supplementary" / "Cement_Benchmark_Supplementary_Test_Data.json"


@pytest.fixture
def e2e_context(tmp_path):
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with session_factory() as session:
        session.add(IndustryRegistry(code="cement", name="Cement", display_order=1))
        session.add(
            CaptureTechnologyRegistry(
                code="amine-impregnated-solid-adsorbents",
                name="Amine-impregnated solid adsorbents",
                description="Built-in solid-adsorbent technology.",
                is_builtin=True,
                project_id=None,
                owner_id=None,
            )
        )
        session.commit()
    settings = Settings(
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret="e" * 32,
        dataset_storage_dir=tmp_path / "e2e-datasets",
    )
    app = create_app(settings=settings, session_factory=session_factory)
    return app, session_factory


def _register_and_login(client: TestClient, email: str) -> str:
    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    reg = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert login.status_code == 200, login.text
    return login.json()["csrf_token"]


def test_real_user_e2e_master_benchmark_json_and_isolation(e2e_context):
    app, _session_factory = e2e_context
    client_a = TestClient(app)
    csrf_a = _register_and_login(client_a, "engineer.a@example.com")

    # 1. Master Engineering Database E2E
    proj_master = client_a.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf_a},
        json={"name": "Master Cement Study", "description": "Real upload audit"},
    )
    assert proj_master.status_code == 201, proj_master.text
    pid_master = proj_master.json()["id"]

    up_master = client_a.post(
        f"/api/projects/{pid_master}/datasets",
        headers={"X-CSRF-Token": csrf_a},
        files={
            "file": (
                MASTER_WORKBOOK.name,
                MASTER_WORKBOOK.read_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert up_master.status_code == 201, up_master.text
    ds_master = up_master.json()

    streams = client_a.get(f"/api/process/projects/{pid_master}/gas-streams").json()
    assert len(streams) >= 1
    assert any(s["composition_basis"] == "wet" for s in streams)

    imp_master = client_a.post(
        f"/api/projects/{pid_master}/datasets/{ds_master['id']}/engineering-import",
        headers={"X-CSRF-Token": csrf_a},
        json={"expected_content_sha256": ds_master["content_sha256"]},
    )
    assert imp_master.status_code == 201, imp_master.text
    assert len(imp_master.json()["scenarios"]) == 5

    wf_master = client_a.post(
        f"/api/process/projects/{pid_master}/workflow/run",
        headers={"X-CSRF-Token": csrf_a},
    )
    assert wf_master.status_code == 200, wf_master.text
    wf_json = wf_master.json()
    assert wf_json["status"] == "completed_with_warnings"
    assert wf_json["blocking_reasons"] == []
    stage_statuses = {st["name"]: st["status"] for st in wf_json["stages"]}
    assert stage_statuses["scenario_comparison"] == "completed"
    assert stage_statuses["engineering_reports"].startswith("completed")

    energy_runs = client_a.get(f"/api/mp8/projects/{pid_master}/energy-runs").json()
    carbon_runs = client_a.get(f"/api/mp8/projects/{pid_master}/carbon-runs").json()
    tea_runs = client_a.get(f"/api/mp8/projects/{pid_master}/tea-runs").json()
    model_runs = client_a.get(f"/api/process/projects/{pid_master}/engineering-model-runs").json()
    assert energy_runs and energy_runs[0]["status"] == "ready"
    assert carbon_runs and carbon_runs[0]["status"] == "ready"
    assert tea_runs and tea_runs[0]["status"] == "ready"
    assert len(model_runs) == 5
    assert model_runs[0]["outputs"]["annual_captured_tonnes"] > 1_400_000

    scen_id = imp_master.json()["scenarios"][0]["id"]
    pdf_resp = client_a.get(f"/api/reports/projects/{pid_master}/scenarios/{scen_id}/export?format=pdf")
    xlsx_resp = client_a.get(f"/api/reports/projects/{pid_master}/scenarios/{scen_id}/export?format=xlsx")
    assert pdf_resp.status_code == 200 and len(pdf_resp.content) > 500
    assert xlsx_resp.status_code == 200 and len(xlsx_resp.content) > 500

    # Uploading a JSON dataset marks prior project model runs stale and preserves JSON upload cleanly
    up_json = client_a.post(
        f"/api/projects/{pid_master}/datasets",
        headers={"X-CSRF-Token": csrf_a},
        files={
            "file": (
                SUPPLEMENTARY_JSON.name,
                SUPPLEMENTARY_JSON.read_bytes(),
                "application/json",
            )
        },
    )
    assert up_json.status_code == 201, up_json.text
    assert up_json.json()["file_format"] == "json"
    stale_runs = client_a.get(f"/api/process/projects/{pid_master}/engineering-model-runs").json()
    assert all(r["is_stale"] is True for r in stale_runs)

    # 2. Verified Benchmark Workbook E2E
    proj_bench = client_a.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf_a},
        json={"name": "Benchmark Cement Study", "description": "Benchmark upload"},
    )
    pid_bench = proj_bench.json()["id"]
    up_bench = client_a.post(
        f"/api/projects/{pid_bench}/datasets",
        headers={"X-CSRF-Token": csrf_a},
        files={
            "file": (
                BENCHMARK_WORKBOOK.name,
                BENCHMARK_WORKBOOK.read_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert up_bench.status_code == 201, up_bench.text
    imp_bench = client_a.post(
        f"/api/projects/{pid_bench}/datasets/{up_bench.json()['id']}/engineering-import",
        headers={"X-CSRF-Token": csrf_a},
        json={"expected_content_sha256": up_bench.json()["content_sha256"]},
    )
    assert imp_bench.status_code == 201, imp_bench.text
    wf_bench = client_a.post(
        f"/api/process/projects/{pid_bench}/workflow/run",
        headers={"X-CSRF-Token": csrf_a},
    )
    assert wf_bench.status_code == 200, wf_bench.text
    assert wf_bench.json()["status"] == "completed_with_warnings"
    assert wf_bench.json()["blocking_reasons"] == []
    assert client_a.get(f"/api/mp8/projects/{pid_bench}/tea-runs").json()[0]["status"] == "ready"
    bench_models = client_a.get(f"/api/process/projects/{pid_bench}/engineering-model-runs").json()
    assert bench_models[0]["model_id"] == "TSA-CONFIG-1"
    assert bench_models[0]["status"] == "preliminary"

    # 3. Cross-user isolation
    client_b = TestClient(app)
    _register_and_login(client_b, "engineer.b@example.com")
    assert client_b.get(f"/api/projects/{pid_master}").status_code == 404
    assert client_b.get(f"/api/projects/{pid_master}/datasets").status_code == 404
    assert client_b.get(f"/api/mp8/projects/{pid_master}/tea-runs").status_code == 404
    assert client_b.get(f"/api/reports/projects/{pid_master}/scenarios/{scen_id}/export?format=pdf").status_code == 404
