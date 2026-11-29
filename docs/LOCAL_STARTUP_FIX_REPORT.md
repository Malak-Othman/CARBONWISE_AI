# Local Windows Startup Fix Report

## Reproduced behavior

- `python -m uvicorn backend.app.main:app` succeeded from the project root.
- A direct import succeeded from the project root:
  `import backend.app.main`
- `/health` returned HTTP 200.
- `/docs` returned HTTP 200.
- `/ready` connected to the configured database and returned HTTP 200.
- `/api/auth/csrf` returned HTTP 200 and set an HttpOnly CSRF cookie.
- Registration returned HTTP 201 through both the backend and Vite proxy.
- Vite served the application and proxied `/api/auth/csrf` successfully after the backend was running.

## Root causes

The `ModuleNotFoundError: No module named 'backend'` occurs when Uvicorn is started from `backend/` or another working directory that omits the repository root from `sys.path`. The canonical package layout requires the repository root as the process working directory.

HTTP 500 account/auth failures are not reproducible in the configured database when migrations are current and the API is started from the project root. They can arise from starting the backend without migration initialization, using an invalid database URL, using placeholder environment values, or from an inconsistent working directory that prevents imports. The application does not replace database operations with mocks.

Vite `ECONNREFUSED` occurs only when the frontend starts before Uvicorn or points at an unavailable backend. Vite was changed to use strict host/port settings and the backend proxy target `127.0.0.1:8000`.

## Fixes

- Added root-level `start-carbonwise.ps1`.
- Added strict Vite host `127.0.0.1`, port `5175`, and strict port behavior.
- Changed the Vite API proxy target to `127.0.0.1:8000`.
- Added migration preflight to the Windows launcher.
- Added Python/Node/npm dependency checks.
- Added backend and frontend readiness checks.
- Added separate backend and frontend process logs.
- Added explicit startup failure output and process cleanup.
- Updated `.env.example` CORS origins for `127.0.0.1:5175`.
- Updated README and installation documentation.

## Canonical commands

From the repository root:

```powershell
.\start-carbonwise.ps1
```

Manual backend commands:

```powershell
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Manual frontend command:

```powershell
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5175
```

## Database behavior

The launcher runs only `alembic upgrade head`. It never deletes, resets, recreates, or downgrades existing database records. Migration head and drift were verified.

## Validation

- Auth and project tests: 33 passed.
- Frontend tests: 20 passed.
- Frontend production build: passed.
- Backend Python compilation: passed.
- Migration head/current/check: `20261130_10`; no drift.
- Launcher health, docs, proxy, CSRF, and registration: passed.

## Remaining blocker

No startup defect remains in the tested local environment. A machine-specific PostgreSQL login, database, or network credential must be provisioned in `.env`; real credentials must not be committed.

## Release archive

- Archive: `C:\temp\CARBONWISE_AI_STARTUP_FINAL_20261127.zip`
- SHA-256: `38A6D4C6EFDBB228E23AF61DC439C77F13AB9DDCB1D1EBB62C61CB6C9983E2AD`
- Entry count: 389
- Forbidden entry count: 0
