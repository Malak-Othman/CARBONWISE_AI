from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import make_engine
from backend.app.main import create_app
from backend.app.models.project import Project
from backend.app.models.user import User


@pytest.fixture
def api_context(tmp_path: Path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'api-test.sqlite3'}"
    engine = make_engine(database_url)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        database_url=database_url,
        jwt_secret_key=SecretStr("test-only-" + "x" * 48),
        access_token_minutes=15,
        cookie_secure=False,
        cors_origins=["http://testserver", "http://localhost:5175"],
    )
    app = create_app(settings, session_factory)
    yield app, session_factory
    engine.dispose()


@pytest.fixture
def client(api_context):
    with TestClient(api_context[0]) as test_client:
        yield test_client


def obtain_csrf_token(client: TestClient) -> str:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def register_user(
    client: TestClient,
    email: str = "person@example.com",
    password: str = "secure test password 123",
) -> TestClient:
    csrf_token = obtain_csrf_token(client)
    response = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf_token},
        json={"email": email, "password": password},
    )
    assert response.status_code == 201
    return client


def login_user(
    client: TestClient,
    email: str = "person@example.com",
    password: str = "secure test password 123",
) -> tuple[TestClient, str]:
    csrf_token = obtain_csrf_token(client)
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf_token},
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    return client, response.json()["csrf_token"]


def register_and_login(
    client: TestClient,
    email: str = "person@example.com",
    password: str = "secure test password 123",
) -> tuple[TestClient, str]:
    register_user(client, email, password)
    return login_user(client, email, password)


def test_register_normalizes_email_and_stores_password_hash(api_context, client):
    register_user(client, "Person@Example.com")
    with api_context[1]() as session:
        user = session.scalar(select(User).where(User.email == "person@example.com"))
        assert user is not None
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != "secure test password 123"
        assert "secure test password 123" not in user.password_hash


def test_duplicate_email_is_rejected_case_insensitively(client):
    register_user(client, "Person@Example.com")
    second_client = TestClient(client.app)
    response = second_client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": obtain_csrf_token(second_client)},
        json={"email": "person@example.com", "password": "another secure password"},
    )
    assert response.status_code == 409


def test_login_accepts_valid_credentials_and_rejects_invalid_password(client):
    register_user(client)
    token = obtain_csrf_token(client)
    success = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={"email": "PERSON@example.com", "password": "secure test password 123"},
    )
    assert success.status_code == 200
    assert success.cookies.get("carbonwise_access")
    assert client.cookies.get("carbonwise_access")
    assert client.get("/api/auth/me").status_code == 200

    invalid_client = TestClient(client.app)
    invalid_token = obtain_csrf_token(invalid_client)
    failure = invalid_client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": invalid_token},
        json={"email": "person@example.com", "password": "wrong password"},
    )
    assert failure.status_code == 401


