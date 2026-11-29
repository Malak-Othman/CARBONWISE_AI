# Final Validation Report

## Audited acquisition records

Populated template rows: 16.

Record count:
- Capture technology: 1
- Flue-gas/laboratory condition: 1
- Operating conditions: 5
- Process configuration: 1
- Sorbent properties: 5
- Energy/emissions: 3

All 16 were checked against the downloaded Gibson 2015 manuscript or source metadata. No invented row was found.

## Transcription corrections

- Removed the inferred `1 bar` total-pressure value from the flue-gas template. The source is explicit about 0.1 bar CO2 and 0.9 bar He but the template must not infer a total-pressure result.
- Preserved 0.1 bar as CO2 partial pressure.
- Preserved 75 C and dry-gas TGA context.
- Preserved TETA50 second-run 1.33 mmol/g separately from the 1.67 mmol/g first/series value.
- Preserved the 1.22 mmol/g PEI600 value as cyclic TGA uptake, not working capacity.
- Preserved heat of adsorption as adsorption heat, not regeneration duty.

No duplicate or conflicting record required deletion. No unavailable value was guessed.

## Source status

- Gibson 2015: primary PDF downloaded and text-inspected.
- IEA: sector metadata accessed, no exact composition extracted.
- Scholes 2014: DOI/metadata/repository accessed, full numerical composition not verified.
- Miao 2023: no exact table/page source data extracted.

## Import validation

The acquisition endpoint is `POST /api/process/projects/{project_id}/acquisition/import`.

Tests confirm:
- Exact template-header validation.
- Malformed CSV rejection.
- Economic rows return validated-row count zero imports and an explicit unavailable reason.
- Sorbent rows create literature-reference records on a disposable SQLite project.
- Imported records start unverified.
- Malformed JSON fields are rejected.
- Owner-scoped project and literature-case patterns are preserved.

No real user data or PostgreSQL production records were changed.

## Scientific-boundary checks

- Energy and equipment calculations remain blocked.
- Capture optimization returns blocked and no bounds/constraints.
- Economics requires explicit complete monetary provenance.
- Carbon accounting separates entering/captured/residual/stored/recovered/indirect/net-avoided terms and rejects overlapping allocations.
- Pilot Plant remains a non-operational limitation.
- ML remains explicitly not approved.

## Final automated validation

- Full SQLite backend suite: 56 passed.
- PostgreSQL integration suite: 6 passed.
- Frontend tests: 11 passed.
- Production frontend build: passed.
- Focused acquisition/process/migration suite: 22 passed.
- All acquisition CSV headers, 16 populated rows, and JSON metadata validated.
- Alembic current: `20261125_05 (head)`.
- Alembic check: no schema drift.
- Backend `/health`: `{"status":"ok"}`.
- Frontend HTTP: 200.
- Protected raw/cleaned/modeling SHA-256 hashes matched.

Browser automation: unavailable; no browser workflow is claimed passed.
