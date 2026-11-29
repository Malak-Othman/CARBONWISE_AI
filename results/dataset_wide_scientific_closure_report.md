# Dataset-wide DOI evidence triage and scientific closure

## Scope and current decision

This assessment covers the current protected `modeling_dataset.csv` and its 50 DOI groups. It excludes Gibson DOI `10.1016/j.micromeso.2015.01.044` from the 49-group triage, does not reopen its audit, and does not change its existing administrative closure.

The modeling dataset contains **1,241 records across 50 DOI groups**. Gibson accounts for 13 records; the remaining assessment covers **1,228 records across 49 DOI groups**. The DOI-by-DOI counts and statuses are in [dataset_wide_doi_evidence_triage.csv](./dataset_wide_doi_evidence_triage.csv); the missing-source and field evidence actions are itemized in [dataset_wide_missing_evidence.csv](./dataset_wide_missing_evidence.csv).

**No scientifically defensible supervised ML cohort can currently be defined from the non-Gibson records.** The current cohort registry assigns all 1,241 records to `UNCLASSIFIED_DESCRIPTIVE`; no non-Gibson record has a primary-source value match in the existing verification registry. All 1,228 non-Gibson records may remain in the protected dataset for traceability and descriptive accounting, but are **not eligible for supervised training pending primary-source reconciliation, target comparability, and feature approval**. This is an evidence disposition, not a deletion or dataset exclusion.

## Gibson administrative status (separate)

Gibson's final disposition and closure report already record its administrative audit closure, with unresolved scientific limitations and all 13 records excluded from modeling pending evidence. It is not included in the triage counts below. Its existing files and DOI rows were left untouched.

## DOI-group evidence counts

| Existing-evidence category | DOI groups | Records | Basis |
|---|---:|---:|---|
| Locally available and inspectable primary source | 0 | 0 | No non-Gibson paper manuscript/PDF or source-specific SI is present in `external-data/`. |
| Available but not yet inspected | 0 | 0 | No non-Gibson primary full text was established as accessible but pending inspection. Metadata alone is not evidence of full-text availability. |
| Inaccessible | 2 | 52 | One DOI's resolver/Crossref/OpenAlex lookups returned 404; one DOI's existing source log records blocked HTTP access to publisher/full text. Neither source was inspected. |
| Not located | 47 | 1,176 | The primary-source registry records bibliographic metadata only; full text, official SI, and source data locations were not inspected or established. |

The existing primary-source registry separately labels **48 groups `Unverified` and one `Inaccessible`**. One of the 48 `Unverified` groups has a blocked full-text attempt in the source access log; the availability categories above preserve that retrieval detail rather than treating metadata access as source verification. No source-to-record capacity matches are recorded for any of the 49 groups. All 49 DOI groups have `Unknown` target comparability in the current summary.

The exact inaccessible DOI groups are `10.1021/acsenviro-u.3c00010` (resolver and metadata lookup 404) and `10.1002/advs.202207253` (landing/search metadata only; HTTP access blocked). The other 47 groups are enumerated as `not located` in the triage CSV. No new literature search or external retrieval was performed for this assessment.

The triage `unresolved_issue_count` is the number of specific missing-evidence rows for that DOI in the companion register: 11 common source-evidence items per DOI, plus one explicit feature-data issue for each of five affected DOI groups. This yields 544 missing-evidence rows total.

## Existing source files and prior evidence reviewed

- `data/raw/dataset.xlsx` is the local raw workbook; `data/processed/modeling_dataset.csv` is the protected 1,241-row modeling population.
- `external-data/SOURCE_ACCESS_LOG.csv` records the source access attempts and their outcomes.
- `external-data/wang-2025/dataset-and-code.zip` is a locally available compiled-dataset/code supplement, not the primary source papers for the DOI rows. Its README describes the dataset and code; its `papers.xlsx` is an abstract/title/keyword/label listing, not a collection of the DOI-specific source papers. The existing source log and formula-source follow-up explicitly state that original source-paper supplements were not obtained.
- `external-data/gibson-2015/` contains the already-audited Gibson manuscript and PDF; it is outside this triage.
- No other non-Gibson primary research-article full texts or DOI-group-specific source-value supplements are present in the inspected `external-data/` inventory.
- Existing project evidence reviewed includes `primary_source_verification.csv`, `target_comparability_summary.csv`, `record_level_cohort_assignment.csv`, `modeling_cohort_registry.csv`, `final_feature_eligibility.csv`, `feature_audit_summary.csv`, `cohort_reconciliation.csv`, the phase-5 exploratory manifest, the data dictionary, the source verification log, and the formula/source verification records and reports.

The existing [formula source-verification follow-up](../docs/FORMULA_SOURCE_VERIFICATION.md) reports 85 formula-derived target records still unresolved after formula checks; formula/value arithmetic is not source verification. The follow-up says the needed original source tables/supplements were not accessible. These formula-derived target records are not added to the current modeling population by this triage.

## Capacity target and cross-study comparability

