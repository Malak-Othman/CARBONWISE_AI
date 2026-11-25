# Phase 3 - Task 5: Final ML Readiness Decision

**Authoritative root:** `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI`  
**Decision date:** 2026-11-25  
**Scope:** Read-only scientific decision and audit. No model, split, tuning, metric, or model artifact was created.

## Executive decision

**Decision 3: NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION.**

There is no source-verified subset suitable for supervised regression, and no narrowly defined predictive/exploratory experiment is approved. The 1,241-row candidate set is a descriptive compilation, not a validated regression cohort. All 50 DOI target groups remain unknown for equilibrium, finite-time, saturation, working, or other endpoint definitions. No exact primary-source table/figure/supplement value match has been established. The cohort registry has zero records eligible for supervised regression.

Phase 3 may close administratively only if the decision is recorded as **blocked for predictive modeling** with the evidence gaps below. This is not scientific approval to begin Phase 4 or train a model.

## Evidence reconciled

Reviewed the readiness report; feature audit and 33-row feature summary; target comparability report and 50-group summary; primary-source report, source CSV, cohort registry, record-level assignments and Task 4 final verification; feature register; validation, missing-data, baseline, metrics, sensitivity and applicability-domain plans; Phase 2 EDA, quality and completion reports. The raw workbook, cleaned dataset, and modeling dataset were read only. No external sources were used for this Task 5 review.

### A. Target readiness

| Question | Finding |
|---|---|
| Is the scientific target defined? | No. The workbook labels it `CO2 Capacity (mmol/g)`, but that does not establish one operational definition. |
| Is original unit/reporting basis verified? | No. The workbook uses mmol/g; original paper units and whether capacity is per gram of total adsorbent, support, amine, or another basis are not verified. |
| Is the endpoint known? | No. Equilibrium, finite-time, maximum/saturation, dynamic/breakthrough, working-capacity, or other endpoint classes are unestablished. |
| Is equilibrium established? | No. `ads_time` is exposure time, not evidence that the target is an endpoint at that time or that equilibrium was reached. |
| Are source values traceable to exact locations? | No. There are zero record-level capacity matches to an exact table, figure, equation, page, or supplement. Metadata and abstracts are not value verification. |
| Is any supervised subset source-verified? | No. The source CSV has 48 Unverified and 2 Inaccessible DOI groups; zero Verified and zero Partially Verified statuses. |
| Are conditions comparable? | Not established. Total pressure is absent; CO2 volume fraction is not partial pressure without total pressure. Temperature, RH, flow, time, materials, and methods are not source-harmonized. |

The Task 4 repository abstract for `10.1016/j.micromeso.2015.01.044` mentions TGA and capacity at 0.1 bar, but its full article/SI and record mapping were inaccessible. The stored DOI `10.1021/acsenviro-u.3c00010` returned 404 and must not be guessed or silently corrected. These facts do not establish an eligible record.

### B. Feature-by-feature final decision

Statuses are feature dispositions, not authorization to model. No feature is approved for the core model. The two conditional entries permit only future, pre-specified protocol sensitivity after a source-defined cohort and explicit human approval.

