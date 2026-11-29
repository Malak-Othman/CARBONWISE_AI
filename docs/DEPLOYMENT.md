# Deployment

## Configuration

Production deployments require:

- PostgreSQL 16 or a compatible PostgreSQL service
- A cryptographically random `JWT_SECRET_KEY`
- `COOKIE_SECURE=true`
- Exact HTTPS frontend origins in `CORS_ORIGINS`
- Persistent private `DATASET_STORAGE_DIR`
- HTTPS termination and secure proxy headers

Example Docker environment variables:

```text
POSTGRES_PASSWORD=<secret>
JWT_SECRET_KEY=<secret>
```

Do not place secrets in `docker-compose.yml`, documentation, frontend environment variables, or generated reports.

## Start

```powershell
docker compose up --build -d
docker compose exec backend python -m alembic -c backend/alembic.ini current
```

The backend container applies migrations before starting.

## Health

- `/health` confirms the API process is reachable.
- `/ready` executes a database connectivity check.

Use `/ready` for readiness probes and `/health` for liveness where supported.

## Release verification

```powershell
python -m pytest -q backend/tests
cd frontend
npm test -- --run
npm run build
```

No cloud deployment should be claimed until a real deployment is verified externally.
