# Process Designer

## User workflow

The authenticated Process Designer operates within an owned project:

1. Select an industry explicitly; no industry or technology is preselected.
2. Add/select one or more emission sources.
3. Enter gas composition and conditions, or upload CSV/XLSX and create a processed version in Dataset Explorer before explicitly mapping one row.
4. Select one gas stream or one literature reference case.
5. Create/select a capture technology and process configuration. Configuration operating-condition entries retain stated units and unit sources.
6. Select a project material record from Material Lab.
7. Review completeness warnings and save a scenario draft.
8. Rename, edit the description, select the active scenario, or compare up to three saved scenario input snapshots.

The Project page's **Scenarios** section also provides **Create Scenario**.
Users provide a name, optional description, industry, and capture technology.
Industry and technology are required by the existing process-scenario model;
the form does not add a source, gas stream, operating condition, material
property, or calculation result. The created record remains an incomplete
draft until project inputs are explicitly selected in Process Designer.

Scenario descriptions use the existing `input_snapshot.notes` field; no
database migration is required. The active scenario is retained per project
when navigating between Project, Process Designer, and Scientific
Visualizations. Deletion is allowed only when the scenario has no saved
calculation runs; the API returns HTTP 409 otherwise and never deletes runs.

Incomplete scenarios may be saved. Missing inputs remain visible; the application does not fill them. Comparisons show input identifiers/statuses and do not convert units or run engineering calculations.

## API

All process endpoints are authenticated. State-changing endpoints require the existing CSRF token. Every project record is owner-scoped.

| Method and path | Behavior |
|---|---|
| `GET /api/process/industries` | List the seven registered industry labels |
| `GET, POST /api/process/projects/{project_id}/technologies` | List built-in/project technologies or add a project-scoped label |
| `GET, POST /api/process/projects/{project_id}/sources` | List/create emission sources |
| `GET, POST /api/process/projects/{project_id}/gas-streams` | List/create manually entered gas streams |
| `POST /api/process/projects/{project_id}/gas-streams/from-dataset` | Create a stream from an owned processed dataset row and explicit column/unit mappings |
| `GET, POST /api/process/projects/{project_id}/reference-cases` | List/create unverified project literature cases |
| `POST /api/process/reference-cases/{case_id}/verification` | Reviewer-gated parameter verification transition with evidence checks and note |
| `GET, POST /api/process/projects/{project_id}/configurations` | List/create process configurations |
| `GET, POST /api/process/projects/{project_id}/scenarios` | List/create owner-scoped scenario drafts and input snapshots |
| `GET, PATCH, DELETE /api/process/projects/{project_id}/scenarios/{scenario_id}` | Retrieve or update an owned scenario name/description; delete only when no calculation runs exist (409 otherwise) |

## Limits

The workflow does not implement process flowsheets, mass/energy balances, capture calculations, carbon accounting, energy/emissions totals, economics, optimization, or predictions. The initial capture-technology registry label is a scope entry only. Phase 3 remains not approved for predictive modeling pending source verification and target definition.
