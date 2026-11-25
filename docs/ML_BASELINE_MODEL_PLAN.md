# ML Baseline Model Plan

## Scope

This is a proposed small baseline set for future tabular regression on the approved, DOI-grouped candidate population. No model was trained, no tuning was performed, no performance values were generated, and no dependency was installed or changed.

The active root's `requirements.txt` does not declare scikit-learn. The inspected runtime has scikit-learn 1.9.1, but a reproducible project environment must be approved before implementation. The sibling project contains older model code; its implementation and results are not adopted here.

## Proposed sequence

| Model | Purpose and value | Limitations and suitability |
|---|---|---|
| `DummyRegressor(strategy="median")` | Reference performance that a model must improve upon; robust, transparent baseline for a skewed capacity distribution. | Ignores all material and operating information. It is a benchmark, not a scientific predictor. |
| `Ridge` regression | Regularized linear baseline for a modest, heterogeneous tabular dataset; tests whether simple additive relationships provide useful signal and gives an interpretable reference after encoding/scaling. | Linear form may miss nonlinear adsorption/material interactions; one-hot categories and numeric scaling are needed. Correlated descriptors and publication effects complicate coefficient interpretation. |
| `RandomForestRegressor` | Nonlinear tree ensemble that can reveal whether simple nonlinearities/interactions improve on Ridge without requiring feature scaling. | Can overfit small/sparse material groups, does not extrapolate reliably outside observed numeric ranges, and may favor publication/material proxies. One-hot or another approved categorical representation is needed; DOI remains grouping-only. |
| Optional: `HistGradientBoostingRegressor` | Consider only if the approved environment and dataset justify an additional nonlinear tree baseline and the categorical pipeline is suitable. | Current active-root dependencies do not declare scikit-learn. Version-specific categorical behavior and preprocessing must be confirmed. With 1,241 rows and publication clustering, extra complexity is not automatically justified. Do not install a package for this task. |

Do not include SVR, neural networks, XGBoost, or broad model searches in the initial baseline comparison without separate justification and approval. Do not choose a model based on uncomputed performance or a single split.

## Preprocessing requirements

- Use DOI only to form train/test groups; never pass it to an estimator.
- Use an approved, fold-local pipeline for numeric imputation/scaling and categorical encoding. Fit every learned transform using training DOI groups only.
- Preserve `n_content` reported/formula-derived status for its sensitivity analysis. Do not automatically include `amine_ratio_raw`, ambiguous additive ratios, or undefined `oh_to_n`.
- Exclude capacity-derived `amine_eff`, all post-capacity outcomes, identifiers, and formula/audit metadata.
- Unknown categorical values in held-out publications must not cause silent failures or be represented as known material chemistry. Apply a documented unknown-category policy and report the resulting applicability warning.

No training, hyperparameter tuning, feature selection by performance, or evaluation occurred.
