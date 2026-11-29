# CARBONWISE API

## Authentication and request security

The FastAPI API uses the existing short-lived HttpOnly authentication cookie. State-changing requests require the CSRF token returned by `GET /api/auth/csrf` in the `X-CSRF-Token` header. The API derives ownership from the authenticated user; callers do not submit an authoritative owner ID. Do not store passwords in browser storage.

These are initial local-development APIs, not production-ready authentication. Email verification, password reset, rate limiting, refresh rotation, audit-event storage, and deployment hardening remain outstanding.

### Local Vite authentication and cookies

The Vite development server proxies `/api` to `VITE_API_BASE_URL`. Browser
requests therefore stay on the frontend origin (for example
`http://localhost:5175`) while the proxy forwards them to the API. This keeps
the existing credentialed cookies first-party and preserves the single shared
API client. Use `localhost` consistently; do not mix it with `127.0.0.1`.

For local HTTP development, set `COOKIE_SECURE=false` in the backend `.env`.
The application setting defaults to `true`, so deployments retain Secure
cookies unless explicitly configured otherwise. Include the exact Vite origin
in `CORS_ORIGINS`, even when requests use the proxy, because the backend also
checks the request Origin for CSRF protection.

Environment variables take precedence over values in the backend `.env`.
If the backend was launched with a stale `CORS_ORIGINS` value, changing `.env`
alone will not update that process. In PowerShell, clear the inherited override
before starting the backend so the current `.env` is loaded:

```powershell
Remove-Item Env:CORS_ORIGINS -ErrorAction SilentlyContinue
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8001
```

Set `frontend/.env` to `VITE_API_BASE_URL=http://localhost:8001`, then restart
both development servers after changing either environment file. Network
failures are reported separately from HTTP responses; in development, the
browser console logs only the request method, path, status, and error class.
It never logs credentials, cookies, CSRF values, or response bodies.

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
| `GET, POST /api/process/projects/{project_id}/scenarios` | List/create owner-scoped scenario drafts and input snapshots |
| `GET, PATCH, DELETE /api/process/projects/{project_id}/scenarios/{scenario_id}` | Retrieve or update an owned scenario name/description; deletion returns 409 when saved runs exist |

All process routes require authentication; mutations require CSRF protection. Project records are scoped to the current user. Scenario creation requires an industry and capture-technology classification, but does not require or generate process conditions. Optional descriptions are stored in the existing scenario input snapshot notes. Scenario deletion is blocked with HTTP 409 while saved calculation runs reference it; runs are never silently removed. Imported gas streams retain source dataset/version/row/hash lineage and formula cells cannot be used as process values. New literature cases start unverified; metadata retrieval is not primary-source verification. Process validation reports missing inputs and warnings. Master Prompt 2 adds limited component mass-balance and explicit CO2 capture-fraction calculations; energy, emissions-impact, economics, optimization, and predictive calculations remain unavailable or deferred.

## Engineering calculations

| Method and path | Behavior |
|---|---|
| `POST /api/process/projects/{project_id}/scenarios/{scenario_id}/calculations` | Run one versioned mass-balance, CO2 capture, basis, energy, or sizing calculation. |
| `GET /api/process/projects/{project_id}/scenarios/{scenario_id}/calculations` | List immutable runs for an owned scenario. |
| `GET /api/process/projects/{project_id}/calculations/{calculation_id}` | Retrieve one owned calculation run. |

Mass-balance and CO2-capture runs require explicitly stated mass-fraction/weight-percentage inputs and positive supported mass flow units. Energy-balance and equipment-sizing requests are `blocked`, with explicit missing inputs. Run records preserve the scenario snapshot, SHA-256 input hash, version, methods, assumptions, sources, warnings, and results.

The calculation request also accepts optional `analysis_inputs` for Master Prompt 3 carbon, emissions, optimization, and economics calculations. Supported analysis types are `carbon_accounting`, `emissions`, `capture_optimization`, and `economics`. Unsupported optimization models, missing emission factors, and incomplete monetary metadata return versioned `blocked` calculation runs.

## Master Prompt 7 scientific foundation

