# Phase 3 — Task 3: Target Definition and Comparability Audit

**Project root:** `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI`  
**Audit population:** the 1,241 rows in `data\processed\modeling_dataset.csv`  
**Evidence boundary:** project files only; no web search or new primary-source verification.

## Executive conclusion

The candidate dataset does **not** establish a sufficiently consistent scientific target for pooled supervised regression. The workbook names the target **`CO2 Capacity (mmol/g)`**; the cleaned field is `capacity`. The project files do not establish, record by record or DOI by DOI, whether that value is an equilibrium capacity, a maximum/saturation capacity, or a capacity measured at the end of a finite adsorption period. The source paper’s tables, methods, and supplements needed to determine this are not present in the project.

Accordingly, **all 1,241 candidate records across all 50 DOI groups remain unclassified for target definition**. There are zero source-confirmed equilibrium records, zero source-confirmed finite-time records, and zero source-confirmed maximum-capacity records in the evidence reviewed. This means “not classifiable from available project evidence,” not that the source experiments did not measure those quantities.

An `ads_time` value is present for 1,228 records, but a recorded exposure duration alone does not establish that the target is the endpoint at that time or that equilibrium was reached. Likewise, the presence of temperature, CO2 volume fraction, and humidity values does not establish comparable measurement methods. Total pressure is absent, and the CO2 volume fraction cannot be converted to partial pressure from the available fields.

The 1,241 values can be retained as a **descriptive, mixed “compiled reported capacity” cohort**, with these limitations explicit. They are **not recommended as one pooled supervised-regression target** until source-level endpoint definitions and measurement conditions are verified and harmonized. No values were removed, imputed, corrected, or reclassified in any dataset.

## Evidence reviewed and limits

Reviewed active-root evidence:

- `data\processed\modeling_dataset.csv`, including all 1,241 candidate rows, DOI grouping field, source Excel row identifier, capacity, and recorded conditions.
- `data\processed\cleaned_dataset.csv`, used to verify candidate-to-source-row traceability and target formula flags.
- `data\raw\dataset.xlsx` and the workbook header/field definitions preserved in `reports\results\data_dictionary.csv`.
- `reports\eda_report.md`, `reports\data_quality_report.md`, `reports\dataset_provenance.md`, and `reports\PHASE_2_COMPLETION_REPORT.md`.
- `docs\FORMULA_AUDIT.csv`, `docs\FORMULA_SOURCE_VERIFICATION.md`, `docs\SOURCE_VERIFICATION_RECORDS.csv`, and `docs\REFERENCES.md`.
- Local-file checks found no primary-source PDFs or DOCX files in the project. The references and provenance documents identify the compiled dataset and DOI references, but explicitly do not independently verify every primary-paper measurement.

The project’s dataset-level reference identifies the Wang et al. compiled dataset. It does not supply a per-record operational definition of capacity. The source-verification follow-up documents that original source-paper tables and supplements needed to validate the 85 formula records were unavailable. Workbook formulas and cached values were not treated as source evidence.

## Target definition assessment

| Question | Finding from available project evidence |
|---|---|
| What does the workbook call the target? | `CO2 Capacity (mmol/g)`. The data dictionary describes it as “Reported CO2 adsorption capacity.” |
| Is it explicitly equilibrium capacity? | Not established for any candidate record or DOI group. |
| Is it explicitly maximum/saturation capacity? | Not established for any candidate record or DOI group. |
| Is it explicitly a finite-time endpoint? | Not established for any candidate record or DOI group. `Adsorption Time (min)` is a recorded condition, not proof of the target’s endpoint definition. |
| Which records have enough project evidence to assign one of those classes? | None. The reviewed project contains no source-paper measurement definition or table mapping that supports record-level assignment. |
| What remains unknown? | The endpoint definition, equilibrium criterion, measurement time interpretation, and whether values from different publications represent the same construct. |
| Are candidate targets formula-derived? | No. All 1,241 candidate capacity values map to non-formula cells in the cleaned dataset. That is a traceability fact, not source verification. |
| Does non-formula status verify a source value? | No. Candidate eligibility and workbook transcription do not establish that the original paper’s value, unit, or interpretation is correct. |

