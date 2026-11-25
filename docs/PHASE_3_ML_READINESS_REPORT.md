# Phase 3, Task 1 — ML Readiness & Validation Protocol

**Status:** readiness documentation only. No model was trained, no validation split was created or run, and no model-performance metrics were generated.

## Active project and evidence used

**Authoritative project root:** `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI`

The sibling copy at `C:\Users\Original VIP\OneDrive\Desktop\material-balance-calculator\CARBONWISE_AI` was inspected but not merged. Both copies contain the same raw workbook and source-verification CSV/Markdown artifacts (matching SHA-256 values). The requested root is authoritative for this task because it contains the latest Phase 2 completion report and the corresponding 1,241-row candidate dataset, which excludes all 92 target-formula records. The sibling's legacy `data\processed\adsorption_model_table.csv` has 1,326 rows and predates that stricter target-formula exclusion; it is not used for this protocol.

The historical Phase 1 audit summary is available only in the sibling copy. It is used as historical audit context, not as the source of the active Phase 2 population. The current root's `docs\REFERENCES.md` also records an unresolved conflict between stored Figshare version/license claims; this was not independently rechecked here.

### Exact files inspected

**Active root**

- `CARBONWISE_AI_SPECIFICATION.md`
- `docs\FORMULA_AUDIT.csv`
- `docs\FORMULA_SOURCE_VERIFICATION.md`
- `docs\SOURCE_VERIFICATION_RECORDS.csv`
- `docs\REFERENCES.md`
- `docs\parameters_registry.csv`
- `data\raw\dataset.xlsx`
- `data\processed\cleaned_dataset.csv`
- `data\processed\modeling_dataset.csv`
- `reports\PHASE_2_COMPLETION_REPORT.md`
- `reports\data_quality_report.md`
- `reports\eda_report.md`
- `reports\dataset_provenance.md`
- `reports\results\data_dictionary.csv`
- `reports\results\cleaning_log.csv`
- `reports\results\excluded_records.csv`
- `reports\results\unresolved_records.csv`
- `reports\results\publication_record_counts.csv`
- `reports\results\numerical_summary.csv`
- `reports\results\categorical_frequencies.csv`
- `src\data_engineering.py`, `src\train_baseline.py`, `src\app.py`, `src\engineering_calc.py`, and `requirements.txt`

**Sibling copy, consulted only to compare project history and existing legacy code**

- `docs\PHASE1_AUDIT_SUMMARY.md` and `docs\PROJECT_AUDIT.md`
- `src\data_processing.py`, `src\feature_engineering.py`, `src\train_models.py`, `src\evaluate_models.py`
- `data\processed\adsorption_model_table.csv` and `reports\data_quality_report.md`

### Dataset identity and verified population

| Item | Observed value |
|---|---|
| Raw workbook | `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\raw\dataset.xlsx` |
| Raw workbook SHA-256 | `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce` |
| Candidate input | `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\processed\modeling_dataset.csv` |
| Candidate input SHA-256 | `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b` |
| Original workbook observations | 1,336 |
| Candidate observations | 1,241 |
| DOI groups in candidate observations | 50 |
| Candidate row status | All 1,241 rows have `eligibility_status=eligible`; this is Phase 2 candidate eligibility, not primary-source certification. |
| Target formula status | 85 non-exclusion formula records remain `Unresolved`; seven target formulas at Excel rows 417–423 remain excluded. No target formula record is `Verified`. |

The candidate population has 1,241 rows because 85 unresolved target formulas, seven temperature-derived target rows, one missing-target row, and two exact duplicate copies are not in the candidate dataset. Rows 417–423 and the 85 unresolved target-formula records are not included in the feature-eligibility CSV or proposed for training.

### Target definition and limits

The target is the cleaned field `capacity`, from the workbook column `CO2 Capacity (mmol/g)`, reported in **mmol/g**. It denotes the capacity value compiled for a material under the associated reported test conditions. Available conditions include temperature, CO₂ volume fraction, relative humidity, flow rate, and adsorption time; total pressure is absent.

