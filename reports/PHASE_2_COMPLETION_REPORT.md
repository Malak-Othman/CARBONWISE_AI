# Phase 2 completion report

Phase 2 data engineering and descriptive EDA are complete for human review. No ML model was trained, no hyperparameter tuning or model metrics were produced, no test/train split was made, and Phase 3 was not started.

1. **Original records:** 1336 data rows from the source workbook (one header row).
2. **Candidate-eligible records:** 1241 after excluding unresolved target formulas, the seven provisionally excluded rows, missing targets and duplicate copies. "Eligible" here means eligible for a future analysis subset under the documented Phase 2 rules; it is not a claim that every primary-paper value was independently reverified.
3. **Excluded records:** 10; reasons: seven temperature-derived targets (417-423), one missing target, and exact duplicate copies. Unresolved target formulas are counted separately.
4. **Unresolved records:** 85 (77 provisional unit conversions and 8 review-required records), all `Unresolved` and excluded from the candidate modeling dataset.
5. **Unit conversions:** no new conversion was performed. Units are documented as reported in workbook headers; original target formulas and cached values are preserved. Source conversions in the 85 unresolved records remain unverified.
6. **Missing values:** transparently converted from source placeholders to missing values in canonical columns, with originals retained. No imputation was applied.
7. **Duplicate experiments:** exact record copies, repeated conditions with equal/different capacities, and possible cross-DOI condition signatures were investigated and reported. Potentially distinct repetitions were retained.
8. **Future modeling variables:** candidate material descriptors (support, amine identity, MW/Mn, loading/N content, BET and pore properties) and operating conditions (temperature, CO2 volume fraction, RH) are documented. Protocol fields are optional; DOI is group-only; post-capacity outcomes and target-derived fields are excluded as predictors. Conditional candidates and unresolved definitions are detailed in `eda_report.md`.
9. **Main limitations:** 85 target formulas lack direct source evidence; primary-paper tables/supplements could not be matched; pressure is unavailable; units/bases and protocols vary; missing pore/protocol/outcome data are substantial; observations are publication-clustered; the retained Phase 1 provenance and reference records conflict on deposit version/license metadata.
10. **ML readiness:** a candidate subset is prepared without unresolved/excluded records, but the dataset is **not certified ready for ML**. Source verification, unit/basis harmonization and publication-aware validation decisions remain for scientific review. This phase did not train or evaluate a model.

## Key counts

- Formula cells preserved: 1378.
- Non-exclusion target formula records: 85 unresolved.
- Rows 417-423: excluded, unchanged.
- Candidate subset: 1241 records.
- Workbook SHA-256: `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`.

## Validation executed

- `python -m src.data_engineering --input "C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\raw\dataset.xlsx"` - completed; 1,336 rows read, 1,378 formula cells preserved, 85 unresolved, 7 formula exclusions, 1 missing target, 2 duplicate copies, 1,241 candidate rows.
- `python -m pytest -q` - 9 passed.
- `python -m compileall -q src tests` - passed.
- Output integrity checks - passed for source hash, record counts, formula preservation, exclusion statuses, and leakage-sensitive modeling columns.

## Files created or updated

- `data/raw/dataset.xlsx` - restored as a byte-identical copy because the requested root had no raw workbook; the retained source workbook was not modified.
- `src/data_engineering.py` - reproducible read-only cleaning, audit and EDA pipeline.
- `tests/test_data_engineering.py` - focused cleaning, unit, duplicate and exclusion tests.
- `requirements.txt` - pinned the data-engineering and test dependencies observed in this environment.
- `docs/REFERENCES.md` - documented existing dataset sources and the conflicting deposit version/license statements found in Phase 1 records.
- `data/processed/working_dataset.csv`, `cleaned_dataset.csv`, `modeling_dataset.csv`.
- `reports/results/data_dictionary.csv`, `cleaning_log.csv`, `excluded_records.csv`, `unresolved_records.csv`.
- `reports/results/publication_record_counts.csv`, `categorical_frequencies.csv`, `numerical_summary.csv`, `spearman_feature_target.csv`.
- `reports/eda_report.md`, `data_quality_report.md`, `dataset_provenance.md`, `reports/PHASE_2_COMPLETION_REPORT.md`.
- `figures/phase2/target_distribution.png`
- `figures/phase2/numerical_feature_distributions.png`
- `figures/phase2/numerical_feature_boxplots.png`
- `figures/phase2/spearman_correlation_heatmap.png`
- `figures/phase2/feature_target_relationships.png`
- `figures/phase2/categorical_frequencies.png`
- `figures/phase2/publication_group_sizes.png`
- `figures/phase2/eligible_feature_missingness.png`

`docs/parameters_registry.csv` was not changed; no new scientific parameter or unit conversion was introduced.

Phase 2 stops here pending human review and explicit approval before Phase 3.
