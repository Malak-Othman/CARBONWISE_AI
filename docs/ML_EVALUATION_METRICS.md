# ML Evaluation Metrics

## Proposed regression metrics

The target unit is reported CO₂ adsorption capacity in mmol/g. These definitions are proposed for future DOI-grouped evaluation; no metric has been calculated.

| Metric | Interpretation | Unit and caveat |
|---|---|---|
| Mean Absolute Error (MAE) | Mean magnitude of prediction error, without sign; relatively easy to interpret in the target's scale. | mmol/g. Report fold and publication variation; pooled MAE can be dominated by large DOI groups. |
| Root Mean Squared Error (RMSE) | Square root of mean squared error; penalizes larger errors more strongly than MAE. | mmol/g. Sensitive to extreme residuals and heterogeneous source protocols. |
| Coefficient of determination (R²) | Comparison to a constant-mean reference under the evaluated observations. | Unitless; can be negative on held-out DOI groups. Fold-specific R² may be unstable when a fold has narrow target range. |
| Median Absolute Error (MedAE), optional | Median absolute prediction error; a robust complement to MAE when residuals are skewed or contain large deviations. | mmol/g. Does not summarize tail risk; show alongside MAE/RMSE, not alone. |

Do not use MAPE as the default: the candidate target includes 10 zero-capacity observations, making percentage error undefined or unstable at zero.

## Reporting protocol

1. Report each outer DOI-fold result and the across-fold mean, standard deviation, and range. Preserve the individual fold results; five folds are not five independent random samples.
2. Report publication-level error summaries (per-DOI MAE/RMSE where the group size permits meaningful interpretation), plus both observation-weighted pooled results and a clearly labeled DOI-level summary. Do not allow the largest papers to silently define the headline.
3. Show performance by CO₂-concentration regime and by material family only with group-aware sample counts and uncertainty. Use the Phase 2 descriptive windows as separate domains: DAC-range <=0.1 vol% (431 rows), flue-like 5–20 vol% (223), concentrated >=50 vol% (585), and 20–50 vol% gap (2). These are not equivalent conditions; no total pressure or gas-impurity profile is available.
4. Examine residual distributions and errors across DOI groups, support/amine families, target ranges, missingness strata, and repeated/conflicting observations. Interpret differences as descriptive, not causal.
5. State when a subgroup is too sparse for a stable estimate. Do not invent acceptance cutoffs or success thresholds; obtain scientific justification before defining them.

## Uncertainty and limitations

Fold-to-fold and publication-to-publication variation is essential because the data are clustered and heterogeneous. Any future prediction interval must be calibrated using training-only or out-of-fold information and assessed on held-out DOI groups; empirical coverage in these data would not guarantee coverage for new publications or operating domains.

Report the applicability-domain status with every future prediction. A low average error does not establish reliable extrapolation to unseen supports, amines, CO₂ concentrations, pressures, impurities, or process conditions.

No performance metrics were generated for this readiness task.
