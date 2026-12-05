import hashlib
import json
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import make_engine
from backend.app.main import create_app
from backend.app.models.dataset import Dataset
from backend.app.models.ml import ModelRegistryEntry
from backend.app.models.pipeline import MaterialRecord, ProcessedDataset
from backend.app.models.user import User


@pytest.fixture
def scientific_context(tmp_path: Path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'scientific-tests.sqlite3'}"
    engine = make_engine(database_url)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        database_url=database_url,
        jwt_secret_key=SecretStr("test-only-" + "x" * 48),
        access_token_minutes=15,
        cookie_secure=False,
        cors_origins=["http://testserver"],
        dataset_storage_dir=tmp_path / "private-datasets",
    )
    app = create_app(settings, session_factory)
    yield app, session_factory, settings
    engine.dispose()


@pytest.fixture
def scientific_client(scientific_context):
    with TestClient(scientific_context[0]) as client:
        yield client


def _csrf(client: TestClient) -> str:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _register_and_login(client: TestClient, email: str) -> str:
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


def _login(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": _csrf(client)},
        json={"email": email, "password": "secure test password 123"},
    )
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _create_project(client: TestClient, csrf_token: str, name: str) -> str:
    response = client.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": name},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _upload_synthetic_csv(client: TestClient, csrf_token: str, project_id: str) -> tuple[str, bytes]:
    content = b"sample,area,note\nA,10.00,\nB,bad,kept\nB,bad,kept\n"
    response = client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("synthetic-test.csv", content, "text/csv")},
    )
    assert response.status_code == 201
    return response.json()["id"], content


def _area_mapping() -> dict[str, object]:
    return {
        "source_column_index": 1,
        "source_column_name": "area",
        "meaning_label": "User-entered surface area label",
        "role": "material_property",
        "expected_type": "numeric",
        "data_classification": "literature_value",
        "unit": "m2/g",
        "unit_source": "Explicitly entered for this synthetic test",
        "source_reference": "Synthetic test record",
    }


