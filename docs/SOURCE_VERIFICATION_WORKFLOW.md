# Source Verification Workflow

## Status vocabulary

Supported verification statuses are `verified`, `partially_verified`, `unverified`, `missing`, `user_supplied`, `scenario_assumption`, and `not_applicable`. Supported data classifications are `experimental_data`, `literature_data`, `user_input`, `engineering_estimate`, `engineering_assumption`, and `model_prediction`. Classification is not a verification status.

## Entering literature evidence

New literature reference cases start `unverified`. A parameter record can retain:

- reported value text and original unit;
- the source from which the original unit was obtained;
- parameter name, definition, and basis;
- DOI and/or source URL and full citation;
- page, table, or figure locator;
- experimental conditions;
- applicability, uncertainty, and limitations.

Blank values and source details remain unavailable. A missing original unit is never inferred. The Process Designer reports incomplete metadata.

## Reviewer workflow

Only an account explicitly assigned the scientific reviewer flag can change an individual parameter status. New records cannot be created as verified. The reviewer must:

1. Open the recorded DOI/URL or otherwise consult the original source.
2. Compare the parameter definition, value, unit, basis, and experimental conditions with the source location.
3. Record the actual page/table/figure evidence and a reviewer note.
4. Submit a status change. The API requires DOI/URL, citation, and a source location for `partially_verified`; `verified` also requires the parameter definition, basis, and recorded experimental conditions.

The API records the reviewer identity and timestamp. Evidence-field completeness is a workflow gate, not independent proof that the source was accessed or interpreted correctly. Reviewer judgement and institutional review remain necessary. The interface does not retrieve metadata or mark records verified automatically.

## Audit and limitations

Verification status is tracked per parameter; the case-level status reflects those parameter decisions. Scenario snapshots retain the case metadata and status at save time. This work does not change Phase 3 readiness, verify any research-workbook records, or create a scientific benchmark/reference case.
