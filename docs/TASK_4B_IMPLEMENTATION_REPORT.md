# Task 4B Implementation Report

## Result

Authenticated users can upload CSV and XLSX files to projects they own, inspect metadata and a bounded structural preview, and delete datasets. Uploaded bytes are preserved unchanged in a generated-name private local directory outside the frontend. No research dataset, scientific module, model artifact, or existing migration was changed.

The structural check is not scientific validation, provenance verification, unit interpretation, or model output. Uploaded datasets are not used for training or inference.

## Implemented

- Added the SQLAlchemy `Dataset` model and additive Alembic revision `20261125_02`; revision `20261125_01` remains unchanged.
- Added authenticated upload, project listing, metadata, preview, and delete endpoints. Every dataset operation checks the signed-in user and project owner; unauthorized IDs return 404.
- Accepts `.csv` and `.xlsx` only, with a 50 MiB file limit, 1,000,000-row/4,096-column parser caps, actual format checks, malformed-file rejection, generated storage names, SHA-256, and file cleanup coordinated with database transactions.
- CSV validation checks UTF-8, consistent row widths, headers, detected column types, missing values, and duplicate rows. XLSX parsing checks archive limits and macros/encryption, uses `defusedxml`, and previews the first worksheet.
- Added the Dataset Explorer with project selection, upload progress/errors, dataset list, preview, and confirmation before deletion.
- A project with datasets cannot be deleted until its files are explicitly removed; the API returns 409 instead of silently orphaning files.

Storage defaults to `storage/uploads/`, configured by `DATASET_STORAGE_DIR` and excluded by `.gitignore`. The API does not expose storage paths or serve files publicly.

## Changed files

- `.env.example`
- `.gitignore`
- `requirements.txt`
- `backend/app/api/datasets.py`
- `backend/app/api/projects.py`
- `backend/app/core/config.py`
- `backend/app/main.py`
- `backend/app/models/__init__.py`
- `backend/app/models/dataset.py`
- `backend/app/schemas/dataset.py`
- `backend/app/services/datasets.py`
- `backend/alembic/versions/20261125_02_datasets.py`
- `backend/tests/test_datasets.py`
- `backend/tests/test_migrations.py`
- `backend/postgres_tests/test_postgres_integration.py`
- `frontend/src/App.tsx`
- `frontend/src/DatasetExplorer.tsx`
- `frontend/src/api.ts`
- `frontend/src/styles.css`
- `docs/CORE_DATA_ARCHITECTURE.md`
- `docs/DATABASE_SCHEMA.md`
- `docs/ML_DATA_GOVERNANCE.md`

## Database and validation

- Pre-migration PostgreSQL revision: `20261125_01`.
- `python -m alembic -c backend/alembic.ini current`: confirmed the pre-migration revision was `20261125_01`.
- `python -m alembic -c backend/alembic.ini upgrade head`: passed; applied only `20261125_02`.
- `python -m alembic -c backend/alembic.ini check`: passed; no new upgrade operations detected.
- PostgreSQL schema inspection: `users`, `projects`, `datasets`, and `alembic_version` exist; the dataset owner/project foreign keys and expected columns were verified.
- `python -m pytest -q backend/tests`: **30 passed** using isolated SQLite databases.
- PowerShell `$env:RUN_POSTGRES_INTEGRATION = '1'; python -m pytest -q backend/postgres_tests`: **4 passed** against the configured local PostgreSQL database. The tests use unique test-owned accounts/projects and temporary files, and remove only their own rows/files.
- `Set-Location frontend; npm test`: **6 passed**.
- `Set-Location frontend; npm run build`: **passed** TypeScript checking and Vite production build.
- `python -m pip show defusedxml python-multipart`: confirmed both parser/upload dependencies are installed.
- Browser smoke test against an isolated temporary SQLite API: account registration, project creation, CSV upload, project listing, and structural preview succeeded.

Test output includes an upstream Starlette/httpx deprecation warning; test results passed.

## Not implemented / limitations

- No S3/object-store integration, malware scanning, download endpoint, audit-event persistence, dataset version history, experiment storage, or retention/backup workflow.
- Parsing is performed in the API process; there is no separate worker or execution timeout. Add reverse-proxy request-body limits and deployment resource controls before production.
- XLSX preview covers the first worksheet. Structural statuses do not imply scientific validation.
- Existing authentication and local PostgreSQL deployment limitations from Task 4A remain; this is not a production security certification.
