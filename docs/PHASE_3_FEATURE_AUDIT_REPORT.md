# Phase 3, Task 2 — Feature Eligibility Audit

**Audit scope:** read-only scientific and statistical audit of the existing feature-eligibility register, its project evidence, and formula provenance in the raw workbook. No model, split, or performance metric was produced.

## Executive conclusion

The existing feature register is not sufficient to approve a core predictor set. In particular, its `n_content` column-level entry says “Potential primary feature,” but inspection of the workbook formulas shows material target leakage that the earlier readiness assessment did not identify:

- The workbook contains **705** formula cells in N content; **649** belong to the 1,241-row Phase 2 candidate population.
- **258 candidate formulas** directly reference `T` (`CO2 Capacity`) and `U` (`Amine Efficiency`) using `=Trow/Urow` (including a whitespace variant).
- A further **9 candidate formulas** in rows 342–350 refer through adjacent N-content cells to row 351's `=T351/U351` formula. Thus **267 candidate N-content values have a direct or transitive capacity dependency**.
- The other **382 formula-derived candidate N-content values** also lack primary-source evidence for their formula basis. Formula text and cached values are evidence of what the workbook stores, not confirmation that the calculation or units represent the source experiment.

Therefore, **do not use `n_content` as a core predictor in its current form**. Treat all 649 formula-derived N-content feature-records as unresolved; specifically exclude the 267 capacity-dependent ones from any predictor matrix. The 592 non-formula N-content values still require source/definition verification before being approved.

No candidate feature is fully cleared for cross-publication modeling based on the available evidence. A conditional future shortlist is `support`, `amine1`, `BET`, `pore_vol`, `temp_c`, `co2_vol`, and `rh`, subject to source comparability and DOI-aware assessment. `organic_pct` and `pore_diam` need additional basis/formula review. Exclude `flow` and `ads_time` from the core material-property set; retain them only for a prespecified protocol sensitivity analysis. Hold `mw`, additive ratios, `oh_to_n`, `amine_ratio_raw`, and `n_content` until the issues below are resolved.

The source workbook and Phase 2 datasets were not modified. The existing feature register's **decision/status text only** was updated to mark formula-derived feature records unresolved; feature values and formula expressions were preserved.

## Project root and evidence boundary

**Authoritative root:** `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI`. No sibling project copy was consulted for this audit.

Reviewed evidence in this root:

- `docs\ML_FEATURE_ELIGIBILITY.csv` and the existing Phase 3 readiness, validation, missing-data, sensitivity, and applicability-domain documents.
- `reports\eda_report.md`, `reports\data_quality_report.md`, `reports\dataset_provenance.md`, `reports\PHASE_2_COMPLETION_REPORT.md`, and the Phase 2 data dictionary, cleaning log, excluded/unresolved records, publication counts, numerical summary, and categorical frequency table.
- `docs\FORMULA_AUDIT.csv`, `docs\FORMULA_SOURCE_VERIFICATION.md`, `docs\SOURCE_VERIFICATION_RECORDS.csv`, `docs\REFERENCES.md`, and `docs\parameters_registry.csv`.
- `CARBONWISE_AI_SPECIFICATION.md`, `src\data_engineering.py`, the raw workbook `data\raw\dataset.xlsx`, and the Phase 2 `cleaned_dataset.csv` and `modeling_dataset.csv`.

The workbook was opened read-only with formula text and cached values viewed separately. Formula strings were not recalculated or edited. No primary-paper PDF, source table, or supplement establishing the feature-formula bases is present in the reviewed project evidence. Accordingly, a workbook formula can be transcribed and its referenced cells identified, but its source-scientific validity cannot be declared verified.

## Population and existing register

- Workbook: 1,336 observation rows; 52 DOI groups; 1,378 formula cells overall.
- Phase 2 candidate population: 1,241 rows and 50 DOI groups. All candidate target cells are non-formula entries.
- Target formulas: 85 remain `Unresolved`; seven temperature-derived target formulas at rows 417–423 remain excluded. None is reinstated here.
- `ML_FEATURE_ELIGIBILITY.csv` has 33 column-level entries and 19 record-level candidate-feature assessments for each of the 1,241 candidate rows.
- Its record-level table contains formula expressions and value-availability flags, not copied predictor/target values. This audit preserves that design.