The shared workbook label `CO2 Capacity (mmol/g)` does not establish a common scientific target. For every non-Gibson DOI, the existing registry lacks the source table/figure/page, source-reported value/unit, capacity denominator, measurement method, adsorption endpoint, equilibrium criterion, and record-level mapping. Accordingly:

- **49/49 non-Gibson DOI groups are `Unknown` for target comparability.**
- A value match is not established for any group; even if a future match is found, that alone will not establish comparability.
- Do not pool records as equilibrium capacity, finite-time capacity, working capacity, or maximum capacity until the original source defines the endpoint and reporting basis.
- Workbook ranges and medians are descriptive properties of the compiled field only, not evidence that the underlying targets are equivalent.

The existing record-level cohort assignment marks every row `UNCLASSIFIED_DESCRIPTIVE` and `Unverified`. Its recommendation against supervised regression remains consistent with this assessment.

## Feature eligibility and risks

The existing 33-feature register has **14 `Unresolved — Source Evidence Required`**, **2 `Approved for Conditional/Sensitivity Use`**, and **17 `Excluded`** statuses. These are existing project-wide feature decisions, not newly approved DOI-specific predictors. There are **no source-verified core predictors** for the non-Gibson records.

- `support`, `amine1`, `organic_pct`, `n_content`, `bet`, `pore_vol`, `pore_diam`, `mw`, `temp_c`, `co2_vol`, and `rh` remain unresolved as transferable, source-verified predictors. Category identity, loading basis, measurement protocols, and publication dependence need source review.
- `flow` and `ads_time` are conditional/sensitivity-only; they are not approved core predictors. Their missingness and protocol definitions require a justified, source-aware policy. Finite adsorption time does not establish equilibrium.
- `capacity` is the target, never a predictor. `amine_eff` is capacity-derived; kinetic/stability outcomes and publication/row identifiers remain excluded from a capacity predictor set.
- The feature audit identifies potential target leakage: 267 of 649 formula-derived `n_content` values depend directly/transitively on capacity (258 direct, 9 transitive); all 649 formula-derived values remain unresolved, including 382 with contradictory flags. The register excludes `n_content` as a predictor pending resolution.
- The feature register flags 23 missing candidate `pore_diam` values, formula-derived pore-diameter values (including next-row BET references at rows 1190–1192), 14 formula-derived MW/Mn candidates, 92 `add2_ratio`, 9 `add3_ratio`, and 70 `oh_to_n` formula-derived candidates, and 177/1,241 missing flow values and 13/1,241 missing adsorption-time values. It flags organic loading above 100% at rows 431, 442, and 971, and Excel-time coercion affecting raw amine-ratio rows 290 and 774. DOI-specific exceptions are itemized in the missing-evidence CSV; none were corrected here.
- The phase-5 manifest describes an exploratory, **not approved** model. DOI remains a grouping key only, not a predictor; publication-structured labels and grouped validation do not substitute for source and target validation.

The feature-register aggregates above are reported from the existing project-wide audit and are not recomputed or used to reopen Gibson's closure.

## Prioritized evidence required

1. **P1 — Retrieve primary papers and official supplements for all 49 DOI groups.** For the 47 `not located` groups, obtain the full paper and official SI/source data. For the two inaccessible groups, resolve the DOI/access failure or obtain a user-supplied permitted source copy; confirm/correct `10.1021/acsenviro-u.3c00010` before attempting further retrieval.
2. **P1 — Establish the target for each source.** Capture the exact capacity value, source unit, sample label, normalization denominator, measurement method, adsorption duration, endpoint, and explicit equilibrium evidence, with page/table/figure locations.
3. **P1 — Reconcile conditions and records.** Link each `source_excel_row` and repeat/replicate to a primary-source entry; record temperature, CO2 concentration basis/partial pressure, total pressure, carrier gas, humidity basis, and flow where reported. Do not equate volume fraction and partial pressure without total-pressure evidence.
4. **P1 — Verify material formulations.** Confirm support identity, amine/polymer identity, MW versus Mn, loading basis, and source sample codes before normalizing or pooling descriptors.
5. **P2 — Resolve the source-specific feature gaps** listed in the missing-evidence CSV, including the loading bases above 100%, Excel-time-typed ratio cells, and the pore-diameter row-reference formulas.
6. **P2 — Reconcile formula provenance and predictor leakage** using original source equations/units and workbook formula provenance; maintain exclusions for target-derived values unless resolved and independently approved.
7. **P3 — Reassess the feature set and cohort only after steps 1–6.** Define comparable source-supported endpoints first, then consider feature eligibility and grouped validation. No approval is implied by completing source retrieval alone.

## Closure conclusion

This assessment provides an auditable **evidence triage**, not scientific approval. At present, **no scientifically defensible non-Gibson ML cohort can be defined**: 49 groups lack primary-source record matches, all 49 target comparability classes are unknown, and no core predictors are source-verified. Keep all 1,228 non-Gibson records in the protected dataset for traceability, but treat them as descriptive-only and not eligible for supervised training until the evidence and governance reviews are completed.
