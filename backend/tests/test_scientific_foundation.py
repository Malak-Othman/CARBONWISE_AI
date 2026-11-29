import csv
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import make_engine
from backend.app.main import create_app
from backend.app.models.user import User


@pytest.fixture
def scientific_context(tmp_path: Path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'scientific-foundation.sqlite3'}"
    engine = make_engine(database_url)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        database_url=database_url,
        jwt_secret_key=SecretStr("test-only-" + "x" * 48),
        access_token_minutes=15,
        cookie_secure=False,
        cors_origins=["http://testserver"],
        dataset_storage_dir=tmp_path / "private-scientific-test-files",
    )
    app = create_app(settings, session_factory)
    with TestClient(app) as client:
        yield client, session_factory
    engine.dispose()


def _csrf(client: TestClient) -> str:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _register(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": _csrf(client)},
        json={"email": email, "password": "secure test password 123"},
    )
    assert response.status_code == 201
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": _csrf(client)},
        json={"email": email, "password": "secure test password 123"},
    )
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _create_project(client: TestClient, csrf: str) -> str:
    response = client.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Scientific foundation test"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_parameter_is_unverified_until_direct_source_review(scientific_context):
    client, session_factory = scientific_context
    csrf = _register(client, "scientific-owner@example.com")
    project_id = _create_project(client, csrf)
    create_response = client.post(
        f"/api/projects/{project_id}/scientific-parameters",
        headers={"X-CSRF-Token": csrf},
        json={
            "parameter_name": "adsorption capacity",
            "value": "2.4",
            "value_type": "numeric",
            "unit": "mmol/g",
            "source_classification": "experimental_literature",
            "source_doi": "10.0000/example",
            "source_location": "Table 2",
            "acquisition_method": "Reported gravimetric measurement",
            "confidence": "unassessed",
        },
    )
    assert create_response.status_code == 201, create_response.text
    record = create_response.json()
    assert record["verification_status"] == "literature_derived"
    assert record["review_status"] == "pending"

    with session_factory() as session:
        owner = session.scalar(
            select(User).where(User.email == "scientific-owner@example.com")
        )
        assert owner is not None
        owner.is_scientific_reviewer = True
        session.commit()

    review_response = client.post(
        f"/api/projects/{project_id}/scientific-parameters/{record['id']}/review",
        headers={"X-CSRF-Token": csrf},
        json={
            "decision": "verified",
            "reviewer_note": "Checked the reported result and conditions against the source.",
            "confidence": "medium",
        },
    )
    assert review_response.status_code == 200, review_response.text
    assert review_response.json()["verification_status"] == "verified"
    assert review_response.json()["review_status"] == "approved"


def test_design_basis_versions_are_immutable_and_owner_scoped(scientific_context):
    client, _ = scientific_context
    csrf = _register(client, "basis-owner@example.com")
    project_id = _create_project(client, csrf)

    initial = client.get(f"/api/projects/{project_id}/engineering-design-basis")
    assert initial.status_code == 200
    assert initial.json()["latest"] is None

    first = client.post(
        f"/api/projects/{project_id}/engineering-design-basis/versions",
        headers={"X-CSRF-Token": csrf},
        json={
            "base_version": None,
            "sections": {
                "process_definition": {
                    "process_objective": {
                        "value": "Capture CO2 from flue gas",
                        "unit": None,
                        "status": "unverified",
                        "required": True,
                        "source_classification": "user_provided",
                        "source_reference": "Project design brief",
                        "acquisition_method": "Owner-provided design objective",
                        "acquisition_status": "acquired",
                    }
                }
            },
        },
    )
    assert first.status_code == 201, first.text
    assert first.json()["version"] == 1
    assert first.json()["missing_required_count"] > 0

    second = client.post(
        f"/api/projects/{project_id}/engineering-design-basis/versions",
        headers={"X-CSRF-Token": csrf},
        json={"base_version": 1, "sections": {}},
    )
    assert second.status_code == 201, second.text
    assert second.json()["version"] == 2
    assert (
        second.json()["sections"]["process_definition"]["process_objective"]["value"]
        == "Capture CO2 from flue gas"
    )

    stale = client.post(
        f"/api/projects/{project_id}/engineering-design-basis/versions",
        headers={"X-CSRF-Token": csrf},
        json={"base_version": 1, "sections": {}},
    )
    assert stale.status_code == 409

    gaps = client.get(f"/api/projects/{project_id}/data-gaps")
    assert gaps.status_code == 200
    assert gaps.json()["design_basis_version"] == 2
    assert gaps.json()["total_gaps"] > 0

    _register(client, "other-owner@example.com")
    private = client.get(f"/api/projects/{project_id}/engineering-design-basis")
    assert private.status_code == 404


