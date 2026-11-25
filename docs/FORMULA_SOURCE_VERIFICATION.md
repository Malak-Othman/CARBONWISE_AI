# Target-Formula Source-Verification Follow-up

Audit date: 2026-11-25

## Scope

This follow-up examined the 85 formula records that were not already marked for temperature-derived exclusion:

* 77 records previously marked `PLAUSIBLE_PENDING_SOURCE_VERIFICATION`
* 8 records previously marked `REVIEW_REQUIRED_KEPT_PROVISIONAL`

Rows 417-423 (`=S417/44` through `=S423/44`) remain excluded and unchanged.

## Evidence obtained

The Wang et al. public archive was downloaded from the verified Figshare DOI
`10.6084/m9.figshare.28761062.v1`. The archive MD5 matched `582b774b6c8b0648e88b00c29b56bcb2`.
The archive contains the compiled workbook and code but no original source-paper supplemental datasets.

Crossref and OpenAlex metadata identified the affected source publications and source identity. The full texts
and any supplements needed for row-level matching were not accessible through the available web interfaces.
Several Elsevier and OUP/ACS publisher endpoints blocked or redirected without returning article tables.

## Decision rule

A formula's cached value was checked against its formula, and that calculation was recorded. It was not treated
as source evidence. A record is `Verified` only when:

1. the original reported value and unit are identified,
2. the conversion equation is documented in or supported by the source, and
3. the workbook's resulting value is matched to that source evidence.

Because those conditions were not met for any of the 85 records, all are marked `Unresolved`.

## Record-level output

The complete table is [SOURCE_VERIFICATION_RECORDS.csv](SOURCE_VERIFICATION_RECORDS.csv).

The table includes, for every affected Excel row:

* record identifier
* workbook formula
* candidate/known source-reported value
* candidate/known original unit
* conversion equation
* converted value
* DOI reference
* source location status
* verification status
* notes

## Source groups

| DOI | Affected formulas | Result |
|---|---:|---|
| `10.1016/j.apenergy.2014.09.057` | 23 | Unresolved |
| `10.1021/am400661b` | 2 | Unresolved |
| `10.1021/acs.chemmater.9b01474` | 5 | Unresolved |
| `10.1246/bcsj.20160286` | 7 | Unresolved |
| `10.1016/j.seppur.2023.124580` | 48 | Unresolved |

The 3 neighbour-outlier records at rows 173, 953 and 957 remain unresolved and must not be silently corrected.

## Integrity constraints

The original workbook was not modified. The model table and existing artifacts were not changed. Rows 417-423
remain excluded. No model, feature set or report result was regenerated in this follow-up.