| Feature | Final status | Reason |
|---|---|---|
| `support` | Unresolved — Source Evidence Required | Chemically meaningful support label, but labels are strongly publication-structured: 31 levels, 18 confined to one DOI; no source-verified material equivalence. |
| `amine1` | Unresolved — Source Evidence Required | Chemically relevant amine identity, but 30 labels are sparse/publication-dependent; 21 occur in one DOI and 16 have five or fewer rows. |
| `organic_pct` | Unresolved — Source Evidence Required | Workbook reports percent on adsorbent basis, but the basis is not established across sources; values include 135% at rows 431/442 and 133% at row 971. |
| `n_content` | Unresolved — Source Evidence Required | Do not approve as predictor. Of 649 formula-derived records, 267 are reported to depend directly/transitively on capacity (258 direct, 9 transitive); all 649 remain unresolved. The record-level register also has a contradictory flag on the other 382 formula rows. |
| `bet` | Unresolved — Source Evidence Required | Relevant support descriptor, but measurement and pretreatment methods may vary by publication; primary-source values were not verified. |
| `pore_vol` | Unresolved — Source Evidence Required | Relevant support descriptor, but source measurement and reporting conventions may differ across papers. |
| `pore_diam` | Unresolved — Source Evidence Required | 23 candidate values missing; four are formula-derived and unresolved. Three formulas at rows 1190-1192 reference next-row BET cells; the physical basis is undocumented. |
| `temp_c` | Unresolved — Source Evidence Required | Operating condition is relevant, but target endpoint and source measurement protocols vary; a common pooled condition-response meaning is not established. |
| `co2_vol` | Unresolved — Source Evidence Required | Feed volume fraction is recorded, but is not partial pressure; total pressure is absent and source-specific feed conditions are unverified. |
| `rh` | Unresolved — Source Evidence Required | Potential operating condition, but humidity basis and measurement/conditioning protocols are not consistently established. |
| `mw` | Unresolved — Source Evidence Required | Workbook label combines MW and Mn; 14 candidate values are formula-derived and unresolved. These quantities are not interchangeable. |
| `add2_ratio` | Unresolved — Source Evidence Required | Ratio basis and numerator/denominator are unresolved; 92 candidate values are formula-derived. |
| `add3_ratio` | Unresolved — Source Evidence Required | Ratio basis is unresolved; nine candidate values are formula-derived. |
| `oh_to_n` | Unresolved — Source Evidence Required | Definition and stoichiometric basis are unresolved; 70 candidate values are formula-derived. No direct target reference found does not establish validity. |
| `flow` | Approved for Conditional/Sensitivity Use | Experimental protocol field with 177/1,241 missing across seven DOI groups; missingness may encode publication procedure rather than random absence. |
| `ads_time` | Approved for Conditional/Sensitivity Use | Experimental protocol field with 13/1,241 missing in one DOI group; finite exposure time does not establish the target endpoint or equilibrium. |
| `additive2` | Excluded | Highly sparse and publication-structured: source-coded 0 denotes no additive (1,053 records/49 DOIs); non-zero categories are sparse and often confined to one DOI. |
| `additive3` | Excluded | Extreme sparsity: 1,233 source-coded zeros; CTAC appears in eight records from one DOI. |
| `amine_ratio_raw` | Excluded | Possible Excel time-coercion affects rows 290 and 774; parsing intended ratios would require guessing. |
| `capacity` | Excluded | This is the outcome, not a predictor. The workbook labels it mmol/g, but original source unit/reporting basis, endpoint, equilibrium status, and exact paper locations remain unverified for all 1,241 records. |
| `doi` | Excluded | Publication identifier and grouping key; it can encode study identity rather than transferable chemistry. |
| `source_excel_row` | Excluded | Source-row identifier; not a scientific measurement. |
| `amine_eff` | Excluded | Post-capacity efficiency outcome; 300 candidate formula-derived records, with 291 candidate formulas directly using capacity. |
| `t_half` | Excluded | Kinetic response measured after adsorption; post-outcome for initial capacity prediction and 600 candidate values missing. |
| `t_90` | Excluded | Kinetic response measured after adsorption; post-outcome and 679 candidate values missing. |
| `des_temp` | Excluded | Desorption/regeneration outcome; post-capacity and 1,049 candidate values missing. |
| `wt_loss` | Excluded | Stability outcome measured during/after operation; post-capacity and 1,195 candidate values missing. |
| `cap_loss` | Excluded | Capacity-loss stability outcome; post-outcome and 1,049 candidate values missing. |
| `cycle_n` | Excluded | Cycle/regeneration record field; post-capacity protocol/outcome information and 1,049 candidate values missing. |
| `heat_ads` | Excluded | Adsorption heat is outcome-derived/post-capacity in this dataset and is missing for 1,206 candidate records. |
| `publication_group_for_split` | Excluded | Validation grouping metadata, not a physical feature; publication labels can leak study identity. |
| `repeat_group_id` | Excluded | Audit identifier linking repeated-condition records; not a physical feature. |
| `repeat_class` | Excluded | Audit classification, potentially derived from target/repeat patterns; not a physical feature. |

