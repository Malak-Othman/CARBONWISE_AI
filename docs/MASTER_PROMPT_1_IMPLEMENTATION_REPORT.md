# Master Prompt 1 Implementation Report

## Summary

Implemented the multi-industry data foundation and authenticated, project-scoped Process Designer in the existing CARBONWISE AI application. Existing authentication, project ownership, dataset processing/lineage, and Material Lab records are reused. The application stores descriptive inputs and scenario snapshots; it does not calculate process performance.

## Reused and added components

- Reused the existing authenticated project and owner-scoping patterns.
- Reused processed dataset records and explicit processing mappings when importing a gas-stream row.
- Reused existing Material Lab material records instead of adding a second material model.
- Added registries for the seven requested industry labels and the initial capture-technology scope label. No reference cases, plant data, literature values, performance defaults, or material-property defaults are seeded.
- Added project-owned emission sources, gas streams, literature reference cases, process configurations, and draft scenario snapshots.
- Added a responsive Process Designer in the existing React application. It supports manual entry, explicitly mapped processed-dataset rows, scenario completeness warnings, and scenario comparison.
- Added eight header-only CSV acquisition templates. They contain no fabricated data rows.

## Scientific controls and limitations

- Values remain recorded as supplied, with units and optional unit-source metadata. The system does not normalize or convert values, infer units, fill missing inputs, or modify source datasets.
- Total pressure and CO2 partial pressure are separate inputs. Equilibrium capacity is not substituted for working capacity.
- Literature cases begin unverified. A DOI, URL, citation, or metadata alone is not treated as primary-source verification. The reviewer transition requires source evidence fields and a reviewer note, but the application does not independently verify access to the original source.
- Scenario validation reports missing inputs and warnings; it does not establish scientific validity.
- Phase 3 remains **NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION**. No model was trained and no predictions, performance estimates, mass/energy balances, carbon accounting, economics, or optimization were added.

## Database and API

- Added additive Alembic migration `20261125_04_process_design_data_foundation.py`, dependent on `20261125_03`. Previously applied migration files were not edited.
- The migration was applied to the configured PostgreSQL database. Current revision is `20261125_04` (head); `alembic check` reports no new upgrade operations.
- Added tables for industry and capture-technology registries, project sources, gas streams, literature cases, process configurations, and scenarios.
- Process endpoints are mounted under `/api/process`. They include:
  - `GET /industries`
  - Project-scoped `GET`/`POST` for `technologies`, `sources`, `gas-streams`, `reference-cases`, `configurations`, and `scenarios`
  - `POST /projects/{project_id}/gas-streams/from-dataset`
  - `POST /reference-cases/{case_id}/verification`
  - Project-scoped `GET`/`PATCH`/`DELETE /projects/{project_id}/scenarios/{scenario_id}`
- All process endpoints require authentication; mutations require CSRF protection. Project records are owner-scoped. Cross-project references are rejected as not found.

## Files created

- `backend/app/models/process_design.py`
- `backend/app/schemas/process_design.py`
- `backend/app/api/process_design.py`
- `backend/app/services/process_design.py`
- `backend/alembic/versions/20261125_04_process_design_data_foundation.py`
- `backend/tests/test_process_design.py`
- `frontend/src/ProcessDesigner.tsx`
- `docs/INDUSTRY_SOURCE_ARCHITECTURE.md`
- `docs/PROCESS_DATA_ACQUISITION_PLAN.md`
- `docs/SOURCE_VERIFICATION_WORKFLOW.md`
- `docs/PROCESS_INPUT_DICTIONARY.md`
- `docs/MISSING_PROCESS_INPUT_REGISTER.md`
- `docs/PROCESS_DESIGNER.md`
- `templates/capture_technologies.csv`
- `templates/economic_inputs.csv`
- `templates/energy_and_emissions.csv`
- `templates/flue_gas_composition.csv`
- `templates/industrial_source_metadata.csv`
- `templates/operating_conditions.csv`
- `templates/process_configurations.csv`
- `templates/sorbent_properties.csv`
- `docs/MASTER_PROMPT_1_IMPLEMENTATION_REPORT.md`

## Files modified

- `backend/app/main.py`
- `backend/app/models/__init__.py`
- `backend/app/schemas/auth.py`
- `backend/tests/test_migrations.py`
- `backend/postgres_tests/test_postgres_integration.py`
- `frontend/src/App.tsx`
- `frontend/src/api.ts`
- `frontend/src/styles.css`
- `frontend/tests/api.test.mjs`
- `docs/API.md`
- `docs/CORE_DATA_ARCHITECTURE.md`
- `docs/DATABASE_SCHEMA.md`
- `docs/ML_DATA_GOVERNANCE.md`

## Validation results

| Validation | Result |
|---|---|
| `python -m pytest -q backend/tests` (SQLite) | **42 passed**, 3 deprecation warnings |
| `RUN_POSTGRES_INTEGRATION=1 python -m pytest -q backend/postgres_tests/test_postgres_integration.py` | **6 passed** against PostgreSQL, 1 deprecation warning |
| `npm test` | **9 passed** |
| `npm run build` | **Passed** (`tsc --noEmit` and Vite production build) |
| `alembic current` | **20261125_04 (head)** |
| `alembic check` | **No new upgrade operations detected** |
| Acquisition-template CSV check | **8 passed**; each has a non-empty header and no data rows |
| Protected data SHA-256 checks | **All 3 matched** the recorded Phase 3 baselines (below) |
| Browser-level smoke test | **Not run**; integrated browser connection timed out before opening the local app |

Protected file hashes verified:

| File | SHA-256 |
|---|---|
| `data/raw/dataset.xlsx` | `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce` |
| `data/processed/cleaned_dataset.csv` | `b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b` |
| `data/processed/modeling_dataset.csv` | `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b` |

No protected research dataset or Phase 3 decision file was modified.

## Remaining limitations

- No process calculations, validated engineering methods, or calculation result lineage are implemented.
- Built-in industry and technology entries are labels only; users must supply and trace actual cases and operating data.
- The verification workflow records reviewer action and evidence metadata but does not independently establish that a source was accessed or that its interpretation is correct.
- Browser automation remains unverified because the integrated browser did not connect. Automated API/component tests, backend suites, migration checks, template checks, and the production build passed.

## Recommended next master prompt

**CARBONWISE AI — MASTER PROMPT 2: Validated Engineering Calculations and Carbon Accounting**

Define approved calculation methods, units/bases, input requirements, uncertainty and provenance before implementation. Keep results traceable to immutable scenario inputs and do not treat literature benchmarks as plant measurements. Implement only calculations supported by an agreed engineering basis; retain the existing Phase 3 predictive-modeling blocker and do not add optimization or economics unless explicitly included in that next scope.