The previous readiness report's statement that formula-backed inputs “are not target formulas” is incomplete for N content: the formulas are in the N-content column, but 267 eligible N-content values depend directly or transitively on the capacity target.

## N-content formula provenance and leakage

The workbook headers identify column **D** as `MW or Mn (g/mol)`, **E** as `Organic Content on Adsorbent Basis (%)`, **F** as `N Content on Adsorbent Basis (mmol/g)`, **T** as `CO2 Capacity (mmol/g)`, and **U** as `Amine Efficiency (mmol/mmol)`. The pattern table below uses `#` in place of row numbers; the exact cell expressions remain in the workbook and record-level feature register.

| Normalized formula pattern | Workbook cells | Candidate cells | Referenced column(s) |
|---|---:|---:|---|
| `=T#/U#` | 249 | 244 | T, U |
| `=E#*5*10/D#` | 80 | 60 | E, D |
| `=E#*14*10/600` | 59 | 59 | E |
| `=E#*4*10/D#` | 37 | 37 | E, D |
| `=E#*7.36*10/D#` | 36 | 36 | E, D |
| `=E#*14*10/D#` | 22 | 20 | E, D |
| `=F#*E#/E#` | 20 | 20 | F, E |
| `=E#*226.51*10/D#` | 19 | 19 | E, D |
| `=E#*5*10/189.5` | 16 | 16 | E |
| `= T#/U#` | 14 | 14 | T, U |
| `=E#*13*10/D#` | 13 | 13 | E, D |
| `=E#*263*10/D#` | 13 | 13 | E, D |
| `=E#*12*10/D#` | 12 | 0 | E, D |
| `=E#*22.9*10/D#` | 12 | 0 | E, D |
| `=E#*3*10/D#` | 12 | 12 | E, D |
| `=E#*13*10/600` | 9 | 9 | E |
| `=11*(1-E#%)` | 8 | 8 | E |
| `=4.3*(1-E#%)` | 8 | 8 | E |
| `=E#*15*10/600` | 8 | 8 | E |
| `=E#*2*10/D#` | 7 | 7 | E, D |
| `=14*E#*10/D#` | 6 | 6 | E, D |
| `=E#*687*10/D#` | 5 | 4 | E, D |
| `=E#*7*10/D#` | 5 | 5 | E, D |
| `=E#*9*10/D#` | 5 | 5 | E, D |
| `=E#*7.86*10/D#` | 4 | 0 | E, D |
| `=E#*14*1000/600` | 3 | 3 | E |
| `=10.2*(1-E#%)` | 2 | 2 | E |
| `=11.23*(1-E#%)` | 2 | 2 | E |
| `=3*E#*10/D#` | 2 | 2 | E, D |
| `=3.3*(1-E#%)` | 2 | 2 | E |
| `=3.6*(1-E#%)` | 2 | 2 | E |
| `=4.1*(1-E#%)` | 2 | 2 | E |
| `=5.4*(1-E#%)` | 2 | 2 | E |
| `=5.8*(1-E#%)` | 2 | 2 | E |
| `=7.1*(1-E#%)` | 2 | 2 | E |
| `=7.7*(1-E#%)` | 2 | 2 | E |
| `=2.7*(1-E#%)` | 1 | 1 | E |
| `=6.86*10*E#/D#` | 1 | 1 | E, D |
| `=E#*1*10/D#` | 1 | 1 | E, D |
| **Total** | **705** | **649** | |

### Findings and disposition

1. **Direct target dependency:** 263 workbook N-content formulas use `T/U`; 258 are in the candidate dataset. In those rows the U cell is not itself a formula cell, but T is the capacity target. The formulas therefore use the response value directly, divided by recorded amine efficiency. Candidate direct-reference rows are 31–153, 272–288, 351, 365, 368, 400–407, 411, 427–429, 437–440, 448, 482–530, 546–566, 783, 785, 1022–1043, and 1045–1048.
2. **Transitive target dependency:** the 20 formulas normalized as `=F#*E#/E#` are cross-row formulas, not self-references. Rows 342–350 chain through adjacent N-content cells to row 351's `=T351/U351`, adding nine candidate capacity-dependent values. Rows 354–364 chain back to numeric F353 and do not have a target dependency in the workbook formula graph.
3. **Other formula families:** the remaining formulas use combinations of organic content E, MW/Mn D, N content F, and varying literal constants/percent expressions. Their formulas can be read, but the project does not establish the chemical assumptions, input basis, or unit derivation for each pattern.
4. **No kinetic formulas found in N content:** the N-content formula references identified above do not directly reference `t_half`, `t_90`, desorption temperature, stability fields, or heat of adsorption. This does not resolve the direct capacity leakage through T/U.
5. **No circular N-content formula detected:** the adjacent-F formulas form forward chains, not same-cell self-references. The 9-row chain ending at row 351 is target-dependent; the second chain is seeded by F353.
6. **Units:** the workbook header labels N content as mmol/g. Some formula families combine organic percentage, MW/Mn, and differing constants; others use the target/efficiency ratio. The header alone does not establish that the original measurements and assumptions are comparable or scientifically correct.

