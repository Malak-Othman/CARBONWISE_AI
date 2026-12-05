# CARBONWISE

CARBONWISE is an owner-scoped research and process-engineering platform built with FastAPI, SQLAlchemy/Alembic, PostgreSQL or SQLite for local development, and React/TypeScript.

## Scientific and engineering status

- The Phase 5 XGBoost model is **EXPLORATORY — NOT SCIENTIFICALLY VALIDATED**.
- Process engineering outputs are **preliminary** unless the required external evidence and industrial specifications exist.
- TEA and carbon results remain blocked when required factors, prices, costs, or baselines are missing.
- The platform does not invent citations, constants, model approval, or industrial validation.

## Windows installation

```powershell
cd C:\path\to\CARBONWISE_AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

Copy-Item .env.example .env
# Edit .env with a real PostgreSQL URL and a newly generated JWT secret.

python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Generate a JWT secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

In a second terminal, remain in the project root:

```powershell
npm --prefix frontend install
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5175
```

Open `http://127.0.0.1:5175/`. Vite uses strict port `5175` so it does not silently move to another port.

## Canonical Windows startup

From the project root:

```powershell
.\start-carbonwise.ps1
```

The script:

1. Checks Python, Node.js, npm, `.env`, Python dependencies, and frontend dependencies.
2. Applies `alembic upgrade head` without deleting or recreating the database.
3. Starts Uvicorn on `127.0.0.1:8000`.
4. Starts Vite directly on `127.0.0.1:5175`.
5. Waits for database readiness and backend CSRF, then verifies the frontend page and proxied CSRF token/cookie.
6. Reports occupied ports with the owning process and stops only the processes it started if a failure or process exit is detected.

The local Vite proxy target is fixed to `http://127.0.0.1:8000`. Keep `VITE_API_BASE_URL` in `frontend/.env` at that address; an environment override to a different host or port is rejected with a startup error instead of silently routing requests elsewhere. The launcher stays in the foreground to supervise both services; press Ctrl+C to stop them.

Run the Windows startup lifecycle regression checks when ports `8000` and `5175` are free:

```powershell
.\scripts\test-startup.ps1
```

The integration checks start CARBONWISE, verify the live proxy and cookie, test port-conflict reporting, then simulate backend and Vite exits and verify that both process trees stop.

Canonical manual commands, also from the project root:

```powershell
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5175
```

Do not start Uvicorn from `backend/`; the package import and Alembic path are rooted at the project root.

## Local SQLite option

For test and local-only use, set:

```text
DATABASE_URL=sqlite+pysqlite:///C:/path/to/carbonwise.sqlite3
```

Run `upgrade head` before starting the API. SQLite is not the production database target.

## Validation commands

```powershell
python -m compileall -q backend scripts
python -m pytest -q backend/tests
python -m alembic -c backend/alembic.ini heads
python -m alembic -c backend/alembic.ini current
python -m alembic -c backend/alembic.ini check

cd frontend
npm test -- --run
npm run build
```

Protected dataset hashes are documented in the Phase 4 and final release reports.

## API and health

- API documentation: `http://127.0.0.1:8000/docs`
- Liveness: `GET /health`
- Database readiness: `GET /ready`

All project, scenario, result, export, and prediction operations require authentication and owner/project authorization where applicable.
