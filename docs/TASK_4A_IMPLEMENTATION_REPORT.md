# Task 4A Implementation Report

## Outcome

Task 4A implements the requested initial account and project-management foundation: FastAPI, SQLAlchemy 2.x, Alembic, password authentication, owner-scoped project CRUD, and React integration. It is not a production-ready identity or deployment system.

The implementation was intentionally limited to `users` and `projects`. Research data, scientific modules, datasets, model artifacts, and the existing browser-local project store were not modified. The browser-local store remains in place and is not read, migrated, or used as a fallback by the authenticated project interface.

## Files created and modified

**Created**

- `.gitignore`, `.env.example`, `frontend/.env.example`
- `backend/__init__.py`, `backend/alembic.ini`
- `backend/app/__init__.py`, `backend/app/main.py`
- `backend/app/api/__init__.py`, `backend/app/api/auth.py`, `backend/app/api/deps.py`, `backend/app/api/projects.py`
- `backend/app/core/__init__.py`, `backend/app/core/config.py`, `backend/app/core/security.py`
- `backend/app/db/__init__.py`, `backend/app/db/base.py`, `backend/app/db/session.py`
- `backend/app/models/__init__.py`, `backend/app/models/project.py`, `backend/app/models/user.py`
- `backend/app/schemas/__init__.py`, `backend/app/schemas/auth.py`, `backend/app/schemas/project.py`
- `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/20261125_01_initial_users_projects.py`
- `backend/tests/conftest.py`, `backend/tests/test_auth_projects.py`, `backend/tests/test_migrations.py`
- `frontend/src/api.ts`, `frontend/tests/api.test.mjs`
- `docs/TASK_4A_IMPLEMENTATION_REPORT.md`

**Modified**

- `requirements.txt`, `frontend/.gitignore`
- `frontend/src/App.tsx`, `frontend/src/styles.css`
- `docs/CORE_DATA_ARCHITECTURE.md`, `docs/DATABASE_SCHEMA.md`

## Architecture decisions and documentation conflicts

- The earlier architecture documents recommended external OIDC and described the API as design-only. Task 4A specifically requires minimal email/password authentication, so this implementation uses a local account with a one-way Argon2id password hash. External OIDC remains a future option.
- The earlier API proposal used `/api/v1`; the current implementation follows Task 4A's explicit `/api/projects` paths. The broader versioned API remains future design.
- The earlier database design contains research, membership, upload, experiment, result, report, and governance tables. None are in this initial migration. Projects have exactly one owner; sharing and memberships are not implemented.
- `docs/CORE_DATA_ARCHITECTURE.md` and `docs/DATABASE_SCHEMA.md` now distinguish the implemented subset from the future design. `docs/ML_DATA_GOVERNANCE.md` remains applicable; this task adds no ML data ingestion or training.
- PostgreSQL remains the target database. Docker and PostgreSQL were not available in the inspected environment, so no Compose configuration was added and no PostgreSQL integration test is claimed.

## Implemented and tested

### Backend

- FastAPI application at `backend/app/main.py`; the existing scientific `src/` modules remain separate.
- SQLAlchemy models for UUID-keyed `users` and `projects`, with normalized unique emails, hashed passwords, account/project status checks, timestamps, foreign keys, and indexes.
- Alembic initial migration at `backend/alembic/versions/20261125_01_initial_users_projects.py`. The application does not create tables at startup.
- Registration and login validate inputs, return appropriate errors, and never return/store plaintext passwords. Registration requires a 12-character minimum. Email comparison is normalized to lowercase.
- Password hashing uses `pwdlib`'s recommended Argon2id implementation. Access tokens are short-lived HS256 JWTs signed only with the required environment-provided key.
- Access and CSRF cookies are HttpOnly, SameSite=Lax, and Secure according to configuration. State-changing requests require a matching CSRF cookie/header; a supplied `Origin` must be on the configured allowlist.
- Project list and item queries are always scoped to the authenticated user. Request bodies cannot specify ownership. IDs owned by another user return 404 for read/update/delete.
- Project changes use database transactions. Duplicate account emails return 409; invalid schemas return 422; unauthenticated access returns 401.
- Tests cover registration, duplicate emails, password hashing, login, invalid login, authentication and CSRF rejection, account isolation, project CRUD, input validation, database constraints, migration upgrade/downgrade, and the absence of startup table creation.

### Frontend

- Added an API client using credentialed requests and in-memory CSRF token handling. Passwords and access tokens are not stored in browser storage.
- Added sign-in and registration screens, account project listing, create/open/edit/delete operations, and loading/error/empty states.
- API/network failures are surfaced; there is no localStorage fallback or automatic migration.
- Existing `frontend/src/projectStore.ts` and its tests are preserved. Previously saved browser-local projects remain untouched and are explicitly identified as not imported.
- Added API-client tests for CSRF/credential handling and visible API errors.