**Status counts:** 0 Approved for Core Model; 2 Approved for Conditional/Sensitivity Use; 14 Unresolved - Source Evidence Required; 17 Excluded. The two conditional protocol variables are not authorized while the overall modeling decision is Not Approved. Feature-specific evidence gaps, permitted use, and prohibited use are in [final_feature_eligibility.csv](../results/final_feature_eligibility.csv).

#### Specific scientific dispositions

- **Material identity:** `support` (31 labels, 18 confined to one DOI) and `amine1` (30 labels, 21 confined to one DOI) are chemically relevant but unresolved for source identity, cross-publication equivalence, and publication dependence. Sparse categories can act as publication/material identifiers; do not merge labels without documented chemical justification.
- **Composition and loading:** `organic_pct` remains unresolved. Rows 431 and 442 are 135%, and row 971 is 133%; retain unchanged, do not correct/delete, and establish the source mass basis before use. `n_content` is not approved: 267 of 649 formula-derived values directly/transitively depend on capacity (258 direct, 9 transitive); all 649 formula-derived values remain unresolved. The other 382 formula bases and all reported-value provenance still require verification.
- **Formula/basis fields:** `mw` is ambiguous between MW and Mn; 14 candidate values are formula-derived. `add2_ratio` has 92 formula-derived values, `add3_ratio` 9, and `oh_to_n` 70; their bases/definitions remain unresolved. `pore_diam` has 23 missing values and 4 formula-derived values; rows 1190-1192 reference next-row BET cells and require source/formula review.
- **Operating fields:** `bet`, `pore_vol`, `temp_c`, `co2_vol`, and `rh` remain unresolved pending source-method comparability. CO2 volume fraction cannot replace partial pressure without total pressure. `flow` (177 missing; 7 DOI groups) and `ads_time` (13 missing; 1 DOI group) are only conditional future protocol-sensitivity variables; neither establishes equilibrium.
- **Categoricals:** `additive2` is excluded from core because non-zero labels are sparse/publication-specific (source-coded no-additive zero occurs in 1,053 records/49 DOIs). `additive3` is excluded; CTAC occurs in 8 records from one DOI. `amine_ratio_raw` is excluded until possible Excel time-coercion at rows 290 and 774 is resolved.
- **Target/identifiers/outcomes:** `capacity` is target-only and not an input feature; the target itself is not approved. DOI/publication group are grouping-only; `source_excel_row`, repeat IDs/classes and audit/formula metadata are not predictors. `amine_eff` is outcome-derived (300 formula-derived candidate values; 291 candidate formulas directly use capacity). `t_half`, `t_90`, `des_temp`, `wt_loss`, `cap_loss`, `cycle_n`, and `heat_ads` are post-capacity kinetic/regeneration/stability/outcome fields and are excluded from initial-capacity predictors.

#### Evidence-register inconsistency requiring resolution

A row-level inconsistency was found in `docs/ML_FEATURE_ELIGIBILITY.csv`. Its 1,241 `n_content` record assessments divide 649 formula-derived rows into 267 decisions explicitly marked capacity-dependent and 382 decisions marked formula-basis unresolved. However, the `record_specific_flag` on those 382 unresolved rows also says that the formula directly or transitively depends on capacity. Sample rows include row 2 (`=E2*14*10/600`) and row 354 (`=F353*E354/E353`), while the feature audit describes non-capacity formula families and separately counts 267 capacity-dependent rows. This conflicts with the feature audit's 267/649 dependency conclusion and the row-level flags. It is not repaired here; the register and prior reports were not modified. Keep all `n_content` unresolved and out of any predictor matrix until human-reviewed row-by-row reconciliation is completed.

