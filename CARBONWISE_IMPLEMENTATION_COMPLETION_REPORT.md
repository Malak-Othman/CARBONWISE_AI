# CARBONWISE Implementation Completion Report

**Report date:** 2026-12-04

## 1. Completed implementation

- Preserved the existing Cement Benchmark calculation baseline and two-scenario engineering path.
- Added persisted CCUS process-synthesis records for unit operations, streams, equipment, balance status, warnings, limitations, and missing inputs.
- Added persisted project/workflow run records with stage-level status and blocking reasons.
- Added authenticated scenario synthesis and project workflow API endpoints.
- Connected Process Designer to generate and display the persisted synthesis artifact.
- Kept unsupported and stale engineering models blocked rather than converting them into successful design results.
- Preserved the existing Equation Catalog, technology screening, material qualification, engineering model registry, Phase 3, reporting, and benchmark architecture.

## 2. Exact files changed in this increment

- `backend/app/models/process_design.py`
- `backend/app/models/__init__.py`
- `backend/alembic/versions/20261204_17_ccus_process_workflow.py`
- `backend/app/services/process_synthesis.py`
- `backend/app/api/workflow.py`
- `backend/app/main.py`
- `backend/tests/test_migrations.py`
- `backend/tests/test_process_synthesis.py`
- `frontend/src/api.ts`
- `frontend/src/ProcessDesigner.tsx`

## 3. Database

Migration `20261204_17` creates:

- `ccus_process_synthesis_runs`
- `ccus_workflow_runs`

The migration was upgraded and downgraded in isolated SQLite and passed migration/import tests. It was not applied to the live PostgreSQL database. The live database remained at revision `20261130_11`; the migration head is `20261204_17`.

## 4. API endpoints

- `POST /api/process/projects/{project_id}/scenarios/{scenario_id}/process-synthesis`
- `GET /api/process/projects/{project_id}/scenarios/{scenario_id}/process-synthesis`
- `GET /api/process/projects/{project_id}/workflow`
- `POST /api/process/projects/{project_id}/workflow/run`

## 5. External sources and equations

No scientific source discovery is represented as complete in this increment. The existing catalog retains source-inspected ideal-gas and HFMC records. Unsupported process equations remain blocked and are not claimed as implemented models.

## 6. Technology and material status

- The existing technology screening, material qualification, and material-to-model binding services remain reused.
- Process synthesis is technology-aware for MEA, PSA/VSA, membrane, and calcium-looping model IDs.
- A calcium-looping topology may be generated only as a preliminary/blocked process structure; it is not a complete calciner/solids-design model.
- No unsupported topology or equipment dimension is invented.

## 7. Process synthesis status

- Unit operations are generated from a latest current engineering model run.
- Streams are generated from project gas-stream snapshot/component data and available model outputs.
- Equipment records are generated with an explicit sizing status and source model run reference.
- Known bed-count and bed-volume values are accepted only where present in configuration metadata.
- Model duties/power are attached only when the model output key is explicitly recognized.

## 8. Engineering, economics, environment

- Existing engineering model, Phase 3 TEA, energy, carbon, and scenario comparison services remain the calculation sources.
- This increment adds no fabricated CAPEX, OPEX, avoided-emissions factor, or equipment cost correlation.
- A complete equipment-based CAPEX/OPEX and lifecycle environmental implementation remains incomplete where source-qualified equipment costs and environmental factors are unavailable.

## 9. Frontend

- Process Designer now loads, generates, and displays persisted process synthesis.
- Unit operations, streams, equipment, balance status, missing inputs, warnings, and limitations are visible.
- Dataset, project, scenario, materials, technology screening, Phase 3, process, and report components continue to use the existing API architecture.

## 10. Validation

- Cement Benchmark, engineering model, phase 3, and process design focused suite: **58 passed**.
- Migration, benchmark, and engineering model suite after synthesis changes: **20 passed**.
- Added process-synthesis topology tests: **3 passed**.
- Migration test with isolated SQLite: **passed**.
- Frontend tests: **45 passed**.
- Frontend type-check and Vite production build: **passed**.
- Backend Python compilation: **passed**.
- Pylance diagnostics for the changed workflow/catalog files: **clean**.
- Live PostgreSQL migration/status: intentionally not changed.

## 11. Website acceptance test

The application was started without applying migrations. Browser automation confirmed:

1. Login page and account registration.
2. A test account could sign in.
3. The Cement Benchmark project could be created.
4. The Cement Benchmark workbook could be uploaded through Dataset Explorer.
5. Dataset and file metadata appeared in the running website.
6. Process Designer opened successfully.

The new synthesis/workflow tables could not be exercised in the live browser because the live database has not been authorized or migrated to revision `20261204_17`. Process-equation endpoints on the live database also returned server errors until migration is applied. This is an exact browser-test limitation, not a passed end-to-end claim.

## 12. Remaining blockers