## API endpoints

| Method and path | Purpose |
|---|---|
| `GET /health` | Process-level status only; not a database-readiness check |
| `GET /api/auth/csrf` | Initialize CSRF cookie/token |
| `POST /api/auth/register` | Register a local account |
| `POST /api/auth/login` | Authenticate and set short-lived cookies |
| `POST /api/auth/logout` | Clear authentication and CSRF cookies |
| `GET /api/auth/me` | Return the authenticated account |
| `POST /api/projects` | Create a project owned by the authenticated account |
| `GET /api/projects` | List only the authenticated account's projects |
| `GET /api/projects/{project_id}` | Read an owned project |
| `PATCH /api/projects/{project_id}` | Update an owned project's name/description |
| `DELETE /api/projects/{project_id}` | Delete an owned project |

## Local setup

### Current environment status

- Python 3.14.1 is available.
- `docker` and `psql` commands are not installed.
- No PostgreSQL Windows service or process was found, and `localhost:5432` is not accepting connections.
- No root or frontend `.env` file existed during implementation. `.env` files are ignored by the added ignore rules. Only placeholder examples are included.

### Install PostgreSQL on Windows

PostgreSQL must be installed before running the API against its intended database. Install PostgreSQL 16 or newer using the official Windows installer, including the database server and command-line tools. Keep the local server on port 5432 and configure its administrator password through the installer.

Open SQL Shell (`psql`) as the PostgreSQL administrator and create a local role and database. `\password` prompts interactively rather than placing the password in the SQL command:

```sql
CREATE ROLE carbonwise_dev LOGIN;
\password carbonwise_dev
CREATE DATABASE carbonwise OWNER carbonwise_dev;
\q
```

### Configure and run

From the project root, in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` locally:

- Set `DATABASE_URL` to `postgresql+psycopg://carbonwise_dev:<URL-encoded-password>@localhost:5432/carbonwise`. URL-encode reserved characters in the password.
- Generate a signing key with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and set it as `JWT_SECRET_KEY`. Do not reuse the example or commit `.env`.
- Keep `COOKIE_SECURE=false` for local HTTP development only. Set it to `true` behind HTTPS in deployment.
- Set `CORS_ORIGINS` to the exact browser origin, for example `["http://localhost:5173"]`.

Apply the initial migration and start the backend in one terminal:

```powershell
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
Set-Location frontend
npm ci
Copy-Item .env.example .env
npm run dev -- --host localhost
```

Open `http://localhost:5173`. The frontend API base URL can be changed through `frontend/.env` using `VITE_API_BASE_URL`.

To roll back the initial schema, first stop the application and take any required backup, then run `python -m alembic -c backend/alembic.ini downgrade -1`. This removes both tables and their data; it is not a data-preserving operation.

## Validation commands and results

| Command | Result |
|---|---|
| `python -m pip install -r requirements.txt` | Completed successfully in the available Python 3.14.1 environment |
| `python -m pytest -q backend/tests` | **16 passed** using isolated SQLite databases |
| `python -m pytest -q` | **25 passed** across the project Python tests |
| `Set-Location frontend; npm test` | **6 passed** (4 preserved local-store tests, 2 API-client tests) |
| `Set-Location frontend; npm run build` | **Passed**: TypeScript check and Vite production build |
| PostgreSQL integration | **Not run**: PostgreSQL and Docker are unavailable |

The Python test client emitted one upstream `StarletteDeprecationWarning` because its current test-client integration uses `httpx`; tests still passed. SQLite API/migration results do not establish PostgreSQL integration behavior.

## Implemented, designed, and remaining limitations

**Implemented:** account registration/login/logout; password hashing; short-lived cookie authentication; CSRF and configured CORS checks; owner-only project CRUD; initial migration; API-backed frontend project management; local setup examples and automated SQLite tests.

**Designed but not implemented:** OIDC federation; project memberships/sharing; research data releases; uploads and safe file processing; experiments; analysis snapshots/results; reports; audit-event persistence; data contribution consent and ML governance workflows; backup/recovery automation.

**Security/deployment limitations:** email verification, password reset, rate limiting, account lockout, refresh-token rotation, administrative recovery, production TLS/proxy configuration, secret rotation, security monitoring, and an independent security review are absent. The signing key and database URL must be configured securely outside source control. Secure cookies require HTTPS. The CSRF/CORS controls are a minimal baseline, not a substitute for deployment review. No production security certification or multi-user penetration test was performed.

Project deletion currently removes only project metadata because no project child records exist. Retention policies, soft-delete/grace periods, audit history, encrypted backups, restore drills, and RPO/RTO are not implemented. Do not store uploaded files or scientific records in this API; those domains remain out of scope.