A wording ambiguity also remains in the Task 4 report: it calls the abstract evidence a limited partial status, while the source CSV and Task 4 final verification classify that DOI as Inaccessible (zero Partially Verified groups). This decision uses the structured source CSV and final verification count, and preserves the abstract facts without treating any record as verified. Prior Task 4 files were not edited.

### C. Validation readiness

The proposed DOI-grouped `GroupKFold` (5 folds, shuffle, `random_state=2025`) is necessary to prevent records from the same paper crossing train/test boundaries, but it is **not sufficient to establish scientific validity**. DOI groups range from 1 to 96 records, so fold sizes and target/domain coverage may be imbalanced. GroupKFold does not guarantee balance by material family, target range, CO2 regime, or missingness; 16 of 81 support-amine pairs occur in multiple DOI groups, so shared formulation/material dependence can still cross folds.

If a cohort is later approved, audit fold allocations before any run; keep DOI/source identifiers out of predictors; fit imputation, scaling, encoding and feature selection inside training folds; use nested DOI-grouped CV if tuning or feature selection is done; and define any final held-out DOI set independently of model development. Check held-out material/category and operating-domain coverage and applicability-domain warnings. No split has been created now.

### D. Modeling decision and approval gate

**Selected option: 3. Not approved for predictive modeling pending source verification and target definition.** Option 2 is also not approved: a descriptive-only group is not a defensible predictive experiment, and no source-supported subset with a common target definition exists. Do not start Phase 4 predictive modeling.

Decision-changing evidence would include: (1) accessible original papers and official supplements; (2) exact source table/figure/page and original value/unit matched to each candidate record; (3) target endpoint, measurement method, equilibrium criterion and capacity basis; (4) comparable temperature, CO2 concentration and total pressure, RH, flow/time and gas/material conditions; (5) resolved DOI identity and material/amine/loading mapping; (6) documented feature units and source definitions; (7) human-reviewed correction/reconciliation of the `n_content` formula dependency flags; and (8) an approved cohort, feature list, preprocessing/environment, grouped/nested validation and independent test policy.

Until the approval gate is passed, prohibit model fitting, split generation, hyperparameter tuning, feature selection by performance, model-performance metrics, model artifacts, and any change to raw/cleaned/modeling datasets.

### E. Phase 3 completion status

| Task | Status | Outcome |
|---|---|---|
| Task 1 - ML readiness/protocol | Complete as documentation | Proposed validation and ML plans documented; no training or split. |
| Task 2 - Feature eligibility audit | Complete as audit; predictor approval blocked | 33 column-level entries reviewed; no core feature approved; `n_content` leakage and register inconsistency remain blockers. |
| Task 3 - Target comparability | Complete as audit; target unresolved | All 1,241 records/50 DOI groups remain Unknown; final coverage reconciliation found 0 mismatches. |
| Task 4 - Primary-source verification/cohort approval | Complete as evidence-limited audit | 0 Verified; 48 Unverified; 2 Inaccessible; no source-matched records and no supervised cohort. |
| Task 5 - Final readiness decision | Complete | Option 3 selected; no predictive modeling authorization. |

**Administrative closure:** Phase 3 may close administratively if the project record explicitly preserves the non-approval decision, evidence gaps, and register inconsistency. Scientific/modeling readiness is **not** achieved. Phase 4 predictive work remains blocked pending human review and primary-source evidence.

### Integrity validation

Read-only CSV/row assertions returned: 1,241 candidate rows, 50 DOI groups, 1,241 unique source rows; target summary has 50 groups summing to 1,241 and all classes Unknown; source CSV has 48 Unverified/2 Inaccessible and zero source-matched values; assignment has 1,241 unique rows, all Unverified; cohort registry reconciles at 1,241/50 with supervised eligibility No; 85 formula records remain Unresolved; rows 417-423 remain excluded.

