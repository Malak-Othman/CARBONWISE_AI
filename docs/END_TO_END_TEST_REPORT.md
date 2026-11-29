# End-to-End Test Report

## Executed focused validation

- `python -m pytest -q backend/tests/test_engineering.py backend/tests/test_process_design.py backend/tests/test_migrations.py`: 20 passed.
- `npm test`: 11 passed.
- `npm run build`: passed.

## Executed complete validation

- `python -m pytest -q backend/tests`: 55 passed.
- `RUN_POSTGRES_INTEGRATION=1 python -m pytest -q backend/postgres_tests/test_postgres_integration.py`: 6 passed.
- `npm test`: 11 passed.
- `npm run build`: passed.
- `alembic ... current`: `20261125_05 (head)`.
- `alembic ... check`: no new upgrade operations detected.
- Protected SHA-256 hashes: all three matched.
- Backend `/health`: returned `{"status":"ok"}`.
- Frontend HTTP check: returned 200.

## Coverage added or retained

- Calculation-run reproducibility and traceability
- Owner isolation
- Blocked optimization behavior
- Scenario comparison no-ranking behavior
- CSV, XLSX, and PDF export content
- Missing-input and incomplete report behavior

## Remaining browser validation

Integrated-browser automation may be unavailable if CDP connection cannot be established. Browser results must not be claimed without a successful automation execution.
