# Phase 6 Process Design and Industrial Engineering Report

## Final status

**SOFTWARE COMPLETE — INDUSTRIAL ENGINEERING VALIDATION NOT ACHIEVED**

The process-design workflow is connected across the existing engineering, adsorption, equipment, Phase 3 impact/TEA, Phase 5 ML, optimization, scenario, and export services. Final mechanical, safety, and industrial process certification remains unavailable.

## Implemented modules

- Connected process-chain calculation dispatch with:
  - process basis
  - component and total mass balance
  - CO2 inlet, capture, outlet, recovery, and closure
  - adsorbent working capacity
  - preliminary adsorbent inventory
  - adsorption and regeneration cycles
  - explicit sensible-energy duty
  - adsorption bed, heat exchanger, compressor, and pump sizing
  - emissions and carbon accounting
  - economics
- Scenario duplication and operating-overrides editing.
- Scenario calculation history and persisted run retrieval.
- Existing CSV, XLSX, and PDF export updated to identify Phase 5 exploratory ML and Phase 6 preliminary engineering status.
- Explicit `process_chain` calculation type in backend schemas and frontend controls.
- Phase 6 process-chain test that verifies core readiness independently from optional carbon/economic inputs.
- Minimize-energy optimization objective connected to the actual sensible-duty calculation.
- Constraint feasibility and infeasible-candidate rejection remain enforced by existing SLSQP logic.
- Phase 5 exploratory model remains blocked from approved engineering decisions.

## Equations and supported calculations

Existing supported equations include:

- Component mass flow: `component_mass_flow = total_mass_flow * component_mass_fraction`
- CO2 capture: `captured_CO2 = inlet_CO2 * capture_fraction`
- CO2 recovery: `product_CO2 / inlet_CO2`
- Working capacity: adsorption capacity minus regeneration capacity on a consistent basis
- Preliminary inventory: `captured_CO2_mass_flow * cycle_time / working_capacity`
- Sensible duty: `Q(kW) = mass_flow(kg/s) * cp(kJ/kg-K) * deltaT(K)`
- Adsorption column area: `flow(m3/s) / superficial_velocity(m/s)`
- Column diameter: `sqrt(4 * area / pi)`
- Heat-exchanger area: `duty(W) / (U(W/m2-K) * deltaT(K))`
- Compressor preliminary shaft power: explicit pressure-rise, flow, and efficiency screening
- Pump preliminary hydraulic power: `rho*g*head*flow/efficiency`

All valid numerical results use the existing dimensional checks and unit conversions.

## Unsupported or blocked correlations

- No dynamic adsorption or breakthrough correlation was added.
- No validated pressure-drop correlation was added.
- No final bed utilization, wall thickness, pressure rating, corrosion allowance, or safety-factor calculation was added.
- No final heat-exchanger, vessel, blower/compressor, or pump vendor design was added.
- No adsorption-kinetic, nonlinear degradation, or validated regeneration-enthalpy correlation was added.
- The existing exploratory Phase 5 XGBoost model is not used in process optimization or represented as an adsorption correlation.
- TEA, carbon, and cost outputs remain blocked unless explicit external inputs are supplied.

## Scenario workflow

Supported scenario operations:

- Create
- Edit name and notes
- Edit operating overrides
- Duplicate
- Set active
- Run individual calculations
- Run the process chain
- View persisted calculation history
- Compare scenario inputs and persisted calculations
- Export CSV, XLSX, and PDF reports

All operations retain project ownership and CSRF/authentication behavior.

## Optimization

Existing optimization supports capture and recovery objectives plus explicit sensible-energy minimization.

Feasibility controls include:

- Supported decision-variable bounds
- Finite numeric bounds
- Capture fraction in [0,1]
- Baseline and initial candidate validation
- Constraints supplied to SciPy
- Final constraint revalidation
- Rejection of infeasible, non-finite, or non-converged solutions

The optimizer reports local mathematical convergence only and no global optimum or industrial validation.

## ML propagation

- Phase 5 XGBoost is still exploratory and not scientifically validated.
- It is not used to drive Phase 6 process sizing or optimization.
- Export reports identify this model status and the preliminary engineering status.

## Report generation

CSV, XLSX, and PDF exports use persisted calculation runs and scenario snapshots. Reports identify:

- scenario inputs
- calculation results
- missing inputs
- warnings
- stale snapshot status
- calculation versions
- Phase 5 ML status
- Phase 6 industrial-validation status

## Tests and actual results

- `python -m pytest -q backend/tests/test_engineering.py backend/tests/test_phase3.py backend/tests/test_mp8.py` — 38 passed.
- `python -m pytest -q backend/tests` — 107 passed, 6 deprecation warnings.
- `npm test -- --run` — 20 passed.
- `npm run build` — passed; Vite emitted bundle-size advisories only.
- `python -m compileall -q backend scripts` — passed.
- `python -m alembic -c backend/alembic.ini heads` — `20261130_10 (head)`.
- `python -m alembic -c backend/alembic.ini current` — `20261130_10 (head)`.
- `python -m alembic -c backend/alembic.ini check` — no new upgrade operations detected.
- Protected dataset SHA-256 verification:
  - Raw workbook match
  - Cleaned dataset match
  - Modeling dataset match

## Exact implementation files

- `backend/app/services/engineering.py`
- `backend/app/services/mp8.py`
- `backend/app/services/reports.py`
- `backend/app/api/process_design.py`
- `backend/app/schemas/process_design.py`
- `backend/app/schemas/engineering.py`
- `backend/tests/test_engineering.py`
- `backend/tests/test_phase3.py`
- `frontend/src/ProcessDesigner.tsx`
- `frontend/src/api.ts`
- `docs/PHASE_6_PROCESS_DESIGN_AND_INDUSTRIAL_ENGINEERING_REPORT.md`

## Remaining industrial evidence

- Verified adsorbent capacity and regeneration evidence
- Breakthrough and mass-transfer data
- Equipment pressure-drop and utilization correlations
- Pressure/temperature operating envelopes
- Safety factors, materials, corrosion, and pressure-vessel design evidence
- Vendor equipment specifications
- Verified heat duties and utility factors
- Site utility and economic inputs
- Scientific reviewer approval for any process optimization used downstream