### Overall cohort and classification counts

| Evidence-based classification | Candidate records | DOI groups | Interpretation |
|---|---:|---:|---|
| Source-confirmed equilibrium capacity | 0 | 0 | No project evidence supports this classification. |
| Source-confirmed finite-time capacity | 0 | 0 | Adsorption-time values alone are insufficient to establish this endpoint. |
| Source-confirmed maximum/saturation capacity | 0 | 0 | No project evidence supports this classification. |
| Target definition unknown / workbook label only | 1,241 | 50 | All candidate records fall here pending source review. |

These are evidence-status counts, not assertions about what the cited papers may say outside the project.

## Candidate record and provenance audit

The candidate dataset contains **1,241 rows**, **50 DOI groups**, and **1,241 distinct, nonmissing `source_excel_row` identifiers**. Each candidate source-row identifier was matched to exactly one cleaned-dataset row. DOI and capacity values matched across that join, and no candidate row had a populated `formula__capacity` field. These checks confirm internal project traceability; they do not verify primary-paper values or target definitions.

The candidate set includes no formula-derived target records. Separately, the project’s target-formula audit reports **85 non-exclusion formula records as `Unresolved`** and seven temperature-derived formula rows, Excel rows **417–423**, as excluded. Those records remain outside this audit’s candidate population; none was reinstated.

The Phase 2 audit also identifies repeated/conflicting observations. In the 1,241-row candidate table, 28 rows carry the `repeat_conflicting_capacity` audit label, and 43 `repeat_group_id` values occur more than once. These flags warrant source-aware interpretation; they do not prove that records are erroneous or scientifically equivalent replicates.

## Experimental conditions and material identity

Coverage below means a value is present in the compiled candidate dataset. It does **not** mean its source-paper definition or measurement method was independently checked.

| Field | Candidate coverage and observed values | Comparability limitation |
|---|---|---|
| Temperature | 1,241/1,241 present; -30 to 200.0099 °C. | Publications cover different operating ranges and protocols; source measurement conditions were not verified. |
| CO2 concentration | 1,241/1,241 present; 0.02 to 100 vol%. | Volume fraction is not partial pressure. Total pressure is not recorded, so the CO2 driving force cannot be reconstructed consistently. |
| Total pressure | 0/1,241; no total-pressure field in the workbook/data dictionary or candidate schema. | A material operating condition is unavailable for cross-study normalization. |
| Relative humidity | 1,241/1,241 present; 0 to 100%. | Humidity basis, conditioning, and measurement protocol are not established consistently. |
| Flow rate | 1,064/1,241 present; 177 missing across seven DOI groups; observed 20 to 300 mL/min. | Protocol-dependent; missingness is publication-clustered and flow is not a material property. |
| Adsorption time | 1,228/1,241 present; 13 missing in one DOI group; observed 16 to 1,440 min. | Exposure duration does not by itself establish the capacity endpoint or equilibrium. Most DOI groups report a single time, two groups vary time, and one group has no values. |
| Support and amine labels | Both fields populated for 1,241/1,241 candidate records. There are 31 support labels and 30 amine labels. | Labels are compiled source terminology; identity normalization and formulation equivalence are not verified. |

The candidate set spans distinct feeds and conditions, including very dilute CO2 and concentrated/pure-CO2 conditions. These domains must not be treated as equivalent merely because they share a capacity unit. Pressure absence prevents conversion of volume fraction to partial pressure. Material labels and numeric descriptors are also publication-dependent; DOI grouping alone does not remove shared-material or protocol dependence.

## Publication-level heterogeneity

DOI group sizes range from **1 to 96 records**, with median **21**. The ten largest groups are reported in `reports\results\publication_record_counts.csv`; the complete per-DOI target and condition summaries are in `results\target_comparability_summary.csv`.

