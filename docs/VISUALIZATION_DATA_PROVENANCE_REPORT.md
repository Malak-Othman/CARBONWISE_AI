# Visualization Data Provenance Report

## Snapshot endpoint

`GET /api/visualization/projects/{project_id}/scenarios/{scenario_id}` is owner-authorized and returns persisted records only. It does not execute engineering calculations or create model predictions.

## Provenance preserved

- Run identifiers and timestamps
- Calculation versions
- Input SHA-256 hashes
- Input snapshots
- Methods
- Assumptions
- Source metadata
- Warnings
- Missing inputs

## Data classes

- `Engineering calculation`: persisted ready or blocked calculation-run status.
- `Optimization`: persisted MP8 optimization-run status and results.
- `TEA`: persisted project-owned TEA run status and results.
- `Carbon accounting`: persisted project-owned captured and avoided emissions accounting.
- `Illustrative`: 3D process arrangement and molecular mechanism.
- `Blocked`: ML training and approved-model governance status.

No experimental curve or model metric is fabricated. Protected datasets remain unchanged.