- Authorized migration/import of `20261204_17` and the equation catalog.
- Source-inspected equation acquisition across the unresolved engineering domains.
- Complete process topology/equipment sizing correlations.
- Project-specific equipment purchase-cost and installation-cost correlations.
- Full utility and environmental factor provenance.
- Automatic optimization with bounded, scientifically supported variables and objectives.
- End-to-end browser execution after the live database migration is authorized.

## 13. Status classification

- Benchmark and baseline E2E: **Complete and tested**.
- Process synthesis persistence/API: **Implemented and migration-tested**.
- Process Designer synthesis display: **Implemented but live-database execution remains blocked**.
- Workflow persistence/API: **Implemented but live-database execution remains blocked**.
- Full CCUS TEA, environmental, optimization, and report completion: **Not complete**.

## 14. Financial, environmental, optimization and import increment

### Implemented and tested

- Aggregate and modular TEA now return:
  - annualized CAPEX
  - annual fixed OPEX
  - annual utility cost
  - annual OPEX
  - cost per tonne captured
  - annual and lifetime cash-flow fields
  - NPV
  - IRR
  - ROI
  - payback
  - break-even tonnes where a product price and fixed cost are supplied
- Worked-example TEA tests, blower sizing tests, separator sizing tests,
  synthetic import validation tests and boundary-explicit carbon tests passed.
- Environmental carbon accounting now accepts `thermal`, `fuel`, `auxiliary`,
  `transport`, `storage`, `utilization`, and `other` emission categories.
- The optimizer service now supports:
  - `maximize_co2_capture`
  - `maximize_co2_recovery`
  - `minimize_energy`
  - `minimize_cost_per_tonne`
  - `maximize_net_avoided`
  - `balanced_capture_economics`
- Existing grid, Pareto and one-at-a-time sensitivity services remain
  scientifically limited to the configured process model and valid bounds.
- Equipment sizing now includes blower/fan, heater/cooler/reboiler, and
  separator/flash-vessel/knockout-drum preliminary sizing.
- The synthetic import contract is available without live database writes:
  - `GET /api/synthetic-datasets/schema`
  - `POST /api/synthetic-datasets/validate`
- The live API accepted and classified an isolated synthetic fixture.

### Files added or changed

- `backend/app/services/phase3.py`
- `backend/app/services/mp8.py`
- `backend/app/services/engineering.py`
- `backend/app/services/synthetic_dataset_import.py`
- `backend/app/api/synthetic_dataset.py`
- `backend/app/main.py`
- `backend/app/schemas/mp8.py`
- `backend/tests/test_phase3.py`
- `backend/tests/test_engineering.py`
- `backend/tests/test_synthetic_dataset_import.py`
- `docs/synthetic-engineering-dataset.schema.json`
- `docs/Synthetic_Engineering_Dataset_Mapping.md`
- `backend/tests/fixtures/synthetic_engineering_dataset.json`

### Database status

- Live Alembic head remains `20261204_19`.
- No live PostgreSQL migration was applied during this increment.
- Alembic check reports no new upgrade operations.

### Remaining limitations

- Cost-per-tonne avoided requires a source-qualified net-avoided tonnes result.
- Storage/utilization revenue is not treated as revenue; only explicit,
  separately supplied product revenue is used.
- Equipment costs, utility prices and emission factors remain supplied
  assumptions until the external synthetic catalog is imported.
- A global optimization claim remains excluded.
- Full LCA boundaries, vessel code compliance and vendor-certified sizing
  remain unavailable.

### Exact validation

- Full backend suite: **207 passed**.
- Frontend suite: **45 passed**.
- Frontend production build: **passed**.
- Final migration check: **no new upgrade operations**.
- Live synthetic schema API: **200**, status `ready`.
- Live synthetic validation API: **200**, status `ready`.
- Live `/health` and `/ready`: **200/ready**.

## 16. Final navy-and-white frontend delivery increment

### Implemented and browser-verified

- Added the final navy, dark-navy, secondary-blue, electric-blue, ice-blue,
  white and light-background design system in
  `frontend/src/premiumEngineering.css`.
- Loaded the premium stylesheet after the existing component stylesheet
  so existing layouts and functionality remain available.
- Updated the global sidebar, top bar, navigation states, page surfaces,
  KPI presentation, process visualization, PFD, 3D view and engineering
  workspace panels.
- Verified the premium shell and live project data in the browser.
- Captured premium route screenshots under `screenshots/premium-*.png`.
- Captured a PFD screenshot with the existing persisted `C-201`, `V-201`,
  `H-201`, `S-201`, `E-201`, `C-202` process tags.
- Captured a 3D screenshot showing the selected high-capture TSA scenario,
  persisted equipment tags, process controls and the explicit preliminary
  geometry notice.

### Frontend validation

- `npm run build`: **passed**.
- `npm test -- --run`: **45 passed**.
- Browser login and project selection: **passed**.
- Overview route: **browser-verified**.
- PFD route: **browser-verified**.
- 3D route: **browser-verified**.
- Equipment, technology, material, TEA, carbon and scenario route captures:
  **captured**.