def test_processing_preserves_source_values_reports_validation_and_tracks_lineage(
    scientific_client: TestClient,
    scientific_context,
):
    csrf_token = _register_and_login(scientific_client, "pipeline-owner@example.com")
    project_id = _create_project(scientific_client, csrf_token, "Pipeline test")
    dataset_id, original_bytes = _upload_synthetic_csv(scientific_client, csrf_token, project_id)

    response = scientific_client.post(
        f"/api/projects/{project_id}/datasets/{dataset_id}/processing-versions",
        headers={"X-CSRF-Token": csrf_token},
        json={"mappings": [_area_mapping()]},
    )

    assert response.status_code == 201
    processed = response.json()
    assert processed["version"] == 1
    assert processed["status"] == "completed_with_warnings"
    assert processed["source_sha256"] == hashlib.sha256(original_bytes).hexdigest()
    assert processed["pipeline_version"] == "1.0.0"
    assert "artifact_filename" not in processed
    assert "path" not in json.dumps(processed).casefold()

    with scientific_context[1]() as session:
        source = session.get(Dataset, UUID(dataset_id))
        processing = session.get(ProcessedDataset, UUID(processed["id"]))
        assert source is not None
        assert processing is not None
        storage_root = scientific_context[2].dataset_storage_dir
        original_path = storage_root / source.storage_filename
        derived_path = storage_root / "processed" / processing.artifact_filename
        assert original_path.read_bytes() == original_bytes
        assert hashlib.sha256(original_path.read_bytes()).hexdigest() == source.content_sha256
        assert derived_path.is_file()
        assert hashlib.sha256(derived_path.read_bytes()).hexdigest() == processing.artifact_sha256
        serialized = [json.loads(line) for line in derived_path.read_text(encoding="utf-8").splitlines()]
        assert serialized[1]["values"] == ["A", "10.00", ""]
        assert serialized[2]["values"] == ["B", "bad", "kept"]

    report_response = scientific_client.get(
        f"/api/processed-datasets/{processed['id']}/validation-report"
    )
    assert report_response.status_code == 200
    report = report_response.json()["report"]
    assert report["scientific_status"] == "not_assessed"
    assert report["scientifically_verified"] is False
    assert report["duplicate_row_count"] == 1
    assert report["missing_values_by_column"][2]["missing_count"] == 1
    assert report["mappings"][0]["invalid_value_count"] == 2
    assert report["mappings"][0]["invalid_source_rows"] == [3, 4]
    assert any("2 value(s)" in warning for warning in report["warnings"])

    lineage = scientific_client.get(f"/api/datasets/{dataset_id}/lineage")
    assert lineage.status_code == 200
    assert lineage.json()["source_sha256"] == hashlib.sha256(original_bytes).hexdigest()
    assert [version["version"] for version in lineage.json()["versions"]] == [1]
    assert [step["sequence"] for step in processed["steps"]] == [1, 2]

    imported = scientific_client.post(
        f"/api/processed-datasets/{processed['id']}/materials",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "source_row_number": 2,
            "material_name": "Synthetic row A",
            "mapping_confirmed": True,
            "description": "Software test data only",
            "source_reference": "Synthetic test fixture",
        },
    )
    assert imported.status_code == 201
    imported_material = imported.json()
    assert imported_material["source_dataset_id"] == dataset_id
    assert imported_material["source_row_number"] == 2
    assert imported_material["mapping_approved"] is True
    assert imported_material["properties"][0]["value"] == "10.00"
    assert imported_material["properties"][0]["unit"] == "m2/g"
    assert imported_material["properties"][0]["classification"] == "literature_value"
    assert imported_material["source_sha256"] == hashlib.sha256(original_bytes).hexdigest()

    delete_source = scientific_client.delete(
        f"/api/datasets/{dataset_id}",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert delete_source.status_code == 409
    with scientific_context[1]() as session:
        source = session.get(Dataset, UUID(dataset_id))
        assert source is not None
        assert (scientific_context[2].dataset_storage_dir / source.storage_filename).read_bytes() == original_bytes

    # Dataset-backed mapping acknowledgement is not scientific feature approval.


def test_processing_versions_are_immutable_and_owner_scoped(scientific_client: TestClient):
    owner_csrf = _register_and_login(scientific_client, "pipeline-owner-2@example.com")
    owner_project = _create_project(scientific_client, owner_csrf, "Owner project")
    dataset_id, _ = _upload_synthetic_csv(scientific_client, owner_csrf, owner_project)
    process_url = f"/api/projects/{owner_project}/datasets/{dataset_id}/processing-versions"
    first = scientific_client.post(
        process_url,
        headers={"X-CSRF-Token": owner_csrf},
        json={"mappings": [_area_mapping()]},
    )
    assert first.status_code == 201
    second = scientific_client.post(
        process_url,
        headers={"X-CSRF-Token": owner_csrf},
        json={"mappings": []},
    )
    assert second.status_code == 201
    assert second.json()["version"] == 2
    history = scientific_client.get(process_url)
    assert history.status_code == 200
    assert [item["version"] for item in history.json()] == [2, 1]

    other_csrf = _register_and_login(scientific_client, "pipeline-owner-3@example.com")
    other_project = _create_project(scientific_client, other_csrf, "Other project")
    assert scientific_client.get(
        f"/api/projects/{other_project}/datasets/{dataset_id}/processing-versions"
    ).status_code == 404
    assert scientific_client.get(f"/api/processed-datasets/{first.json()['id']}").status_code == 404
    assert scientific_client.get(f"/api/datasets/{dataset_id}/lineage").status_code == 404


def test_processing_rejects_mismatched_mappings_and_modified_original(
    scientific_client: TestClient,
    scientific_context,
):
    csrf_token = _register_and_login(scientific_client, "pipeline-integrity@example.com")
    project_id = _create_project(scientific_client, csrf_token, "Integrity test")
    dataset_id, _ = _upload_synthetic_csv(scientific_client, csrf_token, project_id)
    process_url = f"/api/projects/{project_id}/datasets/{dataset_id}/processing-versions"
    invalid_mapping = _area_mapping()
    invalid_mapping["source_column_name"] = "not-the-uploaded-header"
    rejected = scientific_client.post(
        process_url,
        headers={"X-CSRF-Token": csrf_token},
        json={"mappings": [invalid_mapping]},
    )
    assert rejected.status_code == 422
    assert scientific_client.get(process_url).json() == []

    with scientific_context[1]() as session:
        dataset = session.get(Dataset, UUID(dataset_id))
        assert dataset is not None
        path = scientific_context[2].dataset_storage_dir / dataset.storage_filename
        path.write_bytes(path.read_bytes().replace(b"10.00", b"10.01"))

    modified = scientific_client.post(
        process_url,
        headers={"X-CSRF-Token": csrf_token},
        json={"mappings": []},
    )
    assert modified.status_code == 422
    assert "hash" in modified.json()["detail"].casefold()


def test_xlsx_formula_is_preserved_and_not_imported_as_measurement(scientific_client: TestClient):
    csrf_token = _register_and_login(scientific_client, "xlsx-pipeline@example.com")
    project_id = _create_project(scientific_client, csrf_token, "XLSX pipeline")
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["sample", "reported_value"])
    worksheet.append(["Synthetic sample", "=1+2"])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    content = buffer.getvalue()
    uploaded = scientific_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("synthetic-formula.xlsx", content, "application/octet-stream")},
    )
    assert uploaded.status_code == 201
    dataset_id = uploaded.json()["id"]
    processed_response = scientific_client.post(
        f"/api/projects/{project_id}/datasets/{dataset_id}/processing-versions",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "mappings": [
                {
                    "source_column_index": 1,
                    "source_column_name": "reported_value",
                    "meaning_label": "User label",
                    "role": "material_property",
                    "expected_type": "numeric",
                    "data_classification": "unknown",
                    "unit": None,
                    "unit_source": None,
                    "source_reference": None,
                }
            ]
        },
    )
    assert processed_response.status_code == 201
    processed = processed_response.json()
    assert processed["status"] == "completed_with_warnings"
    report = scientific_client.get(
        f"/api/processed-datasets/{processed['id']}/validation-report"
    ).json()["report"]
    assert report["formula_cell_count"] == 1
    assert any("formulas were preserved, not evaluated" in warning for warning in report["warnings"])

    imported = scientific_client.post(
        f"/api/processed-datasets/{processed['id']}/materials",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "source_row_number": 2,
            "material_name": "Formula row",
            "mapping_confirmed": True,
        },
    )
    assert imported.status_code == 422
    assert "Formula-backed" in imported.json()["detail"]