| Method and path | Behavior |
|---|---|
| `GET /api/scientific-foundation/design-basis/catalog` | Return the declared pilot design-basis fields, required flags, gap priorities, acceptable source classes, acquisition guidance, and validation rules. |
| `GET /api/projects/{project_id}/scientific-parameters` | List owner-scoped scientific parameter/provenance records. |
| `POST /api/projects/{project_id}/scientific-parameters` | Record an exact value, unit, source classification, evidence references, acquisition method, confidence, context, limitations, and optional literature/calculation link. |
| `POST /api/projects/{project_id}/scientific-parameters/import` | Validate and atomically import one of the four acquisition-template CSV formats. |
| `GET /api/projects/{project_id}/scientific-parameters/export` | Export project parameter records and provenance to CSV. |
| `POST /api/projects/{project_id}/scientific-parameters/{parameter_id}/review` | Reviewer-gated verify/reject decision. Verification requires a stated value, direct-source identifier, source location, acquisition method, and reviewer note. |
| `GET /api/projects/{project_id}/scientific-foundation/templates` | List the adsorption, regeneration, equipment-specification, and pilot-measurement templates. |
| `GET /api/projects/{project_id}/scientific-parameter-templates/{template_name}` | Download an owner-authorized header-only CSV template. |
| `GET /api/projects/{project_id}/engineering-design-basis` | Read the catalog, latest version, and version history. |
| `POST /api/projects/{project_id}/engineering-design-basis/versions` | Append a new design-basis snapshot using an optimistic `base_version`; stale writes return 409. |
| `GET /api/projects/{project_id}/data-gaps` | Return required inputs prioritized P1/P2/P3, their acquisition guidance, ownership, status, and missing evidence. |

Scientific source classifications are experimental literature, industrial measurement, equipment/vendor specification, engineering assumption, user-provided input, and calculated value. Newly entered source-backed values remain unverified. Only a scientific reviewer can mark a parameter verified, and the basis field can inherit verified status only by linking to that reviewed registry record. Project data remains owner-scoped and mutations require CSRF protection.

The versioned design basis has process-definition, feed-gas, adsorbent, operating-condition, and equipment sections. Missing values are stored as null, not defaults. Numeric values retain the stated unit and are not silently converted. The acquisition imports reject malformed/duplicate parameter rows and inconsistent grouped conditions; source context and limitations remain attached to each row.

The additional calculation types are `adsorbent_working_capacity` and `adsorbent_inventory`. Working capacity is a subtraction of explicitly stated adsorption/regeneration capacities in matching units. Preliminary inventory additionally requires an explicit scenario CO2 capture mass flow, cycle time, and `kg CO2/kg adsorbent` working-capacity unit. Unsupported units or incomplete inputs produce blocked runs. Ready outputs are preliminary accounting only and do not establish pilot performance, margins, durability, validated energy duty, or equipment sizing.

### Engineering Core calculation types

The scenario calculation endpoint accepts:

- `process_basis`, `mass_balance`, `co2_capture`, `process_run`
- `adsorbent_working_capacity`, `adsorbent_inventory`, `adsorption_cycle`, `regeneration_cycle`, `adsorbent_degradation`
- `energy_balance`, `equipment_sizing`
- Existing `carbon_accounting`, `emissions`, `capture_optimization`, and `economics`

`analysis_inputs` supplies optional traceable engineering data. Supported molar-flow conversions require explicit `molar_masses` keyed by component. Supported energy terms require explicit boundaries, reference states, mass flow, heat capacity, and temperature change. Supported equipment types are adsorption columns, heat exchangers, compressors, and pumps. Unsupported geometry or methods remain blocked.

## Scenario comparison and reports

| Method and path | Behavior |
|---|---|
| `POST /api/process/projects/{project_id}/scenarios/compare` | Compare one to three owned scenario snapshots and latest persisted calculation runs. Version mismatches and missing runs are reported; no ranking is generated. |
| `GET /api/reports/projects/{project_id}/scenarios/{scenario_id}/export?format=csv|xlsx|pdf` | Export the scenario and its persisted calculation runs. CSV and XLSX use existing `openpyxl`; PDF is a plain-text trace report with no recalculation. |

## Acquisition template import

| Method and path | Behavior |
|---|---|
| `POST /api/process/projects/{project_id}/acquisition/import` | Validate an acquisition-template CSV against its exact established header and import supported existing record types. |

Literature, sorbent, operating-condition, and energy/emissions rows create unverified project literature-reference records until a scientific reviewer applies the evidence-gated verification workflow. Capture technology and process configuration rows use existing project registries. Industrial source rows use existing process-source records. Economic rows are not imported because no economic database model or reliable source-backed cost exists.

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

## MP8 AI, optimization, and decision intelligence

