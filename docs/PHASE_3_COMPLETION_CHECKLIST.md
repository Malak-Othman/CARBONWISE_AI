# Phase 3 Completion Checklist

**Project:** CARBONWISE AI  
**Decision:** Predictive modeling is not approved pending primary-source verification and target definition.  
**Review scope:** Phase 3 documentation and read-only integrity checks; no training, data split, tuning, metrics, or dataset changes.

## Task-by-task status

| Task | Status | Deliverables/evidence | Remaining condition |
|---|---|---|---|
| Task 1 - ML readiness and proposed protocol | Complete as planning documentation | `docs/PHASE_3_ML_READINESS_REPORT.md`; validation, missing-data, baseline, metrics, sensitivity, and applicability-domain plans | Plans do not constitute scientific approval or authorize modeling. |
| Task 2 - Feature audit | Complete as an audit; features not approved for modeling | `docs/PHASE_3_FEATURE_AUDIT_REPORT.md`; `docs/ML_FEATURE_ELIGIBILITY.csv`; `results/feature_audit_summary.csv` | Resolve source definitions and the contradictory `n_content` row flags. No core feature is approved. |
| Task 3 - Target comparability | Complete as an audit; target remains unresolved | `docs/PHASE_3_TARGET_COMPARABILITY_REPORT.md`; `docs/PHASE_3_TASK3_FINAL_VERIFICATION.md`; `results/target_comparability_summary.csv` | All 1,241 records across 50 DOI groups remain Unknown for target definition. |
| Task 4 - Primary-source verification and cohort approval | Complete as an evidence-limited audit; no cohort approved | `docs/PHASE_3_PRIMARY_SOURCE_VERIFICATION_REPORT.md`; `docs/PHASE_3_TASK4_FINAL_VERIFICATION.md`; `results/primary_source_verification.csv`; `results/modeling_cohort_registry.csv`; `results/record_level_cohort_assignment.csv` | 0 Verified, 48 Unverified, 2 Inaccessible DOI groups; no record-level source matches and no supervised cohort. |
| Task 5 - Final ML readiness decision | Complete | `docs/PHASE_3_FINAL_ML_READINESS_DECISION.md`; `results/final_feature_eligibility.csv`; this checklist | Decision is Not Approved for Predictive Modeling. Human review and evidence closure are required before modeling. |

## Scientific blockers

- The workbook's `CO2 Capacity (mmol/g)` label does not establish a common operational target, original source units, reporting basis, or endpoint.
- Equilibrium, finite-time, saturation, working, and dynamic/breakthrough status are not established for any DOI group. Adsorption time alone does not establish equilibrium.
- No source-verified value can be traced to an exact paper table, figure, equation, page, or official supplement. DOI metadata or abstract access is not sufficient.
- Measurement methods and reporting bases are not shown to be comparable across papers. Total pressure is absent, so CO2 volume fraction cannot be treated as partial pressure.
- No source-verified supervised subset or scientifically defensible cohort is established.
- All 649 formula-derived `n_content` records remain unresolved; 267 are reported to depend on target-related capacity fields. The row-level eligibility register additionally marks 382 unresolved formulas as capacity-dependent, contradicting the feature audit's dependency counts. Reconcile this with human review; do not use `n_content` as a predictor meanwhile.
- Task 4 has an abstract-status wording ambiguity for one DOI: the report describes limited partial evidence, whereas the structured CSV/final verification classify it as Inaccessible. Preserve both records as written pending review; do not upgrade a source status.
- Rows 431, 442, and 971 have `organic_pct` values above 100%; retain unchanged until the original reporting basis is established.

## Conditions required before Phase 4 predictive modeling

1. Review and approve the Task 5 non-approval decision; keep the project explicitly blocked until the conditions below are satisfied.
2. Obtain accessible original papers and official supplements for candidate records. Record source access separately from scientific verification.
3. Match each proposed training record and target value to an exact primary-source location, original value and unit, material identity, and reporting basis.
4. Establish endpoint/measurement method, equilibrium criterion where applicable, gas and operating conditions, and a defensible target definition.
5. Demonstrate scientific comparability and approve explicit inclusion/exclusion rules for a source-traceable cohort. Do not select a cohort to increase sample size.
6. Resolve feature definitions, units, measurement bases, missingness strategy, and material-label equivalence. Keep target-derived and post-outcome fields excluded.
7. Conduct a human-reviewed, row-level reconciliation of the `n_content` formulas and the contradictory flags in the existing eligibility register. Do not overwrite prior audit evidence silently.
8. Approve an admissible feature set and preprocessing plan. DOI/publication identifiers remain grouping metadata, never predictors.
9. Before any eventual experiment, approve grouped validation design, fold-local preprocessing, nested grouped CV if tuning or feature selection is used, and a final held-out DOI set independent of model development. Check group/material/domain imbalance and applicability domain.
10. Reconfirm protected dataset hashes and formula exclusions before any separately approved data or modeling work.

## Explicit hold

Until the above approval gate is completed, do not train models, create data splits, tune hyperparameters, select features using model performance, calculate predictive performance metrics, generate model artifacts, change dataset values, or begin Task 6/Phase 4 modeling. The 85 unresolved formula-derived target records remain unresolved, and Excel rows 417-423 remain excluded.

Phase 3 may be closed administratively only with this non-approval and the unresolved evidence gaps retained in the project record. Administrative closure does not mean that target, feature, cohort, or predictive-model readiness has been achieved.
