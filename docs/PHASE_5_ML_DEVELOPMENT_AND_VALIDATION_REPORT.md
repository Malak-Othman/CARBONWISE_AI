# Phase 5 Machine Learning Development and Validation Report

## Final status

**COMPLETE** as a reproducible software and exploratory ML workflow.

**Scientific downstream approval: BLOCKED.** No scientifically defensible primary model was trained. The sole fitted and registered software model is explicitly exploratory and must not be used as publication-ready evidence or approved engineering input.

## What was implemented

- Added reproducible Phase 5 training entry point: `scripts/train_phase5_ml.py`.
- Reconciled the actual modeling table, formula-audit records, source-verification records, and eligibility evidence.
- Implemented DOI-based 5-fold `GroupKFold` evaluation.
- Trained a Dummy baseline, Ridge, Random Forest, HistGradientBoosting, SVR, MLP, and XGBoost.
- Added fold metrics, mean/std metrics, per-DOI metrics, fold predictions, residuals, permutation importance, and plotting.
- Saved a joblib model pipeline, manifest, model card, metrics, predictions, and figures.
- Added authenticated Phase 5 status and exploratory prediction API operations.
- Added a frontend exploratory prediction form and unmistakable non-approved status.
- Added artifact, metrics, grouped-integrity, and API tests.

## Dataset and cohort decisions

The protected modeling dataset is unchanged:

- 1,241 raw candidate rows
- 25 candidate columns
- 50 DOI groups
- SHA-256 `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b`

### Track A — Primary scientific model

Decision: **NO TRAINING**

- Exact Gibson 2015 rows found in the modeling table: 13
- Exact DOI groups: 1
- Reason: one DOI group is insufficient for independent DOI-grouped holdout/CV across at least two groups.
- No primary model artifact or primary metric is claimed.

### Track B — Exploratory model

Decision: **TRAINED AS EXPLORATORY**

- Modeling table observations: 1,241
- Invalid organic-percent feature rows excluded: 3
- Final exploratory observation count: 1,238
- DOI groups: 50
- Formula audit: 92 formula-derived target audit rows
- Working derivative formula capacity values: 92
- The modeling table remains the candidate-only cohort, and primary-source target verification is incomplete.

Target:

- Column: `capacity`
- Workbook unit: `mmol/g`
- Scientific target endpoint and original source basis: unresolved

Approved exploratory features:

- `organic_pct`
- `bet`
- `pore_vol`
- `pore_diam`
- `temp_c`
- `co2_vol`
- `rh`
- `support`
- `amine1`

Excluded identifiers, leakage, and post-outcome fields:

- `doi`
- `publication_group_for_split`
- `source_excel_row`
- `repeat_group_id`
- `repeat_class`
- `eligibility_status`
- `amine_eff`
- `t_half`
- `t_90`
- `des_temp`
- `wt_loss`
- `cap_loss`
- `cycle_n`
- `heat_ads`

## Preprocessing and validation

- Numeric features: median imputation plus standard scaling fitted inside each sklearn Pipeline.
- Categorical features: most-frequent imputation plus dense one-hot encoding fitted inside each Pipeline.
- Validation: 5-fold DOI-based `GroupKFold`.
- Random seed: 42.
- Split integrity: no DOI group appears in both train and test partitions.
- DOI is used only as the split grouping variable.

## Actual grouped-CV metrics

| Model | Mean R2 | R2 std | Mean MAE | MAE std | Mean RMSE | RMSE std |
|---|---:|---:|---:|---:|---:|---:|
| DummyRegressor | -0.105852 | 0.155970 | 1.186651 | 0.220915 | 1.430831 | 0.297637 |
| Ridge | 0.590818 | 0.139680 | 0.622896 | 0.084761 | 0.842362 | 0.119916 |
| RandomForest | 0.606441 | 0.130353 | 0.647825 | 0.114626 | 0.830596 | 0.145672 |
| HistGradientBoosting | 0.631008 | 0.142231 | 0.595837 | 0.117961 | 0.796891 | 0.151463 |
| SVR | 0.636122 | 0.104124 | 0.578563 | 0.052928 | 0.803189 | 0.096731 |
| MLP | 0.509586 | 0.217887 | 0.638971 | 0.070144 | 0.902306 | 0.049806 |
| XGBoost | 0.632657 | 0.167130 | 0.578233 | 0.072759 | 0.780343 | 0.075504 |

