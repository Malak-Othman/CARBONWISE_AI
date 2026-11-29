# Phase 2 Engineering and Mathematical Remediation Report

## 1. Initial baseline

- Branch: `main`
- Migration head: `20261129_09`
- Existing focused engineering/MP8/Phase 3 baseline: 25 passed.
- Git worktree contained existing uncommitted project work. It was preserved.
- Protected datasets were not modified.

## 2. Confirmed defects

### Adsorbent ranking

- Raw numerical capacities were compared without unit conversion.
- Equivalent `mmol/g` and `mol/kg` values were treated as incompatible.
- Arbitrary adsorption normalization thresholds used `/5.0` and `/3.0`.
- Unsupported units could remain part of scoring logic.
- Negative and missing capacities could receive incomplete handling.

### Engineering mass balance

- Molar-flow conversion used inconsistent molecular-mass units.
- `kg/kmol` and `g/mol` were not both converted to a kg/mol basis.
- Total molar flow was not divided by 1000 from mol/s to kmol/s.

### Engineering sizing

- Column velocity zero could cause division by zero.
- Negative or zero heat-exchanger duty, U-value, or temperature difference were not all blocked.
- Compressor flow and negative/invalid values required stricter boundary handling.

### Optimization

- Unsupported constraints were recorded but optimization could continue.
- Invalid constraints were not all blocking.
- Boolean `scientific_approval` flags were not recognized as trusted evidence.
- The `maximize_co2_capture` objective used captured mass only.
- `maximize_co2_recovery` was not materially distinct.
- Final constraint feasibility was not independently validated after solver return.
- Solver settings and baseline/initial/optimized objective values were insufficient.
- UUID values in optimization input snapshots could not be serialized by SQLite JSON.

### Sensitivity and uncertainty

- OAT returned input ranges instead of reevaluating the process model.
- Monte Carlo summed random input values instead of propagating samples through an engineering output model.
- Failed/rejected samples were not explicitly reported.
- Monte Carlo did not use an identified scenario/model in the API workflow.

## 3. Files modified

- `backend/app/services/units.py`
- `backend/app/services/mp8.py`
- `backend/app/services/engineering.py`
- `backend/app/api/mp8.py`
- `backend/app/schemas/mp8.py`
- `frontend/src/AIOptimizationWorkspace.tsx`
- `frontend/src/App.tsx`
- `backend/tests/test_mp8.py`
- `backend/tests/test_phase3.py`
- `backend/tests/test_engineering.py`
- `backend/tests/test_process_design.py`

Implementation also adds tie-aware cross-candidate ranking, additional unit aliases, baseline/initial feasibility checks, JSON-safe optimization snapshots, scenario-linked sensitivity requests, and API review enforcement.

No database migration was added.

## 4. Equations and units

### Adsorbent capacity

The canonical capacity unit is `mol/kg`:

- `mmol/g` -> `mol/kg`, factor 1
- `mol/kg` -> `mol/kg`, factor 1
- `mg/g` -> `mol/kg`, divide by 44.01 g/mol converted consistently
- `kg/kg` -> `mol/kg`, factor `1000/44.01`

The numeric molar-mass factor `44.01 g/mol` is CO₂'s standard molar mass and is currently an implementation constant. It should be preserved with an authoritative source/reference before it is used for source-controlled scientific release.

Working capacity is:

`working_capacity_mol_per_kg = adsorption_mol_per_kg - regeneration_mol_per_kg`

For inventory, it is converted back to `kg CO2/kg adsorbent` using 44.01 g/mol.

Ranking now uses cross-candidate rank fractions for available, compatible candidates plus transparent fixed evidence/completeness factors. Unsupported units, negative values, missing values, and regeneration above adsorption receive score 0 and explicit warnings.

### Molar balance

For molecular mass `M_i` in kg/mol:

- `molar_basis_i = mass_fraction_i / M_i`
- `mole_fraction_i = molar_basis_i / sum(molar_basis_i)`
- `total_molar_flow_kmol/s = total_kg/s * sum(molar_basis_i) / 1000`

The test fixture's corrected independent reference is 0.032224 kmol/s for its 20/60/20 mass-fraction composition.

