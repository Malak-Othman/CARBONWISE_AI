# Phase 4 Scientific Data and Literature Validation Report

## Final status

**PARTIAL**

The implementation is complete and the scientific evidence status is consistently exposed and enforced. Scientific/model validation is not complete because original primary-source, target-comparability, DOI record, and external cost/factor evidence remains missing.

## Exact files changed

- `backend/app/services/scientific_validation.py`
- `backend/app/services/ml_workflow.py`
- `backend/app/api/scientific.py`
- `backend/tests/test_ml_workflow.py`
- `backend/tests/test_scientific_foundation.py`
- `frontend/src/api.ts`
- `frontend/src/ScientificFoundation.tsx`
- `docs/parameters_registry.csv`
- `docs/PHASE_4_SCIENTIFIC_VALIDATION_REPORT.md`

No protected dataset, source workbook, processed modeling dataset, or existing migration file was modified.

## Dataset reconciliation

Verified by direct read-only structure and SHA-256 checks:

| Dataset | Rows | Columns | SHA-256 | Status |
|---|---:|---:|---|---|
| `data/raw/dataset.xlsx` | 1,336 | 30 | `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce` | Match |
| `data/processed/working_dataset.csv` | 1,336 | 95 | Existing working derivative | Reconciled |
| `data/processed/cleaned_dataset.csv` | 1,336 | 109 | `b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b` | Match |
| `data/processed/modeling_dataset.csv` | 1,241 | 25 | `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b` | Match |

The modeling dataset contains 50 DOI-derived publication groups and zero exact duplicate rows.

## Dataset provenance findings

- The raw workbook is retained unchanged and the source hash matches the recorded value.
- Working and cleaned derivatives remain structurally distinct and are not silently relabeled.
- The modeling cohort is a protected 1,241-row descriptive candidate, not a scientifically validated target cohort.
- The workbook target is labeled `CO2 Capacity (mmol/g)`, but source endpoint, original unit/reporting basis, equilibrium criterion, and record-level primary-source locations are unresolved.
- Formula-derived cells remain formula/cached-value audit records and are not treated as experimental measurements.
- Imputation is not silently applied to the protected modeling dataset. Any future approved training would use fold-local preprocessing.
- Formula-derived, outcome, identifier, repeat-audit, and post-outcome fields remain excluded from supervised predictors.
- The 85 formula-source audit rows and 92 formula-audit rows remain unresolved or source-dependent; no source correctness is asserted from formula agreement alone.

## Literature verification

Verified primary numerical source:

- Gibson et al. 2015, DOI `10.1016/j.micromeso.2015.01.044`
- Verified exact locations: Tables 1, 4, and 5; Figures 8 and 10; manuscript text/pages 7, 16, 23, and 31.
- These are laboratory TGA/cyclic values, not industrial process measurements or validated working capacity.

Unverified or limited:

- Wang et al. 2025 Scientific Data descriptor: dataset-level provenance context only.
- Figshare deposit `10.6084/m9.figshare.28761062.v1`: version/license metadata requires reconciliation.
- The DOI primary-source registry retains 48 unverified and 2 inaccessible groups in the existing evidence.
- The existing primary-source registry has zero record-level capacity matches and no source-verified dataset subset.
- Metadata, abstracts, and publisher landing pages are not used as value verification.

No unsupported citation, page, table, DOI correction, equation, or experimental value was added.

## Scientific parameter registry

`docs/parameters_registry.csv` was reconciled and expanded to include:

- parameter
- value
- unit
- source
- DOI/URL
- access date
- purpose
- classification
- applicable range
- uncertainty
- assumptions/notes
- validity conditions
- project module
- verification status

The registry now records exact SI/internal constants, internally defined MP2/MP3 equations, verified Gibson parameters, and explicitly missing external factors/prices.

Unsupported external values are marked `blocked_missing`; they are not assigned fabricated values.

## ML governance

Decision: **NOT APPROVED FOR SUPERVISED PREDICTIVE MODELING**.

Enforced controls:

- DOI is grouping-only and cannot enter the feature manifest.
- Target, unit basis, endpoint, primary-source matching, and conditions remain unresolved.
- Outcome-derived and formula-derived fields remain excluded.
- Dataset hash, explicit dataset approval, and global scientific validation eligibility are all required before a training run can execute.
- `run_ml_training` now also blocks when `scientifically_validated` or `supervised_ml_eligible` is false.
- Existing code blocks training without an approved dataset record and continues to return blocked runs rather than fake metrics.
- Model training and serving remain blocked.

## Engineering calculation evidence

- MP2 mass balance: internally defined steady-state component accounting, not a validated process model.
- MP2 SI conversions: exact and source-internal.
- Phase 3 carbon accounting: gross capture and net avoided CO2 are separate; net avoided requires explicit attributable emissions.
- Phase 3 TEA: CRF and cost aggregation are internally defined; external costs/rates remain user-supplied.
- MP8: DOI-grouped validation and source-approval gates remain blocked for predictive modeling.

Unsupported calculations remain blocked or preliminary. No equipment correlation, emission factor, utility price, or economic constant was invented.

## API and frontend integration

Authenticated endpoints:

- `GET /api/scientific-validation/report`
- `GET /api/scientific-validation/parameter-registry`
- `GET /api/scientific-validation/literature`
- `GET /api/scientific-validation/engineering-evidence`

The Scientific Foundation frontend now has a Scientific Validation tab showing overall status, dataset lineage, parameter and literature evidence, ML eligibility, and limitations.

## Tests and exact results

- `python -m compileall -q backend` — passed.
- `python -m pytest -q backend/tests/test_ml_workflow.py backend/tests/test_scientific_foundation.py` — 12 passed.
- `python -m pytest -q backend/tests` — 102 passed, 6 deprecation warnings.
- `npm test -- --run` — 20 passed.
- `npm run build` — passed; Vite emitted a bundle-size advisory only.
- `python -m alembic -c backend/alembic.ini heads` — `20261130_10 (head)`.
- `python -m alembic -c backend/alembic.ini history` — history resolved from base through `20261130_10`.
- `python -m alembic -c backend/alembic.ini current` — default configured database reported `20261129_09`; no database migration was applied.
- Migration consistency test passed within the full backend suite.
- Protected SHA-256 checks:
  - Raw workbook: match.
  - Cleaned dataset: match.
  - Modeling dataset: match.

## Remaining external evidence requirements

- Primary-source table/figure/page and original values for the 50 DOI modeling groups.
- Exact target endpoint, original unit/reporting basis, equilibrium status, and measurement method.
- Comparable source conditions: pressure, temperature, humidity, flow, time, material identity/loading, and gas composition.
- Resolution of formula-derived feature values and the `n_content` dependency/register inconsistency.
- Verified grid/thermal emission factors for the project geography and year.
- Utility tariffs, equipment quotations, CAPEX factors, maintenance, lifetime, discount rate, and adsorbent replacement costs.
- DOI deposit Figshare version/license reconciliation if it is to be asserted.

## Git and migration state

- Existing modified and untracked files were preserved.
- No protected dataset or migration history was rewritten.
- No Alembic migration was needed for the read-only validation service and expanded registry.
- The default database current revision is `20261129_09`; migration head is `20261130_10`.
- A migration deployment is needed only for the configured database environment, with normal Alembic upgrade operations.
