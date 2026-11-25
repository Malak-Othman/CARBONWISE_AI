# CARBONWISE API

## Authentication and request security

The FastAPI API uses the existing short-lived HttpOnly authentication cookie. State-changing requests require the CSRF token returned by `GET /api/auth/csrf` in the `X-CSRF-Token` header. The API derives ownership from the authenticated user; callers do not submit an authoritative owner ID. Do not store passwords in browser storage.

These are initial local-development APIs, not production-ready authentication. Email verification, password reset, rate limiting, refresh rotation, audit-event storage, and deployment hardening remain outstanding.

## Dataset processing

| Method and path | Behavior |
|---|---|
| `POST /api/projects/{project_id}/datasets/{dataset_id}/processing-versions` | Validate mappings and create a private immutable derivative/version. |
| `GET /api/projects/{project_id}/datasets/{dataset_id}/processing-versions` | List a project's processing versions for the owned dataset. |
| `GET /api/processed-datasets/{processed_id}` | Read processed-version metadata and ordered steps. |
| `GET /api/processed-datasets/{processed_id}/validation-report` | Read structural validation details. |
| `GET /api/datasets/{dataset_id}/lineage` | Read source hash and processing history. |

Mappings specify source-column index and exact name, meaning, role, expected type, data classification, optional unit/unit source, and optional source reference. The API rejects mismatched/duplicate mappings. It does not change uploaded values or certify scientific evidence.

## Materials

| Method and path | Behavior |
|---|---|
| `POST /api/projects/{project_id}/materials` | Create a manual project material and initial revision. |
| `GET /api/projects/{project_id}/materials` | List project materials. |
| `GET /api/materials/{material_id}` | Read one owned material. |
| `PATCH /api/materials/{material_id}` | Create a new material revision. |
| `DELETE /api/materials/{material_id}` | Delete an owned material and its saved revisions. |
| `GET /api/materials/{material_id}/versions` | Read revision snapshots. |
| `POST /api/processed-datasets/{processed_id}/materials` | Import a source row after explicit mapping confirmation. |

Property fields include exact value text, unit/unit source, classification, and provenance. Missing values are not filled. Dataset-backed rows preserve processing-version, source row, filename, and source hash references.

## Industry registries and Process Designer

| Method and path | Behavior |
|---|---|
| `GET /api/process/industries` | List the seven built-in industry labels |
| `GET, POST /api/process/projects/{project_id}/technologies` | List built-in/project technology labels or add a project-scoped label |
| `GET, POST /api/process/projects/{project_id}/sources` | List/create project-owned emission sources |
| `GET, POST /api/process/projects/{project_id}/gas-streams` | List/create gas streams with explicit component units and operating conditions |
| `POST /api/process/projects/{project_id}/gas-streams/from-dataset` | Create a stream from an owned processed dataset row using explicit column/unit mappings |
| `GET, POST /api/process/projects/{project_id}/reference-cases` | List/create unverified project literature cases |
| `POST /api/process/reference-cases/{case_id}/verification` | Reviewer-gated per-parameter verification; requires source evidence fields and reviewer note |
| `GET, POST /api/process/projects/{project_id}/configurations` | List/create project process configurations |
| `GET, POST /api/process/projects/{project_id}/scenarios` | List/save scenario input snapshots |
| `GET, PATCH, DELETE /api/process/projects/{project_id}/scenarios/{scenario_id}` | Retrieve, rename, or delete an owned scenario |

All process routes require authentication; mutations require CSRF protection. Project records are scoped to the current user. Imported gas streams retain source dataset/version/row/hash lineage and formula cells cannot be used as process values. New literature cases start unverified; metadata retrieval is not primary-source verification. Process validation reports missing inputs and warnings only. No mass/energy, emissions, economics, optimization, or predictive calculations are performed.

## Model metadata and prediction

| Method and path | Behavior |
|---|---|
| `GET /api/ml/availability` | Return approved-model availability and reason. |
| `GET /api/ml/models` | List registry metadata. |
| `POST /api/ml/models` | Register a reviewer-submitted candidate as pending review. |
| `POST /api/ml/models/{model_id}/review` | Record a review decision; approval is blocked by the Phase 3 gate. |
| `GET /api/ml/comparisons` | List comparison metadata. |
| `POST /api/ml/predict` | Return explicit HTTP 409 unavailable/not-approved while there is no approved provider. |

Registry metadata may describe a feature schema, target, training/validation configuration, metrics, reproducibility, applicability domain, uncertainty, and limitations; the API does not train or calculate these. Prediction values and mock metrics are not returned.

## Errors and privacy

Validation errors return 422, unauthenticated requests are rejected, and inaccessible project-owned IDs return 404 to avoid exposing record existence. Database/storage errors are surfaced without returning private filesystem paths. Secrets and database credentials must remain in local environment configuration.

Schema migrations are applied with `python -m alembic -c backend/alembic.ini upgrade head`; review the current revision first and never rewrite an applied migration.