For the test fixture, `M_CO2=44 kg/kmol`, `M_N2=28 kg/kmol`, and `M_O2=32 kg/kmol` are used explicitly. The hand calculation is `1 kg/s * (0.20/0.044 + 0.60/0.028 + 0.20/0.032) / 1000`, yielding approximately `0.032224 kmol/s`.

### CO2 objective

- Capture objective: `-captured_CO2_mass_flow_kg_s`
- Recovery objective: `-captured_CO2_mass_flow_kg_s / inlet_CO2_mass_flow_kg_s`

The supported process variables are `co2_capture_fraction` and `gas_flow_rate`.

### OAT

For each supported variable and perturbation:

- Recopy the scenario snapshot.
- Modify only the selected process input.
- Execute `calculate_engineering("co2_capture", candidate)`.
- Record baseline, low, high, and failed evaluations with units.

### Monte Carlo

For every sampled supported input:

- Recopy the scenario snapshot.
- Modify capture fraction or gas flow rate.
- Reject invalid physical samples.
- Execute `calculate_engineering("co2_capture", candidate)`.
- Collect only finite successful CO2 mass-flow outputs.
- Report sample count, successful, failed, and rejected counts.
- Return quantiles and process-output sensitivity from successful input/output pairs.

## 5. Scientific approval dependency

Boolean flags in the request no longer authorize optimization or Monte Carlo.

Optimization and Monte Carlo now require:

- A scientific reviewer.
- A latest engineering design basis.
- No unresolved required design-basis fields.
- Verified required field values.

This is a server-derived trust gate, not the old client Boolean flag alone.

## 6. Tests and exact results

- Remediation-focused backend tests: 45 passed.
- Full backend suite: 94 passed, 6 deprecation warnings.
- Frontend suite: 20 passed.
- Frontend production build: passed.
- TypeScript typecheck: passed as part of `npm run build`.
- Python compilation: passed.
- Migration head: `20261129_09`.
- Alembic check: no new upgrade operations detected.
- Protected dataset hashes remained unchanged.

Added coverage includes:

- Equivalent `mmol/g` and `mol/kg` conversion.
- `mg/g` and unknown-unit ranking.
- Negative/missing capacity rejection.
- OAT process-model evaluation.
- Fixed-seed Monte Carlo propagation.
- Unsupported/invalid constraints.
- Infeasible optimization constraints.
- Capture/recovery objective distinction.
- Scientific reviewer/trusted-basis API rejection.
- UUID-safe optimization persistence.
- Column and heat-exchanger boundary rejection.
- Independent molar-flow reference value.

## 7. Remaining limitations

- Adsorbent ranking evidence and completeness remain screening scores, not experimentally validated superiority claims.
- No experimentally supported capacity normalization constants were added.
- Molar-flow support requires explicit molecular masses.
- Preliminary equipment sizing is not detailed or certified design.
- SLSQP remains local numerical optimization; no global optimality claim is made.
- Unsupported temperature, pressure, inventory, and cycle optimization variables remain blocked.
- Monte Carlo distributions are explicitly uniform bounds and require a trusted evidence gate.
- Model training and serving remain blocked by the scientific approval gate.

## 8. Blocked dependencies

The following require Security/Scientific Validation phase evidence or infrastructure:

- Trusted optimization approval records independent of the latest design basis.
- Verified source tables for adsorbent capacities and conditions.
- A validated process model with executable temperature/pressure/cycle correlations.
- Source-backed uncertainty distributions or covariance.
- Approved and deployed predictive models.
- Full equipment design parameters and standards.

## 9. Database and migration impact

No database migration was required. Revision `20261129_09` remains head.

## 10. Protected dataset integrity

- Raw: `B0BF4755EE323EDEE199AAC75686A66FB88972FA8DEDB30E0C00D3CED12D32CE`
- Cleaned: `B752AA7F00FA7BA00EA79775240046F7F171B176DFF219E3A77F421B2018881B`
- Modeling: `373F16F76FADD1E83FCABDDA673D9CC5EA751147047AF3E3EC60B9EE100FE50B`

## 11. Final status

**PARTIAL**

The implementation defects are corrected and executable tests pass, but the scientific approval, source verification, validated process model, and equipment/economic evidence dependencies remain external.