def test_processing_multisheet_workbook_requires_and_uses_selected_worksheet(
    scientific_client: TestClient,
    scientific_context,
):
    csrf_token = _register_and_login(scientific_client, "sheet-selection@example.com")
    project_id = _create_project(scientific_client, csrf_token, "Worksheet selection")
    workbook = Workbook()
    workbook.active.title = "Plant_Flue_Gas"
    workbook.active.append(["flow", "unit"])
    workbook.active.append([100000, "Nm3/hour"])
    energy = workbook.create_sheet("Energy_Utilities")
    energy.append(["duty", "unit"])
    energy.append([3.5, "GJ/t CO2 captured"])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    uploaded = scientific_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("multiple-sheets.xlsx", buffer.getvalue(), "application/octet-stream")},
    )
    assert uploaded.status_code == 201
    dataset_id = uploaded.json()["id"]
    endpoint = f"/api/projects/{project_id}/datasets/{dataset_id}/processing-versions"

    missing_selection = scientific_client.post(
        endpoint,
        headers={"X-CSRF-Token": csrf_token},
        json={"mappings": []},
    )
    assert missing_selection.status_code == 422
    assert "select a worksheet" in missing_selection.json()["detail"].casefold()

    processed_response = scientific_client.post(
        endpoint,
        headers={"X-CSRF-Token": csrf_token},
        json={"mappings": [], "sheet_name": "Energy_Utilities"},
    )
    assert processed_response.status_code == 201
    processed = processed_response.json()
    report = scientific_client.get(
        f"/api/processed-datasets/{processed['id']}/validation-report"
    ).json()["report"]
    assert report["source"]["sheet_name"] == "Energy_Utilities"
    assert report["row_count"] == 1
    with scientific_context[1]() as session:
        record = session.get(ProcessedDataset, UUID(processed["id"]))
        assert record is not None
        artifact = (
            scientific_context[2].dataset_storage_dir
            / "processed"
            / record.artifact_filename
        )
        lines = [json.loads(line) for line in artifact.read_text(encoding="utf-8").splitlines()]
    assert lines[0]["sheet_name"] == "Energy_Utilities"
    assert lines[1]["values"] == [3.5, "GJ/t CO2 captured"]


