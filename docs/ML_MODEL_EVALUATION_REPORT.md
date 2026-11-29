# ML Model Evaluation Report

## Evaluation implementation

The workflow uses DOI-based `GroupKFold` with the publication DOI-derived group column. DOI is never passed to preprocessing or estimators.

Numeric features use median imputation and standard scaling. Categorical features use most-frequent imputation and one-hot encoding. Preprocessing is fitted inside each training fold.

Candidate estimators:

- DummyRegressor mean baseline
- Ridge
- Random Forest
- XGBoost
- SVR
- MLP

Metrics:

- R²
- MAE
- RMSE
- Fold-level values
- Fold mean and standard deviation
- Baseline delta

## Protected-cohort result

No protected-cohort model was trained. No R², MAE, RMSE, or baseline comparison is reported for the 1,241-row cohort.

## Synthetic infrastructure validation

Focused tests execute the evaluation implementation on synthetic unit-test rows and verify:

- reproducible fold summaries
- DOI exclusion
- post-outcome leakage rejection
- applicability-domain warnings
- candidate coverage

Synthetic test outputs are not scientific model performance evidence and are not presented as dataset results.

## Explainability

Permutation importance is implemented for completed approved runs. It is explicitly associative and not causal. SHAP is reported only as availability/status until model-specific transformed-feature explanations can be verified reliably.