**Record classification:** all 649 formula-derived candidate N-content feature records are marked `Unresolved` in the record-level feature register. Of these, 267 are explicitly marked capacity-dependent and excluded as predictors. The remaining 382 remain unresolved because their calculation basis/source cannot be verified from project evidence. Non-formula N-content records are not certified by that status; source provenance still requires review.

## Other formula-derived feature fields

| Field | Workbook formula evidence | Audit finding |
|---|---|---|
| `mw` | 20 formulas in two patterns: 14 cells use `=600/1.3` (all 14 in candidate rows); six use `=537+((537/489)*Krow*73.12)` (none in candidate rows). | The field header combines molecular weight and number-average molecular weight. The constant quotient's chemical meaning and the K-based formula's basis are not documented by a primary source. The formula-derived candidate records remain unresolved; do not equate MW with Mn. |
| `add2_ratio` | 92 formulas, 32 patterns; mostly literal ratios, percentage ratios, and four formulas referencing E (organic content). | Arithmetic can be transcribed, but neither a consistent mass nor molar basis is documented. Formula-derived records remain unresolved; do not compare these ratios physically as-is. |
| `add3_ratio` | Nine formulas, six patterns; literal/percentage ratios, including `=0/1`. | The formula strings do not establish the ratio basis or source interpretation. Formula-derived records remain unresolved. |
| `oh_to_n` | 77 formulas, 12 patterns; 70 are in candidate rows. Patterns use F (N content), with D/E/I and constants in several formulas. | No direct/transitive capacity reference was found in the candidate OH:N formula dependency graph, but its definition, stoichiometric basis, and source derivation are not established. Formula-derived records remain unresolved. |
| `pore_diam` | Four formulas in one normalized pattern, `=(M#*4*1000)/L#`, referencing pore volume M and BET area L. | Rows 1190–1192 reference BET in the next row (`L1191`, `L1192`, `L1193`); row 1193 references `L1193`. The cached values are all 55.555... and those adjacent BET values are 198, but the row-offset pattern remains a provenance concern. The formula's physical assumptions are not documented. All four candidate formula-derived records remain unresolved. |
| `amine_eff` (excluded field) | 379 workbook formulas; 300 candidate rows are formula-derived. The main pattern is `=T#/F#` (368 cells overall, 290 candidate), with `=1.81/F#` (10 overall, nine candidate) and `=T#/17.11` (one candidate). | It directly uses capacity in 291 candidate formulas and is an outcome-derived field. Exclude it from predictors regardless of any arithmetic correctness. |

`organic_pct` contains no workbook formulas. All formula-derived feature records described above are now marked `Unresolved` in the existing record-level feature register; formula expressions, formula counts, row identifiers, and availability flags were preserved.

## Feature-by-feature scientific and statistical assessment

### Material descriptors, loading, and ratios

