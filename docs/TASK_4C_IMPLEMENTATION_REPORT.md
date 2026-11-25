# Task 4C Implementation Report

## Summary

Task 4C adds an owner-scoped scientific data processing/lineage layer, project material records and comparison UI, and model-registry metadata. The uploaded file remains the exact original; all processing writes a separate versioned private derivative. No research workbook, cleaned/modeling research dataset, or Phase 3 decision was intentionally changed.

The Phase 3 decision remains **NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION**. No model was trained, no prediction/evaluation metric was generated, and no scientific cohort or feature was approved.

## Implemented and tested

- Processing versions verify original size and SHA-256, preserve source values in a separate JSONL artifact, store derivative hash/version/steps/mappings, and report missing, duplicate, malformed-width, invalid-type, and formula-cell observations.
- Validation reports explicitly remain `not_assessed` and `scientifically_verified: false`. Formula text and cached values are preserved separately; formulas are not evaluated.
- Owner-scoped APIs provide processing history, validation report, lineage, material CRUD/revisions, dataset-row material import, registry metadata, model availability, and unavailable prediction response.
- Material Lab provides project selection, manual properties with units/classification/provenance, explicit mapped-row import, CRUD, revision display, side-by-side comparison without unit conversion, and a visible prediction-unavailable state.
- Model registry approval remains blocked by the active Phase 3 decision. There is no training or inference provider.
- Dataset and project deletion are restricted where dependent lineage exists.

## Database

- Local PostgreSQL 19 database: `carbonwise_ai`.
- Previous revision: `20261125_02`.
- Applied additive migration: `20261125_03` (`20261125_02 -> 20261125_03`).
- Earlier migrations were not edited.
- `python -m alembic -c backend/alembic.ini current`: `20261125_03 (head)`.
- `python -m alembic -c backend/alembic.ini check`: `No new upgrade operations detected.`
- PostgreSQL integration test fixture verified the expected Task 4C tables.
- Test cleanup audit found zero `cw_pg_it_` test users and zero associated test projects, datasets, processed datasets, or materials.

## Validation commands and results

| Command | Result |
|---|---|
| `python -m pytest -q backend/tests` | 36 passed (SQLite, isolated temporary databases); 1 existing Starlette/httpx deprecation warning |
| `$env:RUN_POSTGRES_INTEGRATION = '1'; python -m pytest -q backend/postgres_tests` | 5 passed against local PostgreSQL 19; 1 existing Starlette/httpx deprecation warning |
| `python -m compileall -q backend` | Passed |
| `npm --prefix frontend test` | 8 passed, including Material Lab API/mapping and unavailable-prediction cases |
| `npm --prefix frontend run build` | TypeScript check and Vite production build passed |
| Playwright browser smoke with a temporary isolated SQLite API | Created a synthetic project and two synthetic material records; verified comparison, warning for differing units without conversion, and unavailable-model state. No research data was used. |
| `python -m alembic -c backend/alembic.ini upgrade head` | Applied only migration `20261125_03` |
| `python -m alembic -c backend/alembic.ini check` | No schema drift |

Protected SHA-256 baselines from `PHASE_3_FINAL_ML_READINESS_DECISION.md` were rechecked:

- `data/raw/dataset.xlsx`: `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`
- `data/processed/cleaned_dataset.csv`: `b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b`
- `data/processed/modeling_dataset.csv`: `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b`

## Implemented but not production/integration-complete

- PostgreSQL integration covers migration/schema, authenticated processing, structural report, original preservation, material CRUD/revision/import, and cross-user isolation. It does not make these APIs production-ready.
- Browser smoke exercised manual entry and comparison against a temporary SQLite API. Dataset-backed row import is covered by SQLite/PostgreSQL API tests, not by the browser smoke.
- Processing runs synchronously in the API request. Large-file worker isolation, cancellation, and processing-version deletion are not implemented.

## Designed but not implemented

- Model training, artifact loading/serving, evaluation and comparison execution, prediction uncertainty, and applicability-domain computation.
- Research source verification, target comparability adjudication, Phase 3 feature approvals, shared dataset curation, and model approval.
- Experiment storage, calculation/analysis runs, reports, audit-event persistence, object storage, and global contribution/consent workflows.

## Remaining security and scientific limitations

- Local email/password authentication still lacks email verification, password reset, rate limiting, refresh-token rotation, audit-event persistence, production TLS/reverse-proxy hardening, and deployment controls.
- Project data uses a private local filesystem directory; production object storage, malware scanning, retention/backup policy, and restore drills are not configured.
- The reviewer flag has no public self-promotion path but requires controlled database/administrative provisioning. It does not override the scientific approval gate.
- Structural/type checks and user-entered mappings do not constitute scientific validation or source verification.

## Files changed for Task 4C

Backend: `backend/app/models/user.py`, `backend/app/models/__init__.py`, `backend/app/api/deps.py`, `backend/app/main.py`, `backend/app/api/datasets.py`, `backend/app/api/projects.py`, `backend/app/models/pipeline.py`, `backend/app/models/ml.py`, `backend/app/schemas/scientific.py`, `backend/app/services/scientific_pipeline.py`, `backend/app/services/prediction.py`, `backend/app/api/scientific.py`, `backend/alembic/versions/20261125_03_scientific_pipeline_ml_material_lab.py`, `backend/tests/test_migrations.py`, `backend/tests/test_scientific_pipeline.py`, and `backend/postgres_tests/test_postgres_integration.py`.

Frontend: `frontend/src/api.ts`, `frontend/src/App.tsx`, `frontend/src/DatasetExplorer.tsx`, `frontend/src/ScientificDataPipeline.tsx`, `frontend/src/MaterialLab.tsx`, `frontend/src/styles.css`, and `frontend/tests/api.test.mjs`.

Documentation: `docs/CORE_DATA_ARCHITECTURE.md`, `docs/DATABASE_SCHEMA.md`, `docs/ML_DATA_GOVERNANCE.md`, `docs/API.md`, `docs/SCIENTIFIC_DATA_PIPELINE.md`, `docs/DATA_LINEAGE_AND_VALIDATION.md`, `docs/MODEL_REGISTRY_LIFECYCLE.md`, `docs/MATERIAL_LAB.md`, and this report.
