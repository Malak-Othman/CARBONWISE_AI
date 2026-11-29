# Phase 3 Carbon Accounting, Energy Analysis, and TEA Report

## Implemented modules

- Steady-state CO2 mass balance with capture, uncaptured, product, recovery, residual, and closure outputs.
- Gross captured CO2 separated from attributable and net avoided CO2.
- Explicit utility and duty accounting for electricity, thermal energy, heating, cooling, and regeneration energy.
- Modular TEA with equipment purchase costs, installation and contingency factors, annualized CAPEX, OPEX, and cost-per-tonne outputs.
- One-at-a-time sensitivity that recalculates carbon, energy, and TEA outputs.
- Project-owned persistence and history for carbon, energy, TEA, and sensitivity runs.
- Project-owned scenario comparison for persisted Phase 3 runs.
- Connected React workflow pages for carbon impact, investment, and scenario comparison.

## Equations and units

- SI mass unit internally: kg/s.
- Captured CO2: `captured_CO2 = inlet_CO2 * capture_fraction`.
- Uncaptured CO2: `uncaptured_CO2 = inlet_CO2 - captured_CO2`.
- Capture fraction: `captured_CO2 / inlet_CO2`.
- Recovery fraction: `product_CO2 / inlet_CO2`; it is not silently equated to capture fraction.
- Mass residual: `captured_CO2 + uncaptured_CO2 - inlet_CO2`.
- Balance closure: `(captured_CO2 + uncaptured_CO2) / inlet_CO2 * 100%`.
- Net avoided CO2: `gross_CO2_captured - attributable_emissions`.
- Annual captured tonnes use explicit operating hours and a kg/s-to-tonne/hour conversion.
- Specific electricity: `kWh/h / tonne_CO2/h`.
- Annual consumption: `consumption_per_hour * operating_hours_per_year`.
- Annualized CAPEX: `CRF * total_installed_CAPEX`.
- CRF: `r(1+r)^n / ((1+r)^n - 1)`; `1/n` is used for a zero discount rate.
- Cost per tonne captured: `total_annual_cost / annual_CO2_captured_tonnes`.
- Cost per tonne avoided is reported only when annual net avoided CO2 is positive.

## API endpoints

All calculation endpoints require authentication and project ownership.

- `POST /api/mp8/projects/{project_id}/carbon-runs`
- `GET /api/mp8/projects/{project_id}/carbon-runs`
- `GET /api/mp8/projects/{project_id}/carbon-runs/{run_id}`
- `POST /api/mp8/projects/{project_id}/energy-runs`
- `GET /api/mp8/projects/{project_id}/energy-runs`
- `GET /api/mp8/projects/{project_id}/energy-runs/{run_id}`
- `POST /api/mp8/projects/{project_id}/tea-runs`
- `GET /api/mp8/projects/{project_id}/tea-runs`
- `GET /api/mp8/projects/{project_id}/tea-runs/{run_id}`
- `POST /api/mp8/projects/{project_id}/sensitivity-runs`
- `GET /api/mp8/projects/{project_id}/sensitivity-runs`
- `GET /api/mp8/projects/{project_id}/sensitivity-runs/{run_id}`
- `POST /api/mp8/projects/{project_id}/phase3/scenario-comparison`

Scenario IDs are validated against the project and owner. Unauthorized project or run access returns a project/run not found response.

## Database changes

Migration `20261130_10_phase3_energy_sensitivity` adds:

- `mp3_energy_runs`
- `mp3_sensitivity_runs`

Existing Phase 3 migrations already provide `mp3_carbon_runs` and `mp3_tea_runs`. Snapshot JSON preserves inputs and scenario context. Every run stores status, hash, method, results, missing inputs, and warnings.

## Frontend workflows

- Carbon Impact uses the connected carbon and history workflow.
- Investment Center uses the connected TEA, CAPEX/OPEX, and history workflow.
- A shared Phase 3 workspace exposes carbon, energy, TEA, and sensitivity tabs.
- Scenario Comparison includes engineering and persisted Phase 3 carbon/energy/TEA comparisons.
- The interface displays loading, ready, blocked, validation, and failure states and displays missing inputs and provenance warnings.

## Data provenance

No default emission factor, utility price, equipment cost, CAPEX multiplier, exchange rate, or scientific correlation is invented.

Emission-factor metadata is represented with value, unit, geography, reference year, source title or identifier, URL or DOI, provenance status, and user-supplied/source-verified status. Missing factors leave the dependent annual-emissions result unavailable.

Cost inputs require numeric value, currency, unit/basis, time basis, and source or user-assumption label. Incompatible currencies and units are rejected or kept separate rather than combined.

## Assumptions and limitations

- The existing steady-state process model supplies capture and inlet/outlet flows.
- Energy accounting uses explicitly supplied consumption or duty values; no unsupported thermodynamic correlations are inferred.
- TEA is modular and does not invent equipment correlations or financing terms.
- Sensitivity is one-at-a-time and does not claim global optimization or correlated effects.
- Scenario comparison compares the latest persisted run for each scenario and module.
- Net avoided emissions are never substituted with gross capture.

## External data still required

- Verified grid or process electricity emission factors for the relevant geography and year.
- Thermal and fuel emission factors when thermal emissions are to be calculated.
- User/quotation equipment costs and explicit installation/contingency factors.
- Currency-specific utility prices, annual cost bases, and operating hours.
- Adsorbent replacement quantity/frequency and maintenance/labor assumptions.
- Verified project lifetime and discount-rate assumptions.

## Validation commands and actual results

- `python -m compileall -q backend` - passed.
- `python -m pytest -q backend/tests/test_phase3.py backend/tests/test_migrations.py` - 11 passed.
- `python -m pytest -q backend/tests/test_auth_projects.py backend/tests/test_process_design.py` - 31 passed.
- `python -m pytest -q backend/tests` - 98 passed, 6 deprecation warnings.
- `npm test -- --run` in `frontend` - 20 passed.
- `npm run build` in `frontend` - passed; production bundle generated. Vite reported only a bundle-size advisory.
- `python -m alembic -c backend/alembic.ini heads` - reported `20261130_10 (head)`.
- Protected dataset SHA256 verification - matched `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b`.

## Known environmental note

The initial `pytest` executable invocation failed during module collection because the environment did not place the repository root on `sys.path`. The same tests passed with `python -m pytest`, which is the valid repository-root invocation used for validation.