| Feature | Meaning/unit in workbook | Candidate-set evidence | Audit recommendation |
|---|---|---|---|
| `support` | Porous support label; unitless categorical. | 31 labels. Eighteen occur in one DOI only; seven have five or fewer records. Labels such as SBA-15 occur across many DOIs, while rare labels can function as publication/material identifiers. | Conditional material descriptor, not a stand-alone generalizable core input. Preserve labels; do not merge without documented chemistry. Report unseen/sparse categories under DOI-grouped evaluation. |
| `amine1` | Primary amine/additive label; unitless categorical. | 30 labels; BPEI 616 records/30 DOI groups and TEPA 245/18. Twenty-one labels occur in one DOI only; 16 have five or fewer records. | Conditional material descriptor. Category identity is chemically relevant but strongly publication-specific for many labels. Do not infer chemical equivalence or merge labels without evidence. |
| `additive2` | Second amine/additive label; unitless categorical. | 22 labels; source-coded `0` occurs 1,053 times across 49 DOI groups. Eighteen non-zero/category labels are confined to one DOI; 16 categories have five or fewer records. | Exclude from core; `0` denotes no additive rather than a chemical identity. Sparse non-zero labels can identify one paper. Descriptive/sensitivity use only unless category evidence improves. |
| `additive3` | Third additive label; unitless categorical. | Two categories: `0` in 1,233 records/50 DOI groups and CTAC in eight records/one DOI group. | Exclude from core due to extreme sparsity and one-publication support for the non-zero class. |
| `organic_pct` | Organic content on the stated adsorbent basis; %. | No formula cells and no missing candidate values; range 2.7–135%. Rows 431/442 are 135% and row 971 is 133%. | Conditional only. Available project evidence does not establish the basis for the three >100% records or confirm source conventions. Retain them unchanged and flag for source verification/sensitivity; do not delete or correct. |
| `n_content` | Nitrogen content; mmol/g in header. | 649 formula-derived candidate values; 267 directly/transitively use capacity, and the other 382 formula-derived values have unverified calculation basis. | Exclude from the core predictor set as currently constructed. Formula-derived feature records are unresolved. Reconsider only after source-level verification and removal of target-dependent records; non-formula values are not automatically verified. |
| `mw` | Header says “MW or Mn”; g/mol. | Candidate range 60.1–36,000; 14 formula-derived candidate values use `=600/1.3`. No missing candidate cells. | Hold from core until the per-record definition (MW vs Mn), unit basis, and formula provenance are established. Do not treat MW and Mn as interchangeable. |
| `add2_ratio` | Second additive to primary amine; “as recorded.” | Range 0–6; 92 formula-derived candidate values; no missing values. Formula patterns mix literal values, percentage expressions, and E references. | Exclude from core until mass/molar basis and source definitions are established. |
| `add3_ratio` | Third additive to primary amine; “as recorded.” | Range 0–0.4379; nine formula-derived candidate values; no missing values. | Exclude from core until basis and source definitions are established. |
| `oh_to_n` | OH:N ratio; unitless ratio. | Range 0–10; 70 formula-derived candidate values; formula families use N content and other composition fields. | Exclude from core until the definition, stoichiometry, and formula provenance are verified. No direct target formula reference was detected, but that does not validate the formula. |

### Material properties and operating conditions

| Feature | Workbook unit; candidate range | Missing/formula status | Comparability and disposition |
|---|---|---|---|
| `bet` | m²/g; 124–3,492 | 0 missing; no formulas. | Support property and scientifically relevant candidate, but measurement/pretreatment method is not harmonized or source-verified across publications. Conditional after comparability review. |
| `pore_vol` | cm³/g; 0.26–8.41 | 0 missing; no formulas. | Support property and scientifically relevant candidate; source methods/reporting basis may vary. Conditional after comparability review. |
| `pore_diam` | nm; 1.35–67.1 | 23 missing (1.85%) across two DOI groups; four formula-derived records. | Conditional/hold formula-derived records unresolved due row-offset references and missing geometric/source basis. Do not treat all values as equally measured. |
| `temp_c` | °C; −30–200.0099 | 0 missing; no formulas. | Operating condition, not a material property. Candidate only for explicitly bounded experimental domains; publication protocols and target measurement definitions vary. No arbitrary validity cutoffs applied. |
| `co2_vol` | vol%; 0.02–100 | 0 missing; no formulas. | Feed composition candidate only. **Volume fraction is not partial pressure**; total pressure is absent, so the adsorption driving force cannot be reconstructed consistently. |
| `rh` | %; 0–100 | 0 missing; no formulas. | Potential operating input, but humidity basis and measurement protocol are not established consistently by the available source files. Conditional. |

### Experimental protocol fields

| Feature | Unit and missingness | Recommendation |
|---|---|---|
| `flow` | mL/min; 177/1,241 missing (14.26%) in seven DOI groups; observed 20–300. | Exclude from the core material-property model. It is a test protocol variable with publication-clustered missingness and may proxy study procedure. Retain only for a prespecified sensitivity analysis. |
| `ads_time` | min; 13/1,241 missing (1.05%) in one DOI group; observed 16–1,440. | Exclude from the core material-property model. A finite exposure time is not evidence that the recorded target is an equilibrium capacity. Retain only for protocol sensitivity analysis. |