The selected exploratory model is **XGBoost** because it has the lowest mean grouped-CV MAE.

It beats the DummyRegressor baseline:

- Baseline MAE: `1.186651 mmol/g`
- XGBoost MAE: `0.578233 mmol/g`
- MAE improvement: `0.608418 mmol/g`

This improvement is software-level grouped-CV evidence only, not scientific validation or publication-ready performance.

## Explainability and error analysis

- Permutation importance was generated for the selected model.
- Feature importance is associative and not causal.
- Actual-vs-predicted figure: `reports/figures/phase5/actual_vs_predicted.png`
- Residual distribution: `reports/figures/phase5/residual_distribution.png`
- Residuals vs predictions: `reports/figures/phase5/residuals_vs_predictions.png`
- Feature importance: `reports/figures/phase5/feature_importance.png`
- Per-DOI grouped metrics and fold predictions are stored in `artifacts/phase5/phase5_fold_predictions.json`.

## Artifact locations

- Reproducible training entry point: `scripts/train_phase5_ml.py`
- Exploratory XGBoost pipeline: `artifacts/phase5/phase5_exploratory_best.joblib`
- Artifact SHA-256: `0dc52f066b900574582a35aac064c02031b528b30cd66ba952f4c46bf16ab636`
- Dataset and training manifest: `artifacts/phase5/phase5_exploratory_manifest.json`
- Model card: `artifacts/phase5/phase5_model_card.json`
- Fold predictions and per-DOI metrics: `artifacts/phase5/phase5_fold_predictions.json`
- Aggregate metrics: `reports/phase5/phase5_ml_metrics.json`
- Figures: `reports/figures/phase5/`

The joblib bundle contains the preprocessing and model pipeline and was loaded successfully in automated tests.

## API and frontend integration

Authenticated endpoints:

- `GET /api/ml/phase5/status`
- `POST /api/ml/predict`

The prediction endpoint:

- Loads the real exploratory XGBoost pipeline.
- Requires the nine supported features.
- Validates units and numeric values.
- Returns mmol/g capacity.
- Labels every response `EXPLORATORY`.
- Explicitly prohibits approved engineering interpretation.

The AI Model Center exposes:

- Phase 5 track counts.
- Selected exploratory model.
- Non-approved status.
- Unit-labelled prediction inputs.
- Loading/API error handling.
- Prediction response with model status and limitations.

The exploratory model is never connected to approved engineering optimization.

## Tests and exact results

- `python scripts/train_phase5_ml.py` — trained 7 candidates and saved artifacts successfully.
- `python -m compileall -q backend scripts` — passed.
- `python -m pytest -q backend/tests/test_ml_workflow.py backend/tests/test_scientific_foundation.py` — 16 passed.
- Full backend suite — 105 passed, 6 existing deprecation warnings.
- Frontend tests — 20 passed.
- Frontend production build — passed; Vite bundle-size advisories only.
- `python -m alembic -c backend/alembic.ini heads` — `20261130_10 (head)`.
- `python -m alembic -c backend/alembic.ini history` — complete migration chain preserved.
- `python -m alembic -c backend/alembic.ini upgrade head` — upgraded the configured database to `20261130_10`.
- `python -m alembic -c backend/alembic.ini check` — no new upgrade operations detected.
- `python -m alembic -c backend/alembic.ini current` — `20261130_10 (head)`.
- Protected dataset hashes — unchanged and matched.

## Remaining scientific blockers

- Primary-source target endpoint and original unit/reporting basis.
- Record-level mapping for candidate DOI groups.
- Comparable temperature, pressure, humidity, flow, time, material, and gas conditions.
- Resolution of formula-derived feature and target provenance.
- Independent held-out primary cohort with at least two scientifically comparable DOI groups.
- Scientific reviewer approval for any downstream engineering use.

## Remaining software status

No known Phase 5 software defect remains from the implementation or focused tests. Existing model approval remains blocked by design.
