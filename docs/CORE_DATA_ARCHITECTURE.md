# CARBONWISE AI Core Data Architecture

## Status and decision

This document defines the target architecture and records its implementation status. Tasks 4A–4C provide authentication, owner-scoped projects/uploads, versioned structural processing, Material Lab records, and model-registry metadata. Master Prompt 1 adds owner-scoped industry/source/gas-stream/reference/configuration/scenario inputs and the Process Designer. The local PostgreSQL 19 database `carbonwise_ai` is at revision `20261125_04`; SQLite backend tests and opt-in PostgreSQL integration tests exercise the APIs. The existing research modules and protected datasets remain separate and unchanged.

The research workspace currently stores source material in `data/raw/`, `data/processed/`, `docs/`, `reports/`, and `results/`. These are project artifacts, not a multi-user database. They remain unchanged by this task.

**Current implementation boundary:** the implementation uses locally stored, Argon2id-hashed passwords and short-lived signed access tokens in HttpOnly cookies. The schema contains dataset processing lineage, project material records, model metadata, and descriptive process scenario snapshots. It does not implement OIDC, project memberships, shared research releases, experiment management, engineering calculations, analyses/results, reports, model training, or an available prediction provider. The existing versioned browser-local project store remains intact, but the authenticated UI neither reads nor imports it. Authentication and database deployment are not claimed to be production-ready.

## Logical architecture

```text
React + TypeScript web client
  - authenticated project metadata CRUD through the Task 4A API
  - existing browser-local project metadata retained, not imported
  - no scientific calculations in the browser
                |
                | authenticated API, HttpOnly cookie, CSRF token
                v
FastAPI (authenticated project and dataset APIs)
  - email/password authentication
  - single-owner project CRUD and ownership checks
  - private CSV/XLSX uploads, structural previews, versioned derivatives and lineage
  - project material records and blocked model availability
  - project-scoped source, gas-stream, evidence, configuration and scenario inputs
  - no process calculations, experiment/analysis services or model training
                |
       +--------+---------+
       |                  |
       v                  v
PostgreSQL            Private local file storage
Alembic migrations    Task 4B; object store not implemented
       |
       +---- read-only research registry and approved model releases
```

The uploaded-data pipeline is a separate API service; it does not invoke or alter the research modules in `src/`. Those modules must be integrated only through reviewed adapters with explicit input, output, and versioning contracts. No research calculation or model inference is wired into the API.

## Data domains and boundaries

### Shared research registry

- Research publications, normalized DOI references, source locations, evidence notes, dataset releases, feature definitions/units, and scientific validation status belong to a controlled shared domain.
- Ordinary project users receive read-only access to approved releases. Corrections create a reviewed new release; they never overwrite a release already referenced by a result.
- Preserve source workbook rows and values. Store normalized/parsed records as a separately versioned representation with source-row lineage and explicit validation. Never silently convert units, impute values, or change target definitions.
- A DOI or accessible abstract alone is not primary-source verification. The current Phase 3 decision reports no source-verified target subset and no approved supervised cohort. This architecture does not relax that decision.

### Accounts and authorization

- The future deployment may replace or federate the initial local email/password account with an established OIDC identity provider. The current Task 4A `users` table uses a unique normalized email and a one-way Argon2id password hash; this is a limited initial account implementation, not a production identity system.
- The authenticated principal is resolved server-side from a signed, short-lived, HttpOnly access cookie. Project queries are constrained to the authenticated user's `owner_id`; inaccessible project IDs return 404. Request bodies cannot select or override ownership.
- Tasks 4A/4B do not implement project roles, memberships, or cross-user sharing. Dataset routes authorize each operation against the authenticated owner and project; experiments, analyses, and reports are not implemented.
- The browser project store remains a separate prototype. The authenticated project API does not silently read, migrate, or fall back to that store.
- Project roles: `owner` manages membership and deletion; `editor` creates project data and analyses; `viewer` reads project data. Only an authorized curator/service account can publish shared research releases or approved global models.
- Keep account/identity records separate from project records and shared research data.

### User projects

- Projects own their dataset uploads, experiment records, analysis snapshots/results, and reports. Each project has one owner and optional explicitly granted members.
- A user's project is not visible to other users unless the owner grants membership. Identifiers are not authorization tokens.
- Project status transitions and archive/delete actions are explicit and auditable. A project deletion request must not cascade into the shared research registry.
- The browser prototype stores only project ID, name, description, and timestamps. Its local banner warns that it is not account-secure and should not contain confidential information.