## Categorical frequencies and sparsity

Counts below are from the 1,241 candidate rows and DOI groups. “Rare” is descriptive only: categories with five or fewer records are listed as sparse; this is not a deletion or validity threshold. A category restricted to one DOI may act as a publication proxy, but the table alone does not prove that it does.

### `support`

| Label | Records | DOI groups |
|---|---:|---:|
| SBA-15 | 403 | 17 |
| MPS | 126 | 5 |
| MCF | 111 | 6 |
| MCM-41 | 78 | 5 |
| BHMS | 58 | 3 |
| MPC | 56 | 2 |
| Mesoporous γ-Al2O3 | 51 | 4 |
| MCM-48 | 45 | 2 |
| MMSN | 32 | 1 |
| MIL-101(Cr) | 27 | 2 |
| THMS | 27 | 1 |
| MMON | 25 | 1 |
| FAU | 22 | 1 |
| NPREHP20 | 22 | 2 |
| AC | 22 | 2 |
| CA | 22 | 1 |
| CNS | 21 | 1 |
| R-CFA-SBA-15 | 16 | 1 |
| MF | 15 | 1 |
| PREHPD450 | 12 | 1 |
| ZN | 11 | 1 |
| NPREXAD4 | 10 | 2 |
| W-CFA-SBA-15 | 7 | 1 |
| MCM-36 | 6 | 1 |
| PREHP2MG | 5 | 2 |
| FS | 4 | 1 |
| SA | 3 | 1 |
| NPRED4020 | 1 | 1 |
| NS | 1 | 1 |
| PREDA201 | 1 | 1 |
| PREXAD7 | 1 | 1 |

### `amine1`

| Label | Records | DOI groups |
|---|---:|---:|
| BPEI | 616 | 30 |
| TEPA | 245 | 18 |
| DETA | 93 | 4 |
| LPPI | 53 | 1 |
| PEHA | 41 | 2 |
| TETA | 28 | 4 |
| PGA | 27 | 1 |
| LPEI | 26 | 3 |
| PAA | 24 | 2 |
| PPG | 11 | 1 |
| GPAA | 11 | 1 |
| AM-TEPA | 7 | 1 |
| PI-Den | 6 | 1 |
| EI-Den | 6 | 1 |
| Ph-3-ED | 5 | 1 |
| DEA | 4 | 4 |
| EDA | 4 | 2 |
| TPTA | 4 | 1 |
| Ph-6-PD | 4 | 1 |
| Ph-6-ED | 4 | 1 |
| Ph-3-PD | 4 | 1 |
| AN-TEPA | 4 | 1 |
| PZ | 3 | 1 |
| EB-TEPA | 3 | 1 |
| Spermine | 2 | 1 |
| Spermidine | 2 | 1 |
| TREN | 1 | 1 |
| PEG200 | 1 | 1 |
| MEA | 1 | 1 |
| CTMA+ | 1 | 1 |

### `additive2`

| Label | Records | DOI groups |
|---|---:|---:|
| 0 (source-coded none) | 1,053 | 49 |
| DEA | 88 | 5 |
| CTAC | 28 | 1 |
| PEG200 | 22 | 2 |
| BTES | 16 | 1 |
| CTMA+ | 13 | 1 |
| CTAB | 4 | 2 |
| PEG1000 | 3 | 1 |
| TEOT | 1 | 1 |
| TDE | 1 | 1 |
| TBD | 1 | 1 |
| Span80 | 1 | 1 |
| SDS | 1 | 1 |
| PET | 1 | 1 |
| PC | 1 | 1 |
| P123 | 1 | 1 |
| HEDS | 1 | 1 |
| DTDP | 1 | 1 |
| DPPD | 1 | 1 |
| DBPD | 1 | 1 |
| BHT | 1 | 1 |
| APTES | 1 | 1 |

### `additive3`

| Label | Records | DOI groups |
|---|---:|---:|
| 0 (source-coded none) | 1,233 | 50 |
| CTAC | 8 | 1 |

## Organic-content anomalies

