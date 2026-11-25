# Phase 3 — Task 3 Final Verification and Reconciliation

**Project root:** `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI`  
**Mode:** read-only verification; this report is the only file created for this check.

## 1. Repeat-count reconciliation

The difference between 30 and 28 is due to **different record populations**, not a change in diagnostic definition or a reporting error.

| Source | Population | `repeat_conflicting_capacity` rows | Distinct `repeat_group_id` values |
|---|---:|---:|---:|
| `data\processed\cleaned_dataset.csv` and the full-population count in `reports\data_quality_report.md` | 1,336 cleaned workbook records | 30 | 12 |
| `data\processed\modeling_dataset.csv` and `docs\PHASE_3_TARGET_COMPARABILITY_REPORT.md` | 1,241 eligible candidate records | 28 | 12 |

These are **row counts**, not group counts. The Phase 2 quality table’s class counts sum to 1,336, so its 30 is a full cleaned-population count. The Phase 2 EDA report and completion report discuss the 1,241-row candidate population but do not report a separate conflicting-capacity row count. The per-DOI comparability CSV contains no repeat-class field; its DOI record counts sum to 1,241.

The diagnostic definition is unchanged. In `src\data_engineering.py`, rows are grouped using the DOI, material/composition, support-property, and operating-condition fields in `REPEAT_KEY_COLUMNS` (exact duplicate copies are not added to repeat groups). A group with more than one distinct capacity is labelled `repeat_conflicting_capacity`; the label is assigned to its member rows.

Exactly two of the 30 full-population rows are not in the candidate dataset:

- Excel row **168**, DOI `10.1016/j.apenergy.2014.09.057`, is `Unresolved` because its target formula lacks source verification. Its remaining candidate group member is row 169.
- Excel row **417**, DOI `10.1021/ie300180u`, is excluded as temperature-derived. Its remaining candidate group member is row 414.

Both excluded rows carry the `repeat_conflicting_capacity` label in the cleaned data. Their eligible counterparts retain the label inherited from the full-population repeat group. Consequently, the candidate table has 28 labelled rows across the same 12 group IDs; two of those IDs have only one candidate member after filtering. There is no evidence of a changed diagnostic definition.

## 2. Independent per-DOI coverage validation

The coverage values were recomputed directly from every row of `data\processed\modeling_dataset.csv`, grouped by `publication_group_for_split` (DOI). For numeric fields, the check independently counted nonblank values and recomputed each group’s minimum and maximum, using the CSV’s 12-significant-digit display convention. Pressure availability was checked against the candidate schema, which has no pressure field.

| Summary field | DOI groups checked | Coverage entries checked | Mismatches |
|---|---:|---:|---:|
| `temperature_coverage` | 50 | 50 | 0 |
| `co2_concentration_coverage` | 50 | 50 | 0 |
| `pressure_availability` | 50 | 50 | 0 |
| `humidity_coverage` | 50 | 50 | 0 |
| `adsorption_time_coverage` | 50 | 50 | 0 |
| **Total** | **50** | **250** | **0** |

**Mismatch details:** none. There are no DOI/field pairs for which an expected value differs from the recorded CSV value.

Independent overall checks against the candidate rows:

- Temperature: 1,241/1,241 present; range **-30 to 200.009941646855 °C**.
- CO2 concentration: 1,241/1,241 present; range **0.02 to 100 vol%**.
- Total pressure: no pressure-like field in the candidate schema; **0/1,241 available**.
- Relative humidity: 1,241/1,241 present; range **0 to 100%**.
- Adsorption time: 1,228/1,241 present; **13 missing in one DOI group**; range **16 to 1,440 min**.

These coverage checks validate the compiled dataset fields only; they do not establish primary-source measurement methods or target definitions.

## 3. Report and CSV consistency

- The candidate dataset and summary CSV both contain the same **50 DOI groups**.
- The CSV has one row per DOI, and its `record_count` values sum to **1,241**.
- Every per-DOI record count and capacity minimum, maximum, and median in the CSV matches a recomputation from the candidate dataset.
- The Markdown report’s overall temperature, CO2 concentration, pressure, humidity, and adsorption-time coverage statements agree with the dataset and per-DOI CSV.
- All **50 DOI groups** and **1,241 candidate records** remain classified as target-definition **Unknown**. No group is silently treated as equilibrium, finite-time, or maximum capacity.
- The report and CSV agree that pressure is unavailable and that adsorption-time presence does not establish an endpoint definition.

## 4. Target-formula and exclusion status

Read-only checks confirmed:

- `docs\SOURCE_VERIFICATION_RECORDS.csv` still contains **85 records**, all with `verification_status=Unresolved`.
- The cleaned dataset retains 92 target-formula records: 85 unresolved and seven temperature-derived exclusions.
- Rows **417–423** remain excluded and are absent from the candidate dataset.
- All **10** entries in `reports\results\excluded_records.csv` and all **85** unresolved source-verification records remain absent from the 1,241-row candidate dataset.
- No candidate target has a populated `formula__capacity` field.

No existing report, summary, dataset, or source-verification record was modified during this verification. No model was trained, no split or tuning was performed, and no model-performance metrics were calculated.

## Verification decision

**Task 3 deliverables pass internal verification:** the repeat-count difference is reconciled, all 250 per-DOI coverage fields match, and the report and CSV agree on populations and classifications.

This does **not** resolve the scientific target-definition limitation. The 1,241 observations remain unclassified as equilibrium, finite-time, or maximum capacity from available project evidence, so the dataset is still **not approved as a scientifically comparable pooled regression target or ML-ready cohort**.