The workbook does not establish one consistent measurement definition or prove that every value is an equilibrium capacity. Adsorption time varies from 16 to 1,440 minutes in the candidate set, and no uniform equilibrium criterion or measurement-time interpretation is documented. Therefore, do not label all observations “equilibrium capacity.” A future study must restrict to source-confirmed comparable definitions where possible, or report a pre-specified sensitivity analysis by measurement protocol/time. This target is not working capacity, capture rate/productivity, CO₂ recovery or purity, regeneration energy, or a plant-level performance measure.

## Feature eligibility decisions

`docs\ML_FEATURE_ELIGIBILITY.csv` contains 33 column-level assessments and 19 record-level candidate-feature assessments for each of the 1,241 Phase 2 candidate rows (23,579 record-feature entries). It records value availability, formula provenance, relevant row flags, and eligibility rationale without copying target or post-capacity outcome values into a predictor table. Target, identifier, grouping, audit, and excluded-outcome fields are assessed at column level only.

- **Potential primary candidates:** `support`, `amine1`, `organic_pct`, `n_content`, `bet`, `pore_vol`, `pore_diam`, `temp_c`, `co2_vol`, and `rh`. Their inclusion remains subject to source/definition review and publication-grouped validation.
- **Conditional candidates:** `mw`, `add2_ratio`, `add3_ratio`, `oh_to_n`, `flow`, and `ads_time`. MW versus Mn is unresolved; additive-ratio basis and the OH:N definition/derivation are not established. `flow` and `ads_time` are protocol variables and may encode publication-specific methods.
- **Conditional categorical candidates:** `additive2` and `additive3`; their usefulness and category support must be assessed within DOI-grouped folds, especially for sparse categories.
- **Explicitly on hold/excluded:** `amine_ratio_raw` until the Excel time-coercion issue at rows 290 and 774 is resolved. No intended ratios are inferred.
- **Record-specific provenance:** 649 candidate rows have formula-derived `n_content`; 14 have formula-derived `mw`; 92 have formula-derived `add2_ratio`; 9 have formula-derived `add3_ratio`; 70 have formula-derived `oh_to_n`; and 4 have formula-derived `pore_diam`. These formula-backed input values are not target formulas. Preserve their formulas and distinguish them from reported values; run the specified `n_content` sensitivity analysis.
- The three `organic_pct > 100%` records (rows 431, 442, and 971; values 135%, 135%, and 133%) remain present and are not corrected or silently excluded.
- **Never predictors:** DOI/publication group and source-row identifiers; `capacity` is target-only; `amine_eff`, `t_half`, `t_90`, `des_temp`, `wt_loss`, `cap_loss`, `cycle_n`, and `heat_ads` are excluded outcomes or post-capacity information. Formula text, source-raw columns, repeat IDs, audit flags, and eligibility fields are provenance/audit metadata only.

The detailed feature meanings, reported units, source fields, candidate-set missingness, formula provenance, leakage concerns, and decisions are in [ML_FEATURE_ELIGIBILITY.csv](ML_FEATURE_ELIGIBILITY.csv).

## Validation, missingness, baselines, and evaluation