def test_actual_frontend_origin_passes_cors_and_preflight(client):
    origin = "http://localhost:5175"
    csrf = client.get("/api/auth/csrf", headers={"Origin": origin})
    assert csrf.status_code == 200
    assert csrf.headers["access-control-allow-origin"] == origin
    assert csrf.headers["access-control-allow-credentials"] == "true"
    set_cookie = csrf.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "; secure" not in set_cookie

    csrf_token = csrf.json()["csrf_token"]
    registration = client.post(
        "/api/auth/register",
        headers={"Origin": origin, "X-CSRF-Token": csrf_token},
        json={"email": "vite-origin@example.com", "password": "secure test password 123"},
    )
    assert registration.status_code == 201
    assert registration.headers["access-control-allow-origin"] == origin

    login = client.post(
        "/api/auth/login",
        headers={"Origin": origin, "X-CSRF-Token": csrf_token},
        json={"email": "vite-origin@example.com", "password": "secure test password 123"},
    )
    assert login.status_code == 200
    assert login.headers["access-control-allow-origin"] == origin
    access_cookie = next(
        value
        for value in login.headers.get_list("set-cookie")
        if value.startswith("carbonwise_access=")
    ).lower()
    assert "httponly" in access_cookie
    assert "samesite=lax" in access_cookie
    assert "path=/" in access_cookie
    assert "; secure" not in access_cookie
    assert "domain=" not in access_cookie
    assert client.get("/api/auth/me").status_code == 200

    preflight = client.options(
        "/api/auth/register",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin
    assert preflight.headers["access-control-allow-credentials"] == "true"


def test_disallowed_origin_is_rejected_by_csrf_check(client):
    token = obtain_csrf_token(client)
    response = client.post(
        "/api/auth/register",
        headers={
            "Origin": "http://untrusted.example",
            "X-CSRF-Token": token,
        },
        json={"email": "origin@example.com", "password": "secure test password 123"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Request origin is not allowed."


def test_expired_access_cookie_is_rejected(client):
    settings = client.app.state.settings
    now = datetime.now(UTC)
    expired_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "iat": now - timedelta(minutes=2),
            "exp": now - timedelta(minutes=1),
            "type": "access",
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    client.cookies.set("carbonwise_access", expired_token)
    assert client.get("/api/auth/me").status_code == 401


def test_authentication_and_csrf_are_required_for_protected_operations(client):
    assert client.get("/api/projects").status_code == 401
    assert client.post("/api/auth/register", json={
        "email": "csrf@example.com",
        "password": "secure test password 123",
    }).status_code == 403


def test_users_cannot_read_update_or_delete_each_others_projects(api_context):
    app = api_context[0]
    with TestClient(app) as client_a, TestClient(app) as client_b:
        client_a, csrf_a = register_and_login(client_a, "a@example.com")
        client_b, csrf_b = register_and_login(client_b, "b@example.com")
        user_a_id = client_a.get("/api/auth/me").json()["id"]

        created = client_a.post(
            "/api/projects",
            headers={"X-CSRF-Token": csrf_a},
            json={"name": "A private project", "description": "Owned by A"},
        )
        assert created.status_code == 201
        project_id = created.json()["id"]
        assert created.json()["owner_id"] == user_a_id
        client_a_projects = client_a.get("/api/projects").json()
        assert any(project["id"] == project_id for project in client_a_projects)
        client_b_projects = client_b.get("/api/projects").json()
        assert len(client_b_projects) == 1
        assert client_b_projects[0]["name"] == "CARBONWISE Master Engineering Database"
        assert client_b.get(f"/api/projects/{project_id}").status_code == 404
        assert client_b.patch(
            f"/api/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_b},
            json={"name": "Taken over"},
        ).status_code == 404
        assert client_b.delete(
            f"/api/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_b},
        ).status_code == 404
        assert client_a.get(f"/api/projects/{project_id}").status_code == 200


def test_owner_can_update_and_delete_project(api_context):
    with TestClient(api_context[0]) as client:
        client, csrf_token = register_and_login(client)
        created = client.post(
            "/api/projects",
            headers={"X-CSRF-Token": csrf_token},
            json={"name": "Original"},
        )
        project_id = created.json()["id"]
        updated = client.patch(
            f"/api/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_token},
            json={"name": "Updated", "description": "Reviewed"},
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Updated"
        assert updated.json()["description"] == "Reviewed"
        deleted = client.delete(
            f"/api/projects/{project_id}",
            headers={"X-CSRF-Token": csrf_token},
        )
        assert deleted.status_code == 204
        assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_logout_clears_the_authenticated_session(client):
    client, csrf_token = register_and_login(client)
    response = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert response.status_code == 204
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "   "},
        {"name": "x" * 121},
        {"name": "Valid", "owner_id": str(uuid4())},
    ],
)
def test_invalid_project_create_inputs_are_rejected(client, payload):
    client, csrf_token = register_and_login(client)
    response = client.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf_token},
        json=payload,
    )
    assert response.status_code == 422


@pytest.mark.parametrize("payload", [{}, {"name": None}, {"description": None}])
def test_invalid_project_patch_inputs_are_rejected(client, payload):
    client, csrf_token = register_and_login(client)
    created = client.post(
        "/api/projects",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": "Valid"},
    )
    response = client.patch(
        f"/api/projects/{created.json()['id']}",
        headers={"X-CSRF-Token": csrf_token},
        json=payload,
    )
    assert response.status_code == 422


def test_database_constraints_reject_duplicate_email_and_orphan_project(api_context):
    session_factory = api_context[1]
    with session_factory() as session:
        user = User(email="unique@example.com", password_hash="hash")
        session.add(user)
        session.commit()
        session.add(User(email="unique@example.com", password_hash="another hash"))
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


def test_health_ready_and_request_id_header(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert len(health.headers["x-request-id"]) > 0

    ready = client.get(
        "/ready",
        headers={"X-Request-ID": "release-readiness-test"},
    )
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.headers["x-request-id"] == "release-readiness-test"


def test_app_startup_does_not_create_database_tables(tmp_path: Path):
    database_url = f"sqlite+pysqlite:///{tmp_path / 'empty-startup.sqlite3'}"
    engine = make_engine(database_url)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    settings = Settings(
        database_url=database_url,
        jwt_secret_key=SecretStr("test-only-" + "x" * 48),
        cookie_secure=False,
        cors_origins=["http://testserver"],
    )
    app = create_app(settings, session_factory)
    try:
        with TestClient(app) as test_client:
            assert test_client.get("/health").status_code == 200
        assert inspect(engine).get_table_names() == []
    finally:
        engine.dispose()
