import hashlib
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import make_engine
from backend.app.main import create_app
from backend.app.models.dataset import Dataset


@pytest.fixture
def dataset_context(tmp_path: Path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'dataset-tests.sqlite3'}"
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
    yield app, session_factory, settings.dataset_storage_dir
    engine.dispose()


@pytest.fixture
def dataset_client(dataset_context):
    with TestClient(dataset_context[0]) as client:
        yield client


def _csrf(client: TestClient) -> str:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def _register_and_login(client: TestClient, email: str) -> str:
    token = _csrf(client)
    response = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": token},
        json={"email": email, "password": "secure test password 123"},
    )
    assert response.status_code == 201
    token = _csrf(client)
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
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


def _xlsx_bytes() -> bytes:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Observations"
    worksheet.append(["sample_id", "capacity", "note"])
    worksheet.append([1, 2.5, None])
    worksheet.append([2, 3, "review"])
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def _malformed_xlsx_bytes() -> bytes:
    source = BytesIO(_xlsx_bytes())
    output = BytesIO()
    with ZipFile(source) as source_archive, ZipFile(output, "w") as malformed_archive:
        for item in source_archive.infolist():
            contents = source_archive.read(item.filename)
            if item.filename == "xl/workbook.xml":
                contents = b"<workbook"
            malformed_archive.writestr(item, contents)
    return output.getvalue()


def test_csv_upload_preserves_original_and_returns_structural_preview(
    dataset_context,
    dataset_client,
):
    csrf_token = _register_and_login(dataset_client, "csv-owner@example.com")
    project_id = _create_project(dataset_client, csrf_token, "CSV project")
    content = b"id,capacity,note\n1,12.5,\n2,15,checked\n2,15,checked\n"
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("measurements.csv", content, "text/csv")},
    )

    assert response.status_code == 201
    dataset = response.json()
    assert dataset["original_filename"] == "measurements.csv"
    assert dataset["file_format"] == "csv"
    assert dataset["file_size"] == len(content)
    assert dataset["content_sha256"] == hashlib.sha256(content).hexdigest()
    assert dataset["row_count"] == 3
    assert dataset["column_count"] == 3
    assert dataset["validation_status"] == "structurally_valid"

    with dataset_context[1]() as session:
        record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset["id"])))
        assert record is not None
        stored_path = dataset_context[2] / record.storage_filename
        assert stored_path.read_bytes() == content
        assert "/" not in record.storage_filename
        assert "\\" not in record.storage_filename

    preview_response = dataset_client.get(f"/api/datasets/{dataset['id']}/preview")
    assert preview_response.status_code == 200
    preview = preview_response.json()
    assert preview["duplicate_row_count"] == 1
    assert preview["columns"] == [
        {"name": "id", "detected_type": "integer", "missing_count": 0},
        {"name": "capacity", "detected_type": "number", "missing_count": 0},
        {"name": "note", "detected_type": "string", "missing_count": 1},
    ]
    assert preview["preview_rows"][0] == ["1", "12.5", ""]
    assert dataset_client.get(f"/api/datasets/{dataset['id']}").status_code == 200
    assert len(dataset_client.get(f"/api/projects/{project_id}/datasets").json()) == 1


def test_duplicate_headers_are_flagged_without_rewriting_them(dataset_client):
    csrf_token = _register_and_login(dataset_client, "duplicate-headers@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Header review")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("ambiguous.csv", b"value, Value\n1,2\n", "text/csv")},
    )

    assert response.status_code == 201
    dataset = response.json()
    assert dataset["validation_status"] == "needs_review"
    preview = dataset_client.get(f"/api/datasets/{dataset['id']}/preview").json()
    assert [column["name"] for column in preview["columns"]] == ["value", " Value"]
    assert preview["warnings"] == ["Column headers are duplicated."]


def test_client_filename_path_components_are_removed(dataset_client, dataset_context):
    csrf_token = _register_and_login(dataset_client, "filename-owner@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Filename safety")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("..\\..\\private.csv", b"x\n1\n", "text/csv")},
    )

    assert response.status_code == 201
    dataset = response.json()
    assert dataset["original_filename"] == "private.csv"
    with dataset_context[1]() as session:
        record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset["id"])))
        assert record is not None
        assert (dataset_context[2] / record.storage_filename).is_file()