### Uploaded datasets and experiments

- Task 4B accepts CSV and XLSX files up to 50 MiB. It stores original bytes unchanged using a generated UUID filename outside the frontend directory, and records the safe basename, project/owner IDs, format, byte length, SHA-256, upload time, dimensions, and structural preview. Client path components are not retained.
- Task 4C creates a separate private JSONL derivative for each immutable processing version. It records source and derivative hashes, pipeline version, explicit user-supplied column mappings, validation report, ordered processing steps, and dataset/project lineage. CSV values remain source text; XLSX formulas and cached values are recorded separately and formulas are not evaluated.
- Processing reports identify structural/type/missing/duplicate issues only. Processing does not clean, convert, impute, remove, or scientifically verify uploaded data. User mappings and material imports are not scientific feature approval.
- Material records retain entered values, units and unit sources, data classification, provenance, source row/file/hash when imported, and revision snapshots. Comparisons show recorded text side by side and do not convert units.
- Master Prompt 1 adds a built-in seven-label industry registry, project-owned emission sources, gas streams, unverified literature cases, technology/configuration labels, and saved scenario snapshots. Dataset-backed gas streams retain processed dataset/version/row and original file hash; users select explicit source columns and units. Scenario validation reports missing inputs without filling them.
- Process values preserve stated units and wet/dry basis. Total pressure and CO2 partial pressure are separate fields; no pressure derivation or composition normalization is performed. A source reviewer must record evidence before a literature parameter can be marked verified.
- The Process Designer compares saved inputs only. It does not calculate mass/energy balances, capture performance, productivity, carbon impacts, energy/emissions, economics, or optimization outputs.
- The model registry stores version, schema, target, validation, reproducibility, evaluation, applicability, uncertainty, and limitation metadata. There is no training or inference implementation; approval remains blocked by the Phase 3 decision and prediction requests return an explicit unavailable response.
- The current storage is a configurable local private directory (`DATASET_STORAGE_DIR`, default `storage/uploads/`); object storage, upload version history, download endpoints, audit events, malware scanning, and production retention controls are not implemented.
- CSV parsing checks UTF-8 and row widths. XLSX parsing checks the ZIP container, rejects macros/encryption and excessive uncompressed size/ratio, uses `defusedxml`, and inspects the first worksheet. A structural status is not scientific validation, provenance verification, or evidence that units/targets are valid.
- Parse and validate a derivative copy. Record parser/version, schema mapping, input units, validation report, and source lineage. Corrections create a new dataset/experiment version; do not overwrite original bytes or original submitted values.
- Experiment data keeps original input strings/values and stated units alongside any normalized representation. Record material identity, operating conditions, source/provenance, validation status, project, uploader, and original file/version reference.
- Do not infer units or endpoint definitions, silently convert values, impute missing data, or reinterpret a workbook label as a verified measurement definition.

### Analysis results and reports

- An analysis is an immutable run, not a mutable "latest result" field. It references a canonical input snapshot and hash, project, requesting user, approved dataset release (if used), model name/version (if used), calculation-engine name/version, timestamp, output units, warnings, limitations, and reproducibility/configuration metadata.
- A dataset or model update never changes an existing result. Re-running creates a new run with new provenance and a link to any superseded run.
- Reports reference the exact analysis run and are stored as immutable artifacts with checksums.
- Distinguish experimental measurements, user assumptions, engineering estimates, and model predictions in both storage and presentation.

## Implemented API boundary

The initial API uses the exact `/api` paths required by Task 4A. It is not the complete future API contract below.

