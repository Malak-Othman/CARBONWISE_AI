# Phase 3 - Task 4 Final Verification

**Project root:** `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI`  
**Verification date:** 2026-11-25

## Deliverables

The following files were created or updated:

- `docs/PHASE_3_PRIMARY_SOURCE_VERIFICATION_REPORT.md`
- `results/primary_source_verification.csv`
- `results/modeling_cohort_registry.csv`
- `results/record_level_cohort_assignment.csv`
- `docs/REFERENCES.md` (append-only Task 4 source-screening notes)
- `docs/PHASE_3_TASK4_FINAL_VERIFICATION.md`

All files were readable after creation.

## Independent validation results

| Check | Result |
|---|---|
| Current candidate dataset | 1,241 records; 50 DOI groups; 1,241 unique `source_excel_row` values |
| Existing DOI summary | 50 groups; `record_count` sums to 1,241 |
| Primary-source verification CSV | 50 DOI rows; status counts: 0 Verified, 0 Partially Verified, 48 Unverified, 2 Inaccessible, 0 Mismatch |
| Matched source values | 0 records matched to an exact primary-source value/location |
| Record-level assignment | 1,241 rows; 1,241 unique source rows; all explicitly `Unverified`; no duplicates or omissions found |
| Cohort registry | 1 descriptive-only row; 1,241 records and 50 DOI groups; supervised-regression eligibility is `No` |
| Cohort/assignment reconciliation | All 1,241 assignments reconcile to `UNCLASSIFIED_DESCRIPTIVE`; no supervised cohort is approved |
| Formula-source verification | 85 rows; all remain `Unresolved` |
| Excel rows 417-423 | All remain excluded and classified `TARGET_DERIVED_FROM_TEMPERATURE_COLUMN` |

The 2 Inaccessible DOI groups include one group whose repository abstract was accessible but whose linked article manuscript could not be retrieved, and one dataset DOI string that returned 404 from DOI.org, Crossref, and OpenAlex. No replacement DOI was inferred. The 48 Unverified groups have bibliographic metadata only; metadata, titles, and open-access labels were not treated as source verification.

## Protected-file integrity

SHA-256 values match the recorded pre-task baselines:

| File | SHA-256 | Result |
|---|---|---|
| `data/raw/dataset.xlsx` | `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce` | Unchanged |
| `data/processed/cleaned_dataset.csv` | `b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b` | Unchanged |
| `data/processed/modeling_dataset.csv` | `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b` | Unchanged |
| `docs/SOURCE_VERIFICATION_RECORDS.csv` | `0e44b8a96bda8ae18a5d27c6ba8ae00fe626c33125d29b174d3004cd7c17bb94` | Unchanged |

No raw, cleaned, or modeling data values or formulas were changed. The 85 unresolved formula records were not reassigned, and rows 417-423 were not restored.

## Scope and limitations

The 50 DOI groups were screened for bibliographic identity. Primary publisher content was blocked or did not return paper text in the tested interfaces. One institutional repository abstract exposed limited method/condition information, but its linked accepted manuscript was inaccessible. No original table, figure, equation, page, or supplementary-data location was verified for any dataset record. Consequently, source-to-record discrepancies could not generally be assessed; the CSV marks them as not assessable rather than implying agreement.

No model training, train/test splitting, tuning, or performance-metric calculation was performed. No cohort is approved for supervised regression.

## Final decision

**NOT APPROVED FOR SUPERVISED MODELING.**

All 1,241 candidate records remain in a descriptive-only accounting group with unresolved source traceability and target definition. Human review and accessible primary-source evidence are required before any record or cohort can be reconsidered.
