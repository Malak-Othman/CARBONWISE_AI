# End-to-End Validation Report

## Automated validation

- Full backend suite: execute with `python -m pytest backend/tests -q`.
- Full frontend suite: execute with `cd frontend && npm test`.
- Frontend build: execute with `cd frontend && npm run build`.
- Migration current-head check: `python -m alembic -c backend/alembic.ini current`.
- Protected hashes: verify with `Get-FileHash`.

Actual final validation:

- Backend: 86 passed, 6 deprecation warnings.
- Frontend: 20 passed.
- Production build: passed.
- Migration head: `20261129_09`.
- Alembic check: no new upgrade operations detected.
- Protected-dataset hashes: unchanged.

## Covered integration tests

- Authentication and project ownership.
- Scenario creation and owner scoping.
- Calculation-run persistence.
- ML dataset governance and blocked training.
- Optimization and blocked behavior.
- TEA/carbon run persistence.
- Visualization snapshot owner/scenario consistency.
- CSV/XLSX/PDF export validity.
- Cross-project/cross-scenario denial.

## Browser testing

No browser automation tool was available in the completed run. Browser end-to-end acceptance remains a manual test step.
