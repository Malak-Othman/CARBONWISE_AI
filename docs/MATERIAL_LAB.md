# Material Lab

## Current functionality

The authenticated Material Lab is project-scoped and supports:

- manual material record creation and revisioned editing;
- property values with explicit labels, quantitative flag, classification, optional unit and unit source, and provenance;
- importing a row from a processed dataset only when the user selects a processing version, supplies a source row number, and confirms the mappings;
- source filename/hash/row lineage for dataset-backed records;
- deletion with confirmation and version history for changes;
- side-by-side comparison of up to four selected records.

Each property can be classified as experimental observation, literature-derived value, user input, engineering estimate, assumption, or unknown. Values are retained as entered. Blank values, quantitative properties without stated units, units without a unit source, and source-like classifications without provenance are reported as warnings.

## Comparison behavior

Properties are aligned by exact user-entered label. The interface displays each value and stated unit as recorded. If unit labels differ or one is unavailable, the interface warns and does not convert values. It does not imply that different records share compatible measurement methods, endpoint definitions, source quality, or conditions.

## Prediction state

The page displays model availability and the Phase 3 blocker. While no approved model is available, there is no prediction form or fabricated prediction chart/value/accuracy/explanation. The backend prediction endpoint independently returns an explicit unavailable/not-approved response.

Dataset-backed material mapping is operational acknowledgement only. It is not source verification or approval of a Phase 3 feature.

## API and ownership

Materials are created/listed under `/api/projects/{project_id}/materials`; individual records support read, patch, delete, and revision history under `/api/materials/{material_id}`. Dataset-row imports use `/api/processed-datasets/{processed_id}/materials`. All project records are restricted to the authenticated owner; cross-user IDs return 404.

## Scenario material selection

The Material Lab also loads the selected project's process scenarios and assesses material candidates against the scenario's project Engineering Basis, technology, and process mode. Candidate assessment and persistence use:

- `GET /api/projects/{project_id}/scenarios/{scenario_id}/material-selection/candidates`
- `POST /api/projects/{project_id}/scenarios/{scenario_id}/material-selection/assess`
- `GET /api/projects/{project_id}/scenarios/{scenario_id}/material-selection/assessment`
- `POST /api/projects/{project_id}/scenarios/{scenario_id}/material-selection/select`

Eligibility gates are separate from ranking. Hard constraints report `PASS`, `FAIL`, `UNKNOWN`, or `NOT_APPLICABLE`; unknown critical constraints require an explicit acknowledgement to select, and failed candidates cannot be selected. Assessments are scenario-scoped, reused for unchanged inputs, and marked stale when relevant basis, material, model, or reference inputs change. Material evidence changes also invalidate dependent engineering model runs.

Structured material-property evidence preserves raw and normalized values/units, measurement conditions, validity ranges, source references and location, evidence category, review status, reviewer metadata, and warnings. Adding evidence does not verify it; only the scientific-review workflow can change its review state. Material selection snapshots the chosen material and evidence into the scenario. Engineering model runs record the material version and the provenance of consumed properties.

Current evidence limits are material: the solvent workbook provides MEA, DEA, and MDEA rows (and a Selexol physical-solvent row), but those workbook records remain unreviewed and do not establish comparable performance. The IECM PSA/VSA coefficient identities for ZIF-78, Zeolite 5A, and SU-MAC support coefficient execution, not measured capacity, selectivity, cyclic stability, or commercial-product validation. TSA is unsupported. Membrane model readiness requires reviewed permeance/selectivity evidence with measurement conditions compatible with project temperature and pressure. Calcium-looping selection requires cyclic capacity, conversion, and decay evidence; theoretical CaO capacity alone is insufficient. Physical-solvent results are limited to pressure/partial-pressure screening because a validated process model is not registered.

No material family currently has enough reviewed, condition-compatible comparative data and an evidence-backed scoring basis to recommend a winner. Candidates therefore remain `NOT_RANKED`; no universal score or fabricated property values are used. Manual property and evidence entry remains under Advanced Settings and is not equivalent to source verification.