Protected SHA-256 values match recorded baselines:

- Raw workbook: `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`
- Cleaned dataset: `b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b`
- Modeling dataset: `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b`

Validation commands and results:

1. `python -c "import csv; p=r'C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\processed\modeling_dataset.csv'; r=list(csv.DictReader(open(p,encoding='utf-8-sig',newline=''))); print(len(r),len({x['publication_group_for_split'] for x in r}),len({x['source_excel_row'] for x in r}))"` - returned `1241 50 1241`.
2. `Get-FileHash -Algorithm SHA256 -Path @('C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\raw\dataset.xlsx', 'C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\processed\cleaned_dataset.csv', 'C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\processed\modeling_dataset.csv')` - hashes matched the values above.
3. Read-only integrity assertion, run from the project root:

   ```powershell
   python -c "import csv,hashlib,pathlib; p=pathlib.Path.cwd(); R=lambda q:list(csv.DictReader((p/q).open(encoding='utf-8-sig',newline=''))); assert all((p/q).is_file() for q in ['docs/PHASE_3_FINAL_ML_READINESS_DECISION.md','results/final_feature_eligibility.csv','docs/PHASE_3_COMPLETION_CHECKLIST.md']); m=R('data/processed/modeling_dataset.csv'); assert len(m)==1241 and len({r['publication_group_for_split'] for r in m})==50 and len({r['source_excel_row'] for r in m})==1241; v=R('docs/SOURCE_VERIFICATION_RECORDS.csv'); assert len(v)==85 and {r['verification_status'] for r in v}=={'Unresolved'}; a=R('docs/FORMULA_AUDIT.csv'); assert all(next(r for r in a if r['excel_row']==str(i))['status']=='EXCLUDE_PENDING_SOURCE_VERIFICATION' for i in range(417,424)); t=R('results/target_comparability_summary.csv'); assert len(t)==50 and sum(int(r['record_count']) for r in t)==1241 and all(r['comparability_class'].startswith('Unknown') for r in t); s=R('results/primary_source_verification.csv'); assert len(s)==50 and {r['source_verification_status'] for r in s}=={'Unverified','Inaccessible'} and sum(int(r['matched_dataset_records'] or 0) for r in s)==0; c=R('results/modeling_cohort_registry.csv'); assert len(c)==1 and c[0]['record_count']=='1241' and c[0]['doi_group_count']=='50' and c[0]['eligible_for_supervised_regression']=='No'; x=R('results/record_level_cohort_assignment.csv'); assert len(x)==1241 and len({r['source_excel_row'] for r in x})==1241 and {r['record_verification_status'] for r in x}=={'Unverified'}; f=R('results/final_feature_eligibility.csv'); assert len(f)==33 and sum(r['final_status']=='Approved for Core Model' for r in f)==0 and sum(r['final_status']=='Approved for Conditional/Sensitivity Use' for r in f)==2 and sum(r['final_status']=='Unresolved — Source Evidence Required' for r in f)==14 and sum(r['final_status']=='Excluded' for r in f)==17; expected=['b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce','b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b','373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b']; actual=[hashlib.sha256((p/q).read_bytes()).hexdigest() for q in ['data/raw/dataset.xlsx','data/processed/cleaned_dataset.csv','data/processed/modeling_dataset.csv']]; assert actual==expected; print('PASS: deliverables, 1241/50/unique rows, 85 Unresolved, excluded rows 417-423, 50 Unknown DOI groups, primary-source/cohort/assignment counts, 33 feature decisions, and all 3 SHA-256 baselines.')"
   ```

   Result: `PASS: deliverables, 1241/50/unique rows, 85 Unresolved, excluded rows 417-423, 50 Unknown DOI groups, primary-source/cohort/assignment counts, 33 feature decisions, and all 3 SHA-256 baselines.` No training, split, tuning, or metric command was run.

No previous audit report or dataset was modified during this Task 5 decision.