def test_acquisition_import_rejects_duplicate_and_inconsistent_experiment_rows(
    scientific_context,
):
    client, _ = scientific_context
    csrf = _register(client, "acquisition-owner@example.com")
    project_id = _create_project(client, csrf)
    template = client.get(
        f"/api/projects/{project_id}/scientific-parameter-templates/adsorption_experiment"
    )
    assert template.status_code == 200
    headers = next(csv.reader(io.StringIO(template.text)))

    duplicate_rows = [
        {
            "record_id": "exp-1",
            "parameter_name": "uptake",
            "value": "2.4",
            "value_type": "numeric",
            "unit": "mmol/g",
            "source_classification": "experimental_literature",
            "source_doi": "10.0000/example",
            "source_location": "Table 2",
            "acquisition_method": "Gravimetric measurement",
            "experiment_id": "exp-1",
            "adsorbent_id": "material-1",
            "adsorption_temperature_value": "25",
            "adsorption_temperature_unit": "degC",
            "adsorption_pressure_value": "101",
            "adsorption_pressure_unit": "kPa",
            "co2_concentration": "0.15",
            "co2_concentration_basis": "dry",
        },
        {
            "record_id": "exp-1",
            "parameter_name": "uptake",
            "value": "2.5",
            "value_type": "numeric",
            "unit": "mmol/g",
            "source_classification": "experimental_literature",
            "source_doi": "10.0000/example",
            "source_location": "Table 2",
            "acquisition_method": "Gravimetric measurement",
            "experiment_id": "exp-1",
            "adsorbent_id": "material-1",
            "adsorption_temperature_value": "25",
            "adsorption_temperature_unit": "degC",
            "adsorption_pressure_value": "101",
            "adsorption_pressure_unit": "kPa",
            "co2_concentration": "0.15",
            "co2_concentration_basis": "dry",
        },
    ]
    duplicate_csv = io.StringIO()
    writer = csv.DictWriter(duplicate_csv, fieldnames=headers)
    writer.writeheader()
    writer.writerows(duplicate_rows)
    duplicate_response = client.post(
        f"/api/projects/{project_id}/scientific-parameters/import",
        headers={"X-CSRF-Token": csrf},
        json={
            "template_name": "adsorption_experiment",
            "csv_content": duplicate_csv.getvalue(),
        },
    )
    assert duplicate_response.status_code == 422

    duplicate_rows[1]["parameter_name"] = "regenerated uptake"
    duplicate_rows[1]["adsorption_temperature_value"] = "35"
    inconsistent_csv = io.StringIO()
    writer = csv.DictWriter(inconsistent_csv, fieldnames=headers)
    writer.writeheader()
    writer.writerows(duplicate_rows)
    inconsistent_response = client.post(
        f"/api/projects/{project_id}/scientific-parameters/import",
        headers={"X-CSRF-Token": csrf},
        json={
            "template_name": "adsorption_experiment",
            "csv_content": inconsistent_csv.getvalue(),
        },
    )
    assert inconsistent_response.status_code == 422

    valid_csv = io.StringIO()
    writer = csv.DictWriter(valid_csv, fieldnames=headers)
    writer.writeheader()
    writer.writerow(duplicate_rows[0])
    csv_content = valid_csv.getvalue()
    imported = client.post(
        f"/api/projects/{project_id}/scientific-parameters/import",
        headers={"X-CSRF-Token": csrf},
        json={
            "template_name": "adsorption_experiment",
            "csv_content": csv_content,
        },
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["imported_count"] == 1
    repeated = client.post(
        f"/api/projects/{project_id}/scientific-parameters/import",
        headers={"X-CSRF-Token": csrf},
        json={
            "template_name": "adsorption_experiment",
            "csv_content": csv_content,
        },
    )
    assert repeated.status_code == 409


def test_scientific_values_reject_nonfinite_and_implausible_composition(scientific_context):
    client, _ = scientific_context
    csrf = _register(client, "validation-owner@example.com")
    project_id = _create_project(client, csrf)
    nonfinite = client.post(
        f"/api/projects/{project_id}/scientific-parameters",
        headers={"X-CSRF-Token": csrf},
        json={
            "parameter_name": "invalid numeric",
            "value": "NaN",
            "value_type": "numeric",
            "unit": "kg",
            "source_classification": "user_provided",
            "acquisition_method": "User-entered test value",
        },
    )
    assert nonfinite.status_code == 422

    invalid_composition = client.post(
        f"/api/projects/{project_id}/engineering-design-basis/versions",
        headers={"X-CSRF-Token": csrf},
        json={
            "base_version": None,
            "sections": {
                "feed_gas": {
                    "co2_concentration": {
                        "value": "1.2",
                        "unit": "fraction",
                        "status": "measured",
                        "required": True,
                        "source_classification": "industrial_measurement",
                        "source_reference": "Test source record",
                        "source_location": "Sample 1",
                        "acquisition_method": "Gas chromatography",
                    }
                }
            },
        },
    )
    assert invalid_composition.status_code == 422


def test_phase4_validation_api_exposes_blocked_ml_and_lineage(scientific_context):
    client, _ = scientific_context
    csrf = _register(client, "phase4-owner@example.com")
    project_id = _create_project(client, csrf)
    report = client.get(f"/api/scientific-validation/report")
    assert report.status_code == 200
    body = report.json()
    assert body["scientifically_validated"] is False
    assert body["dataset"]["counts"]["modeling_rows"] == 1241
    assert body["dataset"]["counts"]["doi_groups"] == 50
    assert body["ml_governance"]["model_training"] == "blocked"

    registry = client.get("/api/scientific-validation/parameter-registry")
    assert registry.status_code == 200
    assert registry.json()["parameter_count"] >= 19

    literature = client.get("/api/scientific-validation/literature")
    assert literature.status_code == 200
    assert literature.json()["verified_sources"][0]["doi"] == "10.1016/j.micromeso.2015.01.044"


def test_phase5_status_and_exploratory_prediction_api(scientific_context):
    client, _ = scientific_context
    csrf = _register(client, "phase5-owner@example.com")
    project_id = _create_project(client, csrf)

    status_response = client.get("/api/ml/phase5/status")
    assert status_response.status_code == 200
    status_body = status_response.json()
    assert status_body["status"] == "available"
    assert status_body["primary_track"]["observation_count"] == 13
    assert status_body["primary_track"]["decision"] == "NO_TRAINING"
    assert status_body["exploratory_track"]["observation_count"] == 1238
    assert status_body["exploratory_track"]["doi_group_count"] == 50

    prediction = client.post(
        "/api/ml/predict",
        headers={"X-CSRF-Token": csrf},
        json={
            "project_id": project_id,
            "model_id": None,
            "feature_inputs": {
                "support": "SBA-15",
                "amine1": "PEI",
                "organic_pct": 40,
                "bet": 733,
                "pore_vol": 0.89,
                "pore_diam": 7.01,
                "temp_c": 25,
                "co2_vol": 4,
                "rh": 0,
            },
            "input_units": {
                "support": None,
                "amine1": None,
                "organic_pct": "%",
                "bet": "m2/g",
                "pore_vol": "cm3/g",
                "pore_diam": "nm",
                "temp_c": "degC",
                "co2_vol": "vol%",
                "rh": "%",
            },
        },
    )
    assert prediction.status_code == 200, prediction.text
    body = prediction.json()
    assert body["status"] == "available"
    assert body["model_status"] == "exploratory"
    assert body["output_unit"] == "mmol/g"
    assert body["predicted_co2_capacity_mmol_g"] == body["predicted_co2_capacity_mmol_g"]


def test_phase_final_adsorption_models_and_catalogue_api(scientific_context):
    client, _ = scientific_context
    csrf = _register(client, "adsorption-owner@example.com")
    langmuir = client.post(
        "/api/adsorption/langmuir",
        headers={"X-CSRF-Token": csrf},
        json={
            "qmax": 2,
            "qmax_unit": "mmol/g",
            "K": 1,
            "K_unit": "1/bar",
            "pressure": 1,
            "pressure_unit": "bar",
            "source": "Independent API numerical reference",
        },
    )
    assert langmuir.status_code == 200
    assert langmuir.json()["status"] == "ready"
    assert langmuir.json()["results"]["capacity"] == 1

    ergun = client.post(
        "/api/adsorption/ergun-pressure-drop",
        headers={"X-CSRF-Token": csrf},
        json={
            "bed_length": 1,
            "particle_diameter": 0.002,
            "superficial_velocity": 1,
            "bed_porosity": 0.4,
            "gas_viscosity": 1.8e-5,
            "gas_density": 1.2,
            "source": "Independent API numerical reference",
        },
    )
    assert ergun.status_code == 200
    assert ergun.json()["status"] == "ready"

    catalogue = client.get("/api/scientific-validation/catalogue")
    assert catalogue.status_code == 200
    assert any(row["source_id"] in {"R2", "R2-WANG-FIGSHARE"} for row in catalogue.json()["catalogue"])

    reconciliation = client.get("/api/scientific-validation/cohort-reconciliation")
    assert reconciliation.status_code == 200
    counts = reconciliation.json()["counts"]
    assert counts["raw_rows"] == 1336
    assert counts["raw_normalized_doi_groups"] == 52
    assert counts["cleaned_rows"] == 1336
    assert counts["cleaned_normalized_doi_groups"] == 52
    assert counts["modeling_rows"] == 1241
    assert counts["modeling_doi_groups"] == 50