| Resource | Implemented endpoints | Scope |
|---|---|---|
| Authentication | `GET /api/auth/csrf`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` | Local email/password; CSRF-protected state changes; short-lived HttpOnly cookie |
| Projects | `POST, GET /api/projects`; `GET, PATCH, DELETE /api/projects/{project_id}` | Authenticated single-owner CRUD; inaccessible IDs return 404 |
| Project datasets | `POST /api/projects/{project_id}/datasets`; `GET /api/projects/{project_id}/datasets`; `GET /api/datasets/{dataset_id}`; `GET /api/datasets/{dataset_id}/preview`; `DELETE /api/datasets/{dataset_id}` | Authenticated owner-only CSV/XLSX upload, metadata, structural preview, and deletion; inaccessible IDs return 404 |
| Processing and lineage | `POST, GET /api/projects/{project_id}/datasets/{dataset_id}/processing-versions`; `GET /api/processed-datasets/{processed_id}`; `GET /api/processed-datasets/{processed_id}/validation-report`; `GET /api/datasets/{dataset_id}/lineage` | Authenticated owner-only immutable derivative versions, structural reports, and source lineage; no source file paths returned |
| Materials | `POST, GET /api/projects/{project_id}/materials`; `GET, PATCH, DELETE /api/materials/{material_id}`; `GET /api/materials/{material_id}/versions`; `POST /api/processed-datasets/{processed_id}/materials` | Project owner only; manual and explicitly mapped row records with versioned history |
| Process Designer | `GET /api/process/industries`; project-scoped technology, source, gas-stream, reference-case, configuration, and scenario routes under `/api/process`; reviewer route for literature-parameter verification | Owner-scoped descriptive inputs and snapshots; explicit dataset mappings; no process calculation |
| Model metadata | `GET /api/ml/availability`, `GET /api/ml/models`, `POST /api/ml/models`, `POST /api/ml/models/{model_id}/review`, `GET /api/ml/comparisons`, `POST /api/ml/predict` | Reviewer-gated registry metadata; Phase 3 prevents approval, and prediction returns 409 unavailable |
| Health | `GET /health` | Process-level status only; does not check database readiness |

This implementation includes CORS origin allowlisting and a double-submit CSRF token. It does not yet include email verification, password recovery, rate limiting, refresh-token rotation, audit-event persistence, database health/readiness checks, TLS termination, or deployment hardening.

## Future API contract (design only)

The broader future API may use versioned `/api/v1` endpoints. Those proposed paths are not currently implemented.

| Resource | Proposed endpoints | Authorization / integrity rule |
|---|---|---|
| Current account | `GET /api/v1/me` | Identity comes from the authenticated session; no client-supplied owner ID. |
| Projects | `GET, POST /api/v1/projects`; `GET, PATCH, DELETE /api/v1/projects/{project_id}` | List/create scoped to current user. Every item request checks active membership and role. |
| Memberships | `GET, POST, DELETE /api/v1/projects/{project_id}/members` | Owner-only role changes; audit grant/revoke. |
| Project datasets | `GET, POST /api/v1/projects/{project_id}/datasets`; `GET /.../datasets/{dataset_id}/versions` | Project authorization; uploads create immutable versions. |
| Experiments | `GET, POST /api/v1/projects/{project_id}/experiments`; `GET /.../experiments/{experiment_id}` | Editor to create; append a correction/superseding record rather than replacing original input. |
| Analysis | `POST /api/v1/projects/{project_id}/analysis-runs`; `GET /.../analysis-runs/{run_id}` | Only approved operations/models; snapshot every input; immutable output. No automatic training endpoint. |
| Reports | `GET, POST /api/v1/projects/{project_id}/reports` | Report is associated with a project and exact run; download authorization checked at access time. |
| Research releases | `GET /api/v1/research/datasets`; `GET /.../datasets/{id}/versions/{version}` | Read-only to ordinary users; publish/approval is a separate curator workflow. |
| Global-learning consent | `GET, PUT /api/v1/me/data-contribution-consent` | Explicit, versioned consent; default off; record withdrawal and policy version. |

Use server-generated IDs and timestamps. Validate request schemas and length limits. Return stable machine-readable error codes without leaking whether an unauthorized project ID exists. Use pagination, request-size limits, idempotency keys for retryable creates, optimistic concurrency (`ETag`/version) for mutable project metadata, and correlation IDs for audit.

## File handling and storage controls

Tasks 4B/4C implement an initial CSV/XLSX upload and structural-processing pipeline, not the full production file service:

- The API validates the filename extension and parses the actual content; it does not trust the browser MIME type. Unsupported extensions return 415, malformed content returns 422, files over 50 MiB return 413, and parser limits are 1,000,000 rows and 4,096 columns.
- XLSX parsing is guarded by ZIP size/ratio checks and `defusedxml`; content is never extracted to an arbitrary path or executed. Parsing currently runs within the API request and has no separate worker/time limit.
- Generated storage names and project ownership checks are used; storage paths are not returned by the API. Downloads are not implemented.
- A SHA-256 digest and structural summary are stored separately from exact original bytes. File format/structure checks do not establish scientific validity.
- Each processing version rechecks the original size and SHA-256 before parsing and writes a separate JSONL artifact beneath the private storage root. The original upload is never overwritten; a source with existing processing lineage cannot be deleted. Reports retain missing-value, duplicate-row, invalid-value, formula, and mapping details. Transformations are currently limited to parsing/serialization and validation; no scientific cleaning or unit conversion is performed.
- The configured 50 MiB cap is an initial implementation limit; confirm it against representative files and enforce request-body limits at the reverse proxy before production.

## Migration and deployment strategy

- Maintain ordered, reviewed, checksummed schema migrations. Migrations `20261125_01`–`20261125_04` are applied locally; `20261125_04` adds process registries, inputs, and scenarios without changing earlier migrations. PostgreSQL schema comparison reports no pending operations. Backups and production rollout procedures remain required.
- PostgreSQL is the planned production database because projects, memberships, immutable version lineage, consent, and analysis provenance require transactions, foreign keys, indexing, and concurrent access. Add row-level security as defense in depth only after the API's authenticated transaction context is established and tested.
- Do not create a second SQLite-to-PostgreSQL migration path. Local browser storage is disposable prototype metadata, not a database migration source.
- Keep research publication and approved release tables read-only to the API's ordinary-user role. Give migrations, curation, and serving separate least-privilege database roles.
- Store schema/API versions with reproducibility records. Never edit a migration that has been applied; create a new migration.

## Audit, backup, retention, and recovery

- Append an audit event for project creation/metadata changes, membership grants/revokes, upload/validation, experiment submission/correction, analysis run, report access/deletion, consent change, and administrative approval. Include actor, project, action, entity, timestamp, request/correlation ID, and minimal non-sensitive metadata.
- Production backups must be encrypted, access-controlled, monitored, and tested by periodic restore drills. Define RPO/RTO, backup frequency, and retention with the deployment owner before launch; they are not configured in this repository.
- Retention and deletion policy is not implemented. Define a user-visible deletion flow, a documented grace period, backup expiry, legal holds, and treatment of contributions already used in a released model before enabling user data collection.
- Project deletion may remove project-owned records and object-store data after approved retention/hold checks. It must not delete shared research releases. Preserve audit evidence according to the final retention policy.

## Implementation status

| Capability | Status |
|---|---|
| SQLAlchemy identity, project, dataset, processing, material, ML metadata, and process-input tables; Alembic revisions `20261125_01`–`20261125_04` | Implemented. Local PostgreSQL 19 is at revision `20261125_04`; schema comparison reports no pending operations. |
| External OIDC, project membership, cross-user sharing | Designed only; not implemented. |
| CSV/XLSX project uploads, structural previews, owner checks, versioned derived copies, validation reports, and lineage | Implemented with local private storage; original hash is rechecked and remains unchanged. Structural validation is not scientific verification. |
| Material entry, revision history, explicit dataset-row import, and side-by-side comparison | Implemented in authenticated API and Material Lab; project-scoped ownership is enforced; no unit conversion or inferred provenance. |
| Model registry, evaluation/comparison metadata, availability, prediction boundary | Metadata and reviewer-gated registration implemented; no training or inference provider. Active Phase 3 gate blocks approval and prediction is explicitly unavailable. |
| Experiments, versioned analyses/results, and reports | Designed only; not implemented. |
| Shared research release curation and approved model registry | Designed only; current source evidence does not approve an ML cohort. |
| Frontend project list/create/open/update/delete | Implemented through the authenticated API; the old browser store remains preserved and is not imported. |
| Dataset Explorer and Material Lab | Implemented with upload progress, explicit mapping, processing history/lineage, validation details, manual/material-row CRUD, comparison, and a visible unavailable prediction state. |
| Process Designer | Implemented for project-scoped source/gas/evidence/configuration/material selection, explicit dataset row mapping, missing-input review, scenario persistence, and input comparison; no calculations are enabled. |
| Production security, backups, retention, recovery | Not implemented or tested; see Task 4A implementation report. |