def test_material_crud_keeps_versions_and_warns_about_missing_units(scientific_client: TestClient):
    csrf_token = _register_and_login(scientific_client, "material-owner@example.com")
    project_id = _create_project(scientific_client, csrf_token, "Material test")
    created = scientific_client.post(
        f"/api/projects/{project_id}/materials",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "name": "Manual test material",
            "description": "Synthetic software test data",
            "properties": [
                {
                    "label": "Surface area",
                    "value": "450",
                    "is_quantitative": True,
                    "unit": None,
                    "unit_source": None,
                    "classification": "user_input",
                    "provenance": "Synthetic software test data",
                },
                {
                    "label": "Measurement time",
                    "value": "",
                    "is_quantitative": True,
                    "unit": None,
                    "unit_source": None,
                    "classification": "user_input",
                    "provenance": None,
                },
            ],
            "source_reference": None,
        },
    )
    assert created.status_code == 201
    material = created.json()
    assert material["warnings"] == [
        "Surface area has no stated unit.",
        "Measurement time has no recorded value.",
        "Measurement time has no stated unit.",
    ]
    assert material["properties"][0]["value"] == "450"

    updated = scientific_client.patch(
        f"/api/materials/{material['id']}",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": "Updated manual material", "description": None},
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2
    assert updated.json()["description"] is None
    history = scientific_client.get(f"/api/materials/{material['id']}/versions")
    assert history.status_code == 200
    assert [entry["version"] for entry in history.json()] == [1, 2]
    assert history.json()[0]["snapshot"]["name"] == "Manual test material"

    other_csrf = _register_and_login(scientific_client, "material-other@example.com")
    other_project = _create_project(scientific_client, other_csrf, "Other material project")
    assert scientific_client.get(f"/api/materials/{material['id']}").status_code == 404
    assert scientific_client.patch(
        f"/api/materials/{material['id']}",
        headers={"X-CSRF-Token": other_csrf},
        json={"name": "Unauthorized edit"},
    ).status_code == 404
    assert scientific_client.delete(
        f"/api/materials/{material['id']}",
        headers={"X-CSRF-Token": other_csrf},
    ).status_code == 404
    assert scientific_client.get(f"/api/projects/{other_project}/materials").json() == []

    owner_csrf = _login(scientific_client, "material-owner@example.com")
    deleted = scientific_client.delete(
        f"/api/materials/{material['id']}",
        headers={"X-CSRF-Token": owner_csrf},
    )
    assert deleted.status_code == 204
    assert scientific_client.get(f"/api/materials/{material['id']}").status_code == 404


def test_material_retrieval_preserves_engineering_assumption_classification(
    scientific_client: TestClient,
):
    csrf_token = _register_and_login(scientific_client, "material-assumption@example.com")
    project_id = _create_project(scientific_client, csrf_token, "Assumption material")
    created = scientific_client.post(
        f"/api/projects/{project_id}/materials",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "name": "Imported illustrative material",
            "properties": [
                {
                    "label": "Working capacity",
                    "value": "1.2",
                    "is_quantitative": True,
                    "unit": "mmol CO2/g",
                    "unit_source": "Workbook",
                    "classification": "engineering_assumption",
                    "provenance": "Illustrative assumption, not verified sample data",
                }
            ],
        },
    )
    assert created.status_code == 201, created.text

    listed = scientific_client.get(f"/api/projects/{project_id}/materials")
    assert listed.status_code == 200, listed.text
    property_value = listed.json()[0]["properties"][0]
    assert property_value["classification"] == "engineering_assumption"
    assert property_value["provenance"] == "Illustrative assumption, not verified sample data"

    retrieved = scientific_client.get(f"/api/materials/{created.json()['id']}")
    assert retrieved.status_code == 200, retrieved.text
    assert retrieved.json()["properties"][0] == property_value