| Method and path | Behavior |
|---|---|
| `GET /api/mp8/ml/status` | Return the predictive-model approval gate and activate/blocked readiness of the ML workflow. |
| `POST /api/mp8/projects/{project_id}/adsorbents` | Persist a project-owned candidate with amine, support, properties, and evidence metadata. |
| `GET /api/mp8/projects/{project_id}/adsorbents` | List project-owned candidates. |
| `POST /api/mp8/projects/{project_id}/adsorbents/rank` | Compare supplied candidate IDs using explicit weights; incompatible units receive a warning and zero score. |
| `POST /api/mp8/projects/{project_id}/optimizations` | Validate and persist an optimization request. Responses remain blocked until a verified executable model and scientific approval exist. |
| `GET /api/mp8/projects/{project_id}/optimizations` | List project-owned optimization runs. |
| `POST /api/mp8/projects/{project_id}/uncertainty` | Run explicit one-at-a-time perturbations or bounded Monte Carlo only with supplied distributions and classifications. |
| `GET /api/mp8/projects/{project_id}/uncertainty` | List project-owned uncertainty runs. |
| `POST /api/mp8/projects/{project_id}/decision-reports` | Assemble a traceable report from project-owned scenarios, adsorbents, optimization runs, and uncertainty runs. |
| `GET /api/mp8/projects/{project_id}/decision-reports` | List project-owned decision reports. |

All MP8 routes require authentication and project ownership. Mutation routes require CSRF. No endpoint may create scientific observations, assumptions, model performance, CAPEX/OPEX, or optimization results without supplied and labelled inputs.

## Scientific ML workflow

| Method and path | Behavior |
|---|---|
| `GET /api/ml/dataset-validation` | Inspect the protected modeling dataset dimensions, target summary, DOI groups, missing values, duplicate count, zero-capacity controls, feature manifest, leakage exclusions, and approval gate. |
| `GET /api/ml/projects/{project_id}/dataset-approvals` | List project-owned dataset approval requests. |
| `POST /api/ml/projects/{project_id}/dataset-approvals` | Submit an evidence-gated approval request for the protected dataset SHA-256. |
| `POST /api/ml/projects/{project_id}/dataset-approvals/{approval_id}/review` | Scientific reviewer decision. Approval is blocked unless source/target evidence fields are resolved. |
| `POST /api/ml/projects/{project_id}/training-runs` | Run or safely block DOI-based candidate evaluation. Training is blocked without an approved dataset record. |
| `GET /api/ml/projects/{project_id}/training-runs` | List project-owned training/evaluation runs. |

Only core material and condition features are eligible. DOI is grouping-only. Outcome, cycle/stability, and capacity-derived fields are excluded. The real protected cohort remains blocked; no deployment, approved model, or protected-dataset performance metrics are reported.

## Phase 3 optimization, TEA, and carbon accounting

| Method and path | Behavior |
|---|---|
| `POST /api/mp8/projects/{project_id}/optimizations` | Execute SLSQP against the selected scenario's steady-state process run when scientific approval, bounds, constraints, and model validation pass. |
| `POST /api/mp8/projects/{project_id}/tea-runs` | Run source-backed modular TEA; missing cost or provenance inputs produce blocked runs. |
| `GET /api/mp8/projects/{project_id}/tea-runs` | List project-owned TEA runs. |
| `POST /api/mp8/projects/{project_id}/carbon-runs` | Run explicit-boundary capture, processing-emissions, transport-emissions, and net-avoided carbon accounting. |
| `GET /api/mp8/projects/{project_id}/carbon-runs` | List project-owned carbon-accounting runs. |

Executable optimization variables are limited to `co2_capture_fraction` and `gas_flow_rate`. Temperature, pressure, inventory, and cycle-duration optimization require validated executable correlations and remain blocked. NPV/IRR/payback outputs are no more than the supplied cash-flow and discount assumptions permit.

## Scientific visualization

| Method and path | Behavior |
|---|---|
| `GET /api/visualization/projects/{project_id}/scenarios/{scenario_id}` | Return one owner-authorized, read-only visualization snapshot aggregating persisted scenario context, engineering runs, adsorbent evidence, optimization/uncertainty runs, TEA/carbon runs, and ML governance/training metadata. |

The endpoint does not recompute engineering results or create model, optimization, economic, or experimental values. Project and scenario ownership are enforced independently.

## Errors and privacy

Validation errors return 422, unauthenticated requests are rejected, and inaccessible project-owned IDs return 404 to avoid exposing record existence. Database/storage errors are surfaced without returning private filesystem paths. Secrets and database credentials must remain in local environment configuration.

Schema migrations are applied with `python -m alembic -c backend/alembic.ini upgrade head`; review the current revision first and never rewrite an applied migration.
