# ML Missing-Data Strategy

## Current status

No values were imputed, removed, or filled for this readiness task. Missing values are distinct from formula-derived values and from values whose definition or basis is ambiguous. The counts below are from the 1,241-row Phase 2 candidate set; DOI-group counts refer to groups with at least one missing value for that feature.

## Candidate feature missingness

| Feature | Missing records | Missing % | DOI groups with missingness | Provenance/handling note |
|---|---:|---:|---:|---|
| `support` | 0 | 0.00% | 0 | Reported material label. |
| `amine1` | 0 | 0.00% | 0 | Reported material label. |
| `amine_ratio_raw` | 2 | 0.16% | 2 | Rows 290 and 774 have possible Excel time coercion; exclude pending source resolution, not ordinary missingness. |
| `mw` | 0 | 0.00% | 0 | Complete but MW versus Mn is unresolved; 14 candidate values are formula-derived. |
| `organic_pct` | 0 | 0.00% | 0 | Three values exceed 100% (rows 431, 442, 971); flagged, not treated as missing/invalid. |
| `n_content` | 0 | 0.00% | 0 | 649 candidate values are formula-derived; preserve formula provenance and sensitivity-test. |
| `additive2` | 0 | 0.00% | 0 | Categorical label; literal zero is source-coded as no additive. |
| `additive3` | 0 | 0.00% | 0 | Sparse categorical field; assess category support by DOI. |
| `add2_ratio` | 0 | 0.00% | 0 | Complete but mass/molar basis unresolved; 92 candidate values are formula-derived. |
| `add3_ratio` | 0 | 0.00% | 0 | Complete but basis unresolved; 9 candidate values are formula-derived. |
| `oh_to_n` | 0 | 0.00% | 0 | Complete but definition/derivation unresolved; 70 candidate values are formula-derived. |
| `bet` | 0 | 0.00% | 0 | Reported support property; measurement methods may differ by source. |
| `pore_vol` | 0 | 0.00% | 0 | Reported support property; measurement methods may differ by source. |
| `pore_diam` | 23 | 1.85% | 2 | Missingness may reflect publication reporting practice. Four observed candidate values are formula-derived. |
| `rh` | 0 | 0.00% | 0 | Complete in compiled candidate table; measurement/reporting comparability remains source-dependent. |
| `co2_vol` | 0 | 0.00% | 0 | Complete as volume fraction; total pressure is unavailable, so it is not partial pressure. |
| `flow` | 177 | 14.26% | 7 | Strong publication clustering; likely reflects reporting/protocol practice and should not be assumed missing at random. |
| `ads_time` | 13 | 1.05% | 1 | Publication-clustered; finite time is not proof of equilibrium. |
| `temp_c` | 0 | 0.00% | 0 | Complete; source-specific conditions and measurement protocols may differ. |

The target `capacity` has no missing values in the candidate file by construction. This does not resolve its cross-publication definition. The 85 unresolved formula targets and seven rows 417–423 are not in the candidate set. For context only, excluded post-capacity fields are very sparse: `t_half` 600 missing (48.35%), `t_90` 679 (54.71%), `des_temp` 1,049 (84.53%), `wt_loss` 1,195 (96.29%), `cap_loss` 1,049 (84.53%), `cycle_n` 1,049 (84.53%), and `heat_ads` 1,206 (97.18%). These remain excluded predictors regardless of completeness.

## Recommended treatment for any later approved modeling

1. Do not impute in the source workbook or Phase 2 datasets. Keep source value, normalized value, missingness, and formula provenance distinct.
2. Resolve a field-definition ambiguity before treating it as a numerical missing value. In particular, do not parse the two coercion-affected `amine_ratio_raw` cells, infer ratio bases, or treat MW and Mn as interchangeable.
3. Retain all rows with missing candidate inputs unless an approved, scientifically justified analysis requires otherwise; report the number of records and DOI groups affected by each complete-case restriction.
4. Evaluate missingness by DOI and material family. Missingness concentrated within a DOI may encode laboratory/reporting practice, not missing-at-random sampling.
5. If imputation is approved, fit it only on each training fold. Compare scientifically justified simple approaches and missingness indicators inside the pipeline; do not calculate global medians, modes, scaling, category vocabularies, or selection rules before splitting.
6. Any imputation sensitivity analysis must compare performance, retained populations, publication representation, and applicability domain. Do not replace missing values with arbitrary constants or claim the imputation recovers unreported physical measurements.

No missing-data strategy has been executed, and no assumption of missing-at-random is made.