### Final status

- Recoloring-only UI work: superseded by the premium design implementation.
- Reusable frontend visual identity: **implemented**.
- Real process/PFD/3D integration: **implemented and browser-verified**.
- Vendor-certified plant geometry and fabrication accuracy: **blocked**.

## 15. Live financial, environmental and equipment verification increment

### Implemented and live-tested

- TEA aggregate returned `ready` for the base TSA scenario with:
  - Total installed CAPEX
  - Annual fixed OPEX
  - Annual utility cost
  - Annual OPEX
  - Annualized CAPEX
  - Captured tonnes per year
  - Cost per tonne captured
- Carbon accounting returned `ready` with gross capture, residual, indirect
  emissions, net avoided tonnes and specific emissions.
- SLSQP optimization returned `ready` and persisted a 95% upper-bound
  capture solution for the Cement Benchmark TSA case.
- A live blower sizing calculation returned `ready`.
- A live separator sizing calculation returned `ready`.
- Live synthetic dataset schema and validation endpoints returned `ready`.
- Live PDF and XLSX exports were regenerated for the base TSA scenario.

## 16. Final frontend visual implementation increment

### Implemented and browser-verified

- Added `frontend/src/premiumEngineering.css` with the requested navy, dark navy,
  secondary blue, electric-blue accent and light-background palette.
- Applied premium shell styling to the sidebar, top bar, navigation, page
  headings, controls, engineering workspaces and visualization surfaces.
- Reworked the application command center to use an open KPI strip and grouped
  engineering panels rather than a repeated card grid.
- Replaced low-contrast default surfaces with stronger navy text and readable
  secondary text.
- Preserved the existing PFD and Three.js calculations and route workflows.
- Browser screenshots were captured for Overview, Process Designer, PFD,
  Equipment Explorer, Plant 3D, and the remaining major engineering routes.

### Files changed

- `frontend/src/main.tsx`
- `frontend/src/premiumEngineering.css`
- Existing route components and shared visualization components were preserved;
  no backend calculation or report implementation was replaced.

### Verification

- Frontend production build: **passed**.
- Frontend tests: **45 passed**.
- Live browser route loop: **passed**.
- PFD and Plant 3D screenshots: **captured and inspected**.

### Implemented but not fully source-validated

- Equipment purchase cost remains a synthetic/project assumption until an
  external equipment catalog is imported.
- Product revenue and NPV/IRR/payback fields remain unavailable or
  assumption-dependent until explicit revenue and fixed-cost inputs exist.
- Thermal, fuel, transport, storage and utilization factors are accepted but
  require source-qualified values for final environmental conclusions.
- Blower and separator results are preliminary sizing calculations, not
  mechanical-code compliance results.

### Waiting for external dataset

- A machine-readable synthetic import schema and mapping document exist.
- The import API validates accepted, rejected and unmapped records.
- Persistence into project datasets/scenarios is not claimed until the
  external synthetic database is supplied.

### Migration status

- No new migration was created or applied in this increment.
- Live/current migration remains `20261204_19`.
- Alembic check reports no pending upgrade operations.

## 17. Focused Process Designer PFD continuation

### Implemented

- Moved the persisted PFD component to the first content element below the
  Process Designer route heading and kept it outside Advanced Settings.
- Kept the PFD at full available content width with the existing zoom,
  fit/reset and equipment/stream inspector interactions.
- Added recognizable pump and separator/vessel vector symbols alongside the
  existing column, exchanger and blower/compressor SVG representations.
- Replaced the duplicate PFD instance at the bottom of the old page workflow
  with the single PFD-first persisted implementation.
- Contained process/adsorption inputs, equation catalog, toolbar,
  Engineering Basis and the process workflow behind a collapsed
  `Advanced Settings · Process inputs, assumptions and configuration`
  details section.
- Preserved the existing process synthesis, scenario, equipment, stream,
  calculation and input APIs; no backend files or live database records were
  changed in this increment.

### Exact files changed

- `frontend/src/ProcessDesigner.tsx`
- `frontend/src/premiumEngineering.css`
- `CARBONWISE_IMPLEMENTATION_COMPLETION_REPORT.md`

### Validation

- `git diff --check`: **passed**.
- `npm run build`: **passed**.
- Frontend test suite: **45 passed**.
- Browser route check: the existing authenticated browser session had expired;
  the route was not visually claimed as passed under this focused continuation.
  The app returned the login page after navigation, without changing data.
- PFD-specific browser screenshot: **not recaptured** in this continuation
  because the authenticated live session was unavailable.

### Remaining PFD limitations

- Vendor-qualified dimensions and mechanical drawings remain unavailable.
- Stream values remain visible only when persisted process synthesis supplies
  a value; unavailable values continue to be marked rather than inferred.
- The PFD is process-topology-driven rather than a construction-ready P&ID.
