# Master Prompt 7 Implementation Report

## Summary

Implemented an additive scientific-foundation workflow inside the existing CARBONWISE AI application. It reuses project ownership, literature reference cases, process scenarios, calculation runs, authentication, and CSRF protection. No scientific observations or verified values were seeded.

## Existing architecture and implementation gaps

The application uses FastAPI, SQLAlchemy/Alembic, PostgreSQL, and a React/TypeScript frontend. Before this milestone, it already provided owner-scoped process/literature records, per-parameter evidence, acquisition imports, scenario snapshots, and immutable calculation runs. It did not have a general scientific parameter registry, append-only engineering design-basis versions, a persistent prioritized data-gap report, or adsorbent working-capacity/inventory calculations.

The existing literature and process records are retained and displayed rather than copied into a parallel evidence system. Laboratory evidence remains distinct from pilot or industrial performance.

## Implemented

- **Scientific parameter registry:** records exact value text and unit; source class, DOI/document/URL/location, acquisition method, confidence, context, limitations, reviewer note, approval state, and recorded/review timestamps. Optional links point to existing literature cases or calculation runs.
- **Evidence governance:** source-backed records are not automatically verified. The reviewer-only endpoint requires a value, identifiable source, source location, acquisition method, and reviewer note. A design-basis field becomes verified only when linked to a verified registry record.
- **Versioned design basis:** append-only, optimistic-concurrency versions cover process definition, feed gas, adsorbent, operating conditions, and equipment. Fields preserve value, unit, source, status, required/optional flag, acquisition status, responsible party, and evidence notes. Empty values remain null.
- **Prioritized data gaps:** reports required missing or unverified inputs in P1/P2/P3 order with reason, recommended acquisition method, accepted source classes, responsibility, and missing evidence.
- **Acquisition templates:** header-only CSV templates for adsorption experiments, regeneration experiments, equipment specifications, and pilot measurements; the existing project templates for feed gas, operating conditions, adsorbent properties, and process configurations remain available. Imports enforce exact headers, valid finite numbers/units, known concentration ranges, duplicate-key checks, consistent grouped conditions, and an atomic project-scoped write. Registry records can be exported as CSV.
- **Calculations:** adds working capacity as `adsorption_capacity - regeneration_capacity` for matching stated units; adds a preliminary inventory estimate as `captured_CO2_mass_flow * cycle_time / working_capacity`, only for an explicitly stated `kg CO2/kg adsorbent` unit and supported cycle-time units. Each run preserves the exact scenario and design-basis snapshots, input hash, source links, method, and limitations.
- **Energy-duty structure:** exposes an explicit regeneration-duty equation structure and required evidence terms. The energy calculation remains blocked until its boundary, mass flows, enthalpy/heat-capacity data, reference states, losses, and recovery are supported.
- **Frontend:** adds a Scientific Foundation navigation page with Registry, Literature & Evidence, Engineering Design Basis, Data Gaps, Engineering Calculations, and Data Acquisition sections. It uses the shared authenticated API and existing project/scenario context.

## API and database

New scientific-foundation endpoints are documented in [API.md](./API.md). The additive migration is `20261126_06_scientific_foundation.py`, which creates:

- `scientific_parameter_records`
- `engineering_design_basis_versions`

MP7 calculations reuse `calculation_runs`. The repository Alembic chain reports `20261126_06 (head)`. The migration test upgrades and downgrades the full chain on SQLite. An existing PostgreSQL deployment must apply the new migration before using these endpoints; no deployment database was changed as part of this task.

## Validation and tests

- Backend: **67 passed**, 6 deprecation warnings.
- Frontend tests: **19 passed**.
- Production frontend build: **passed**. Vite reports a 518.8 kB `ScientificScenes` chunk warning; build output succeeds.
- Migration chain: **`20261126_06 (head)`**; SQLite full upgrade/downgrade test passed.
- Pylance diagnostics on the new scientific API, schema, service, and edited engineering route: **no diagnostics**.
- Health endpoint is covered by the backend TestClient suite. No separate live-server or browser end-to-end session was run.
- Protected dataset hashes are unchanged:
  - `data/raw/dataset.xlsx`: `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`
  - `data/processed/cleaned_dataset.csv`: `b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b`
  - `data/processed/modeling_dataset.csv`: `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b`

## Missing scientific inputs and limitations

No industrial source, flue-gas composition, pilot operating conditions, adsorbent measurements, equipment specification, or pilot measurement was fabricated or selected. The project still needs sourced inputs for actual feed flow and wet/dry composition; contaminants; material identity/loading; comparable adsorption and regenerated capacities; density; humidity, cycle time, kinetics, and stability; equipment and utility specifications; and heat-capacity/enthalpy, duty-boundary, loss, and recovery data.

The working-capacity and inventory calculations are preliminary accounting only. They do not model cyclic breakthrough, mass transfer, degradation, heat integration, process dynamics, scale-up margins, equipment sizing, or validated pilot performance. Uncertainty propagation and a pilot-validated energy/process simulation remain future work.

## MP8 prerequisites

Before optimization or scale-up, select and document the industrial source and process boundary; acquire reviewed, directly supported feed, adsorbent, cycle, regeneration, and equipment data; establish measurement methods, uncertainty, and validation domains; close the relevant mass and energy balances; and obtain reviewer approval for each source-backed input. Do not treat the current preliminary calculations as pilot validation or optimization readiness.

## Files changed for this implementation

- `backend/alembic/versions/20261126_06_scientific_foundation.py`
- `backend/app/main.py`
- `backend/app/api/engineering.py`
- `backend/app/api/scientific_foundation.py`
- `backend/app/models/__init__.py`
- `backend/app/models/scientific_foundation.py`
- `backend/app/schemas/engineering.py`
- `backend/app/schemas/scientific_foundation.py`
- `backend/app/services/engineering.py`
- `backend/app/services/scientific_foundation.py`
- `backend/tests/test_engineering.py`
- `backend/tests/test_migrations.py`
- `backend/tests/test_scientific_foundation.py`
- `frontend/src/App.tsx`
- `frontend/src/api.ts`
- `frontend/src/ScientificFoundation.tsx`
- `frontend/src/styles.css`
- `frontend/tests/api.test.mjs`
- `docs/API.md`
- `docs/DATABASE_SCHEMA.md`
- `docs/templates/adsorption_experiment.csv`
- `docs/templates/regeneration_experiment.csv`
- `docs/templates/equipment_specification.csv`
- `docs/templates/pilot_measurement.csv`
- `docs/MASTER_PROMPT_7_IMPLEMENTATION_REPORT.md`

No commit or push was created.
