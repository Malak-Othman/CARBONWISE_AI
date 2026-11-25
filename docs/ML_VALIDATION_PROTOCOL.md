# ML Validation Protocol

## Status and population

This is a proposed protocol only; no split or model evaluation was run. Use the Phase 2 candidate file `data/processed/modeling_dataset.csv` (1,241 rows, 50 DOI groups) only after the eligibility and target-definition decisions in `PHASE_3_ML_READINESS_REPORT.md` are approved. All 85 unresolved target-formula records and rows 417–423 remain outside this population.

DOI is a **grouping variable only**, never a predictor. The source-row identifier, target-derived outcomes, repeat IDs, and formula/audit metadata are also excluded from the predictor matrix.

## Primary proposal: five-fold DOI-grouped CV

Propose `GroupKFold(n_splits=5, shuffle=True, random_state=2025)` as the initial outer validation design, using scikit-learn >=1.6. This API was confirmed in the inspected environment (scikit-learn 1.9.1). Do not alter dependencies in this readiness task.

There are 50 DOI groups, so each test fold will contain approximately ten complete DOI groups. Group sizes are heterogeneous (minimum 1, median 21, maximum 96), and GroupKFold does not guarantee balanced target ranges, materials, CO₂ conditions, or group counts in an application-relevant sense. Before any run, materialize and inspect the exact group allocation, record counts, target range, CO₂ concentration regimes, missingness, and unseen material categories per fold. Preserve this allocation with the resulting evaluation artifacts.

All records from a DOI must stay together. This addresses direct same-publication leakage, but does **not** eliminate leakage/dependence from shared formulations, common source datasets, measurement conventions, or material families appearing across publications. In this candidate dataset, 16 of 81 distinct support–amine pairs are represented in multiple DOI groups.

## Secondary grouped resampling and held-out DOI set

- `GroupShuffleSplit(n_splits=20, test_size=0.20, random_state=2025)` may be used later as a secondary stability analysis, where `test_size` selects a fraction of DOI groups, not a fraction of rows. These repeated test sets overlap and must not be presented as one independent final test.
- A single final test set containing about ten DOI groups is possible in principle, but not approved or assumed feasible. Before reserving one, evaluate whether those publications provide adequate coverage of the intended materials, target range, protocols, and feed regimes while preserving a credible development set. Very large or sparse groups can make a group-fraction split highly uneven.
- If an independent publication holdout cannot be allocated without severe domain imbalance, report grouped cross-validation as the available internal estimate and state that a fully independent publication test was unavailable. Do not silently substitute a random row split.
- `LeaveOneGroupOut` can be a supplementary publication-stress analysis, but its 50 estimates will have highly variable test sizes and are not a substitute for a prespecified primary protocol.

## Repeated observations

Phase 2 classified repeated conditions without deleting potentially distinct observations. Keep records with conflicting capacities; they may reflect replicate variation or unrecorded conditions. Exact duplicate copies are already omitted from the candidate dataset, while retained repeated/cycling observations remain linked by audit fields.

All rows sharing a DOI remain in the same fold. Report observation-level scores and publication-level error summaries. Prespecify sensitivity views for repeated/conflicting condition groups and cycling/regeneration records; do not collapse or weight records without documenting the scientific rationale. DOI grouping alone does not ensure that an identical formulation or experimental series is absent from both train and test publications.

## Fold-local preprocessing and leakage controls

For each fold, the training partition alone must fit every operation that learns from data:

1. Missing-value imputation and any missingness-indicator policy.
2. Numeric scaling/transform parameters.
3. Categorical vocabularies, one-hot encoding, rare-category handling, and unknown-category policy.
4. Any data-learned feature filter or selection step.
5. Any target-dependent transformation or tuning, if later scientifically approved.

Apply the fitted training transforms to that fold's held-out DOI groups without refitting. Use an end-to-end pipeline to enforce this. Any deterministic transformation fixed from documented definitions may be applied consistently, but ambiguous ratios, MW/Mn, formula-derived inputs, and target-derived fields must not be silently engineered into predictors.

Keep all target values in mmol/g without target imputation. Do not use DOI, source row, `capacity`-derived `amine_eff`, kinetic/stability outcomes, or other post-capacity fields as predictors. Do not use held-out rows to estimate imputation values, scales, encodings, thresholds, or feature eligibility.

## Reproducibility and reporting

Proposed seed: **2025** for shuffled grouping and any future estimator randomness. Record package versions, exact row/DOI membership per fold, feature list, all preprocessing steps, excluded rows and reasons, and the seed. Report fold-wise and publication-wise performance plus the variation across folds; do not report only a pooled score.

Before any implementation, obtain human approval for the cohort, feature eligibility, preprocessing policy, environment, and whether a final DOI holdout is warranted.