- **Validation:** DOI is the group key, never a predictor. The proposed primary design is five-fold shuffled `GroupKFold` with `random_state=2025`, subject to a pre-run fold-allocation and domain-coverage audit. Fifty groups permit this design, but group sizes range from 1 to 96 records (median 21); folds will not be assumed balanced. A 20%-of-groups `GroupShuffleSplit` is a secondary stability diagnostic, not a replacement for grouped cross-validation or a final test set. See [ML_VALIDATION_PROTOCOL.md](ML_VALIDATION_PROTOCOL.md).
- **Preprocessing:** no imputation is performed in this readiness task. Any future imputation, scaling, category encoding, or data-learned feature selection must be fitted on training folds only. Missingness and ambiguous values remain distinct. See [ML_MISSING_DATA_STRATEGY.md](ML_MISSING_DATA_STRATEGY.md).
- **Baselines:** `DummyRegressor` (median), `Ridge`, and `RandomForestRegressor` are the proposed initial comparison. Histogram gradient boosting is optional only if the approved, reproducible environment and categorical preprocessing support it. No model was run. See [ML_BASELINE_MODEL_PLAN.md](ML_BASELINE_MODEL_PLAN.md).
- **Metrics:** report MAE, RMSE, R², and optionally Median Absolute Error in mmol/g, with fold and publication-level variation. MAPE is not the default because 10 candidate target values are zero. No metric values or acceptance thresholds are supplied. See [ML_EVALUATION_METRICS.md](ML_EVALUATION_METRICS.md).
- **Sensitivity analyses:** the plan covers the three high-organic-content observations, formula-derived N content, protocol fields, distinct CO₂ concentration regimes, large DOI groups, repeated/conflicting records, and ambiguous feature definitions. None was executed. See [ML_SENSITIVITY_ANALYSIS_PLAN.md](ML_SENSITIVITY_ANALYSIS_PLAN.md).
- **Applicability domain:** future predictions must warn about unseen categories, sparse material families, unusual/out-of-range conditions, and extrapolation beyond the evaluated publication/material domain. See [ML_APPLICABILITY_DOMAIN_PLAN.md](ML_APPLICABILITY_DOMAIN_PLAN.md).

## Scientific and implementation risks

1. Eighty-five formula target records lack direct primary-source evidence; the target-formula source-verification status remains unresolved. Their exclusion does not validate the remaining non-formula targets.
2. Capacity definition and equilibrium status are not uniform or established.
3. CO₂ volume fraction is not partial pressure, and total pressure is unavailable. DAC-range, flue-like, and concentrated feeds are distinct experimental domains, not interchangeable conditions.
4. Material properties, protocols, reporting practices, and target definitions vary by publication. DOI grouping reduces same-publication leakage but does not remove shared-material or cross-publication dependence. Of 81 distinct support–amine pairs in the candidate set, 16 occur in more than one DOI.
5. Candidate-set missingness is concentrated by publication for flow (177/1,241 missing across 7 DOI groups), pore diameter (23/1,241 across 2 groups), and adsorption time (13/1,241 across 1 group). Missingness may encode reporting practice rather than be missing at random.
6. Formula-derived input features, unresolved mass/molar bases, MW/Mn ambiguity, sparse categories, repeated measurements, and no pressure/impurity information limit transferability.
7. The active root’s `requirements.txt` does not declare scikit-learn. The inspected Python environment reports scikit-learn 1.9.1, and its `GroupKFold` API supports shuffled folds, but no dependency was installed or changed. Reproducible model work needs a human-approved dependency/environment decision.
8. The active root’s `src\train_baseline.py` is only a placeholder. The sibling's older training code/artifacts are not adopted, and this task does not implement a model pipeline.

## Decisions requiring human approval

- Whether the unresolved input definitions and formula-derived `n_content` are acceptable for a first future modeling cohort, and whether source-level review is required first.
- The final feature set, including the treatment of `organic_pct`, formula-derived `n_content`, additive ratios, `oh_to_n`, and protocol variables.
- Whether a fixed, independent held-out DOI test set can be justified after fold/domain coverage is audited, or whether grouped cross-validation is the only defensible estimate.
- A reproducible scikit-learn environment for future implementation.
- Any restriction needed to make the capacity target sufficiently comparable across sources.

## Verification and stop condition

The raw workbook and Phase 2 datasets were read only. Their recorded SHA-256 values were checked while preparing this protocol; no changes were made to them. Rows 417–423 remain excluded, and the 85 unresolved target-formula records were not reintroduced. DOI and source identifiers are group/audit-only; post-capacity outcomes are excluded. No train/test split, model fitting, tuning, or model-performance metric generation occurred.

**Readiness outcome:** protocol documented; the dataset is not certified ready for model training until the human reviewer resolves the decisions above. Stop here pending explicit approval.