def test_xlsx_upload_and_preview_uses_first_worksheet(dataset_context, dataset_client):
    csrf_token = _register_and_login(dataset_client, "xlsx-owner@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Excel project")
    content = _xlsx_bytes()
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("observations.xlsx", content, "application/octet-stream")},
    )

    assert response.status_code == 201
    dataset = response.json()
    assert dataset["file_format"] == "xlsx"
    assert dataset["row_count"] == 2
    assert dataset["column_count"] == 3
    preview = dataset_client.get(f"/api/datasets/{dataset['id']}/preview").json()
    assert preview["sheet_name"] == "Observations"
    assert preview["duplicate_row_count"] == 0
    assert preview["columns"][0]["detected_type"] == "integer"
    assert preview["columns"][1]["detected_type"] == "number"
    assert preview["columns"][2]["missing_count"] == 1
    with dataset_context[1]() as session:
        record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset["id"])))
        assert record is not None
        assert (dataset_context[2] / record.storage_filename).read_bytes() == content


@pytest.mark.parametrize(
    ("filename", "content", "expected_status"),
    [
        ("data.txt", b"a,b\n1,2\n", 415),
        ("data.csv", _xlsx_bytes(), 422),
        ("data.csv", b"a,b\n1\n", 422),
        ("data.csv", b"\xff\xfe", 422),
        ("data.csv", b"", 422),
        ("data.xlsx", b"not an excel workbook", 422),
        ("malformed.xlsx", _malformed_xlsx_bytes(), 422),
    ],
)
def test_rejects_unsupported_or_malformed_uploads(
    dataset_client,
    filename,
    content,
    expected_status,
):
    csrf_token = _register_and_login(dataset_client, f"{uuid4()}@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Validation project")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": (filename, content, "application/octet-stream")},
    )
    assert response.status_code == expected_status
    assert dataset_client.get(f"/api/projects/{project_id}/datasets").json() == []


def test_upload_size_limit_returns_413(dataset_client, monkeypatch):
    from backend.app.api import datasets as datasets_api

    monkeypatch.setattr(datasets_api, "MAX_DATASET_UPLOAD_BYTES", 8)
    csrf_token = _register_and_login(dataset_client, "size-limit@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Upload limit")
    response = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("large.csv", b"column\n123456\n", "text/csv")},
    )
    assert response.status_code == 413
    assert dataset_client.get(f"/api/projects/{project_id}/datasets").json() == []


def test_dataset_endpoints_enforce_project_owner_and_delete_file_safely(
    dataset_context,
):
    app = dataset_context[0]
    with TestClient(app) as owner, TestClient(app) as other_user:
        owner_csrf = _register_and_login(owner, "dataset-owner@example.com")
        other_csrf = _register_and_login(other_user, "other-owner@example.com")
        project_id = _create_project(owner, owner_csrf, "Private dataset project")
        content = b"reading,value\none,1\ntwo,2\n"
        uploaded = owner.post(
            f"/api/projects/{project_id}/datasets",
            headers={"X-CSRF-Token": owner_csrf},
            files={"file": ("private.csv", content, "text/csv")},
        )
        assert uploaded.status_code == 201
        dataset_id = uploaded.json()["id"]

        assert other_user.get(f"/api/projects/{project_id}/datasets").status_code == 404
        assert other_user.get(f"/api/datasets/{dataset_id}").status_code == 404
        assert other_user.get(f"/api/datasets/{dataset_id}/preview").status_code == 404
        assert (
            other_user.delete(
                f"/api/datasets/{dataset_id}",
                headers={"X-CSRF-Token": other_csrf},
            ).status_code
            == 404
        )
        assert owner.get(f"/api/datasets/{dataset_id}").status_code == 200

        with dataset_context[1]() as session:
            record = session.scalar(select(Dataset).where(Dataset.id == UUID(dataset_id)))
            assert record is not None
            stored_path = dataset_context[2] / record.storage_filename
            assert stored_path.is_file()
        deletion = owner.delete(
            f"/api/datasets/{dataset_id}",
            headers={"X-CSRF-Token": owner_csrf},
        )
        assert deletion.status_code == 204
        assert not stored_path.exists()
        assert owner.get(f"/api/datasets/{dataset_id}").status_code == 404


def test_project_cannot_be_deleted_until_its_datasets_are_removed(dataset_client):
    csrf_token = _register_and_login(dataset_client, "retention-owner@example.com")
    project_id = _create_project(dataset_client, csrf_token, "Dataset retention")
    uploaded = dataset_client.post(
        f"/api/projects/{project_id}/datasets",
        headers={"X-CSRF-Token": csrf_token},
        files={"file": ("retained.csv", b"a\n1\n", "text/csv")},
    )
    assert uploaded.status_code == 201
    response = dataset_client.delete(
        f"/api/projects/{project_id}",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert response.status_code == 409
    assert dataset_client.get(f"/api/projects/{project_id}").status_code == 200
