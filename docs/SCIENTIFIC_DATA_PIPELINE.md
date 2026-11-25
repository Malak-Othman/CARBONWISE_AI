# Scientific Data Pipeline

## Scope

The Task 4C pipeline connects a user's uploaded CSV/XLSX dataset to a repeatable, owner-scoped structural processing workflow. It is not the Phase 2 research pipeline and does not import or modify modules in `src/`, the research workbook, or cleaned/modeling research datasets.

The original upload remains byte-for-byte unchanged in private storage. A processing request verifies its stored byte length and SHA-256, parses it, and writes a separate derived JSONL copy under the private storage root's `processed` directory. Generated storage basenames are not returned by the API. Processing is immutable and numbered per dataset; creating a new mapping or parser result creates a new version.

## Explicit mappings

Each mapping names a source column by zero-based index and exact source header, plus the user's meaning label, role, expected type, data classification, optional unit and unit source, and optional source reference. The API rejects out-of-range, duplicate, or header-mismatched mappings. An unmapped column is still preserved in the derivative.

Roles distinguish material names, material properties, experiment conditions, and other metadata. Classification is one of experimental observation, literature-derived value, user input, engineering estimate, assumption, or unknown. A user mapping is not a scientific approval, verification of primary-source evidence, or Phase 3 feature approval.

## Parsing and preservation

- CSV content is parsed as UTF-8 with strict CSV syntax. Source values are retained as parsed text, including blank text and original numeric formatting.
- XLSX parsing inspects the first worksheet. Formula expressions and cached values are recorded separately; formulas are not evaluated.
- The derivative records source row numbers, source values, header/sheet information, and mapping metadata.
- A processing version records source filename/hash, project and dataset IDs, pipeline version, derivative hash, row/column counts, creation time, status, and ordered processing-step parameters/output hashes.
- If the source file is missing, its size/hash changed, parsing fails, or the derivative exceeds the processing limit, no successful version is reported.

## Structural validation

Reports include column names, data type observations, missing-value counts, duplicate-row count, inconsistent row widths, invalid values against explicitly mapped expected types, formula-cell counts, mapping details, and warnings. Type validation checks values but does not cast or rewrite them.

Processing does not impute missing data, normalize values, convert units, remove rows, resolve source conflicts, infer missing units/conditions, or certify scientific validity. Every report states that scientific status is not assessed and scientifically verified is false.

## API

- `POST /api/projects/{project_id}/datasets/{dataset_id}/processing-versions` creates a version.
- `GET /api/projects/{project_id}/datasets/{dataset_id}/processing-versions` lists versions, newest first.
- `GET /api/processed-datasets/{processed_id}` reads version metadata.
- `GET /api/processed-datasets/{processed_id}/validation-report` reads its structural report.
- `GET /api/datasets/{dataset_id}/lineage` returns source metadata and all derived versions.

Every project dataset operation verifies authenticated ownership. Inaccessible IDs return 404. Original file and local storage paths are not exposed through these responses.

## Current constraints

The first implementation processes the uploaded file during the API request; a background worker, cancellation, processing-version deletion, object storage, audit-event persistence, and advanced scientific validation are not implemented. Dataset deletion is restricted once a processed version establishes lineage. See [Data Lineage and Validation](./DATA_LINEAGE_AND_VALIDATION.md) for what the report does and does not establish.