def test_prediction_is_unavailable_and_approval_stays_blocked(scientific_client, scientific_context):
    email = "reviewer-test@example.com"
    csrf_token = _register_and_login(scientific_client, email)
    availability = scientific_client.get("/api/ml/availability")
    assert availability.status_code == 200
    assert availability.json()["status"] == "unavailable"
    assert availability.json()["available"] is False
    assert "source verification and target definition" in availability.json()["reason"]

    prediction = scientific_client.post(
        "/api/ml/predict",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "project_id": None,
            "model_id": None,
            "feature_inputs": {"user_entered_feature": "test only"},
            "input_units": {"user_entered_feature": None},
        },
    )
    assert prediction.status_code == 409
    assert prediction.json()["status"] == "unavailable"
    assert "source verification" in prediction.json()["reason"]

    model_payload = {
        "name": "test-only-candidate",
        "version": "0.0.1-test",
        "framework": None,
        "artifact_format": None,
        "artifact_sha256": None,
        "feature_schema": {"fields": []},
        "target_definition": {"state": "unresolved"},
        "training_configuration": {},
        "validation_configuration": {"strategy": "GroupKFold", "group_key": "publication"},
        "reproducibility_metadata": {},
        "evaluation_metrics": {},
        "applicability_domain": {},
        "uncertainty_metadata": {},
        "limitations": ["Synthetic metadata test; no artifact or scientific result."],
    }
    forbidden = scientific_client.post(
        "/api/ml/models",
        headers={"X-CSRF-Token": csrf_token},
        json=model_payload,
    )
    assert forbidden.status_code == 403

    with scientific_context[1]() as session:
        reviewer = session.scalar(select(User).where(User.email == email))
        assert reviewer is not None
        reviewer.is_scientific_reviewer = True
        session.commit()

    registered = scientific_client.post(
        "/api/ml/models",
        headers={"X-CSRF-Token": csrf_token},
        json=model_payload,
    )
    assert registered.status_code == 201
    model = registered.json()
    assert model["status"] == "pending_review"
    approved = scientific_client.post(
        f"/api/ml/models/{model['id']}/review",
        headers={"X-CSRF-Token": csrf_token},
        json={"decision": "approve", "note": "The active Phase 3 gate remains blocked."},
    )
    assert approved.status_code == 409
    assert scientific_client.get("/api/ml/availability").json()["available"] is False
    rejected = scientific_client.post(
        f"/api/ml/models/{model['id']}/review",
        headers={"X-CSRF-Token": csrf_token},
        json={"decision": "reject", "note": "Test-only candidate; not scientifically approved."},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    with scientific_context[1]() as session:
        stored = session.get(ModelRegistryEntry, UUID(model["id"]))
        assert stored is not None
        assert stored.status == "rejected"
        assert session.query(MaterialRecord).count() == 0


def test_scientific_ml_dataset_and_training_remain_blocked(scientific_client, scientific_context):
    email = "ml-workflow-owner@example.com"
    csrf_token = _register_and_login(scientific_client, email)
    project_id = _create_project(scientific_client, csrf_token, "ML governance test")

    validation = scientific_client.get("/api/ml/dataset-validation")
    assert validation.status_code == 200
    validation_json = validation.json()
    assert validation_json["dimensions"]["rows"] == 1241
    assert validation_json["protected_dataset_hash_matches"] is True
    assert validation_json["approval_status"] == "rejected"

    approval = scientific_client.post(
        f"/api/ml/projects/{project_id}/dataset-approvals",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "dataset_sha256": validation_json["dataset_sha256"],
            "target_definition": {"name": "CO2 Capacity (mmol/g)", "endpoint_status": "unresolved"},
            "feature_manifest": {"features": ["support", "temp_c"], "doi_usage": "grouping_only"},
            "source_verification": {
                "primary_sources_verified": False,
                "target_endpoint_verified": False,
                "target_unit_verified": False,
                "conditions_comparable": False,
                "cycle_conditions_separated": False,
            },
            "unresolved_evidence": validation_json["unresolved_evidence"],
        },
    )
    assert approval.status_code == 201
    assert approval.json()["status"] == "pending_review"

    training = scientific_client.post(
        f"/api/ml/projects/{project_id}/training-runs",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "dataset_identifier": "data/processed/modeling_dataset.csv",
            "dataset_sha256": validation_json["dataset_sha256"],
            "features": ["support", "temp_c"],
            "random_seed": 42,
        },
    )
    assert training.status_code == 201
    assert training.json()["status"] == "blocked"
    assert "NOT APPROVED" in " ".join(training.json()["limitations"])
    assert training.json()["summary_metrics"] == {}