The observed candidate capacity distribution is **0 to 6.93 mmol/g**, with median **1.6053 mmol/g** and 10 zero values. DOI-level medians range from **0.265 mmol/g** (`10.1016/j.micromeso.2023.112714`) to **5.025 mmol/g** (`10.1021/ef502656t`). The largest within-DOI capacity range is **4.77 mmol/g** in a five-record group (`10.1021/acs.iecr.2c02268`). These are descriptive differences only: materials, feed conditions, and reporting conventions differ, so the between-group values cannot be interpreted as publication bias or as evidence of a common endpoint.

Condition reporting is also study-structured. Within the 50 DOI groups:

- Temperature varies within 27 groups and is fixed at one recorded value within 23.
- CO2 volume fraction varies within 14 groups and is fixed within 36.
- RH varies within 12 groups and is fixed within 38.
- Flow is entirely absent in seven groups; partial or complete availability is shown per DOI in the CSV.
- Adsorption time is entirely absent in one group, varies within two groups, and is fixed at one recorded value in 47 groups.

The project reports 81 distinct support–amine label pairs, of which 16 appear in more than one DOI. A matching pair of labels does not prove that formulation, loading, preparation, or measurement protocol is identical across those papers.

## Is one pooled regression target defensible?

**No, not on the present evidence.** A shared `mmol/g` unit does not establish a shared measurement construct. The target might represent different endpoints across publications; the data do not establish equilibrium status, maximum capacity, or measurement-time semantics. Experimental conditions vary substantially, total pressure is absent, and the source-specific methods and original values have not been independently checked.

DOI-grouped validation would address some publication leakage, but it would not repair target-definition inconsistency, missing total pressure, or study-specific measurement differences. It could also leave validation folds comparing unlike endpoint definitions.

## Future cohort options

1. **Strict equilibrium-only cohort:** currently **0 confirmed records**. Do not construct one from the `ads_time` field. Require source text or table evidence defining the reported value as equilibrium, including the criterion used.
2. **Finite-time capacity cohort:** currently **0 confirmed records**. A recorded adsorption duration is not enough; source evidence must connect that duration to the target value and establish comparable protocol semantics.
3. **Maximum/saturation-capacity cohort:** currently **0 confirmed records**. Require explicit source definition and measurement/modeling basis.
4. **Mixed exploratory cohort:** all **1,241 compiled values** may be retained for descriptive summaries under the label “workbook-reported CO2 capacity (mmol/g), endpoint definition unresolved.” This is not a recommendation to train one pooled regression model. Any later exploratory modeling would require explicit human approval, source-aware sensitivity analyses, and clear qualification that target comparability has not been established.

### Evidence needed before reconsidering supervised regression

For each DOI and relevant record, obtain the original paper and any supporting information; identify the source table/figure and exact reported value/unit; determine whether the value is equilibrium, finite-time, maximum, or another endpoint; document equilibrium criteria and time semantics; verify temperature, feed concentration, total pressure, humidity, and flow definitions; and reconcile material identity and units. Do not fill these fields from numeric appearance or workbook formulas.

## Deliverable and verification

`results\target_comparability_summary.csv` contains one row for each of the 50 DOI groups, with record count, capacity minimum/maximum/median, condition coverage, pressure availability, target-definition evidence, comparability class, unresolved issues, and recommendation. Capacity summaries are descriptive statistics over the unchanged candidate target values.

Numeric values in the summary are formatted to 12 significant digits for readability; this is presentation-only and no dataset value was changed.

The raw workbook and modeling dataset were read only. Rows 417–423 and all other excluded records remain excluded. No target value was edited, removed, imputed, or corrected. No model training, train/test split, tuning, or performance-metric calculation was performed.

**Stop condition:** target comparability is unresolved. The candidate dataset is not approved as a pooled supervised-regression cohort; stop pending human review and primary-source evidence.