The workbook header says organic content is on an adsorbent basis, but the source-specific mass basis is not established by the available records. The three values above 100% are:

| Excel row | Value | DOI |
|---:|---:|---|
| 431 | 135% | `10.1016/j.fuel.2013.12.018` |
| 442 | 135% | `10.1016/j.fuel.2013.12.018` |
| 971 | 133% | `10.1021/acsami.3c17126` |

They are retained, not corrected, and not declared invalid solely because they exceed 100%. The original-source basis is unresolved; retain the sensitivity analysis specified in the prior plan.

## Leakage and exclusion decisions

- **Target only:** `capacity`; never a predictor.
- **Direct target-derived:** `amine_eff`; formula patterns include `T/F` and `T/17.11`. Exclude regardless of availability.
- **Post-capacity/kinetic/stability outcomes:** `t_half`, `t_90`, `des_temp`, `wt_loss`, `cap_loss`, `cycle_n`, `heat_ads`; exclude from initial-capacity prediction.
- **Identifiers/grouping:** `doi` and `publication_group_for_split` are grouping/provenance only; `source_excel_row` is audit-only. Never pass them as predictors.
- **Audit metadata:** `repeat_group_id`, `repeat_class`, original/source-raw columns, formula text, flags, and eligibility status are not physical predictors.
- **N content:** exclude the 267 directly/transitively capacity-dependent formula values. Do not allow formula text or cached values to make them appear independent of capacity.

## Core candidates, conditional features, and exclusions

**No core feature is approved without qualification.** For a future, explicitly approved and source-audited cohort, consider material/operating descriptors only after their source conventions are shown sufficiently comparable:

- **Potential conditional core:** `support`, `amine1`, `bet`, `pore_vol`, `temp_c`, `co2_vol`, and `rh`. Category identity risks and study-level measurement differences must be reported; `co2_vol` cannot stand in for partial pressure.
- **Conditional after source/basis verification:** `organic_pct` and `pore_diam`.
- **Exclude from core now:** `n_content`, `mw`, `add2_ratio`, `add3_ratio`, `oh_to_n`, `additive2`, `additive3`, and `amine_ratio_raw`, pending the specific formula, basis, source, sparsity, or coercion issues above.
- **Protocol sensitivity only:** `flow` and `ads_time`.
- **Never predictors:** DOI and identifiers, `capacity` (target only), and all post-capacity outcomes listed above.

Do not merge category labels or infer a unit/basis to make a field usable. DOI-grouped validation is necessary but does not remove shared-material or cross-publication dependence.

## Questions requiring primary-source evidence

1. For each of the 39 N-content formula patterns, what exact original measurement, unit, chemical stoichiometry, molecular basis, and conversion support the constants and referenced cells? In particular, can the 267 capacity-dependent records be replaced by independently source-reported values?
2. What is the documented basis for the 20 adjacent-row N-content formulas in rows 342–350 and 354–364, and why do some chain from an adjacent row?
3. What do the three organic-content values above 100% represent on a source-confirmed adsorbent/mass basis?
4. For each MW/Mn value, which quantity is reported? What supports the formula `600/1.3` and the six K-based formulas outside the candidate population?
5. Are additive ratios mass-based, molar, or another basis, and what are the exact numerator/denominator definitions?
6. What is the precise OH:N definition, stoichiometry, and derivation for each formula pattern?
7. For pore diameter, what physical model and units support `4*Vp*1000/BET`, and are the next-row BET references at rows 1190–1192 intentional?
8. Which primary-paper methods and conditions support comparability of BET area, pore volume/diameter, humidity, temperature, flow, and finite-time capacity across DOI groups?
9. Which support/amine/additive labels correspond to chemically comparable materials, and what evidence supports any category harmonization?

## Limitations and completion

This audit uses only the active root's files. It does not claim primary-paper verification where articles/supplements are absent. Workbook formula expressions and caches establish stored calculations and dependencies only. The 85 unresolved target-formula records remain excluded; rows 417–423 remain excluded.

The new summary is `results\feature_audit_summary.csv`. The existing feature register's formula/status decisions are corrected at the text-field level only; no feature value, formula expression, raw workbook cell, cleaned dataset, or modeling dataset was changed.

**Stop condition:** feature eligibility is audited and questionable features remain unapproved pending human review and primary-source evidence. No training, splitting, or model-performance calculation was performed.
