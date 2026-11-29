# Installation

## Windows prerequisites

- Python 3.12 recommended
- Node.js 22 recommended
- PostgreSQL 16 for production; SQLite only for isolated local/test use

## Backend

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set unique values in `.env`:

- `DATABASE_URL`
- `JWT_SECRET_KEY`
- `COOKIE_SECURE`
- `CORS_ORIGINS`
- `DATASET_STORAGE_DIR`

Do not commit `.env`. Generate a JWT secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Apply migrations and start:

```powershell
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

## Frontend

```powershell
cd frontend
npm install
npm run dev
```

## Canonical Windows startup from project root

```powershell
.\start-carbonwise.ps1
```

The script checks `.env`, Python and Node dependencies, applies migrations, starts Uvicorn on port 8000, starts Vite on strict port 5175, and stops cleanly on startup or process failure.

The Vite server proxies `/api` to `http://localhost:8000` by default.

## Docker

Create an environment outside tracked files:

```powershell
$env:POSTGRES_PASSWORD="<long-random-local-password>"
$env:JWT_SECRET_KEY="<generated-jwt-secret>"
docker compose up --build
```

Open `http://localhost`.
