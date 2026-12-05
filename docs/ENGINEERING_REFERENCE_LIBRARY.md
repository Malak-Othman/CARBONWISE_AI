# Engineering reference library

The shared catalog imports these source workbooks from `data/reference/raw/`:

- `Economic_Cost_Correlations-v3-full.xlsx`
- `Energy_Utility_References-v3-full.xlsx`
- `Environmental_Emission_Factors-v3-full.xlsx`
- `Equipment_Design_References-v3-full.xlsx`
- `Process_Design_Correlations-v3-full.xlsx`
- `Technology_Reference_Data-v2.xlsx`
- `Physical_Thermodynamic_Properties-v3-full.xlsx`

After applying database migrations, run the idempotent importer from the repository root:

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.import_engineering_references
```

It uses the configured backend database and records the source filename, workbook SHA-256,
worksheet, Excel row number, original column labels, and row values. Blank cells remain null.
Re-importing the same workbook does not duplicate rows; changed workbook versions are retained
and only the newest version is current.

Authenticated clients can browse workbook summaries at
`GET /api/reference-library/workbooks` and query current rows at
`GET /api/reference-library/records` with optional `reference_domain`, `source_filename`,
`worksheet_name`, and `search` filters.

Imported rows are marked `unreviewed`. They are available to process, equipment, technology,
utility, economic, environmental, and property workflows through the shared catalog API and
Scientific Foundation page, but are not automatically substituted into calculations. Values
must be checked for applicability, units, basis, operating conditions, and provenance before
being entered as project-specific calculation inputs.

The Process Designer reads current `Capture_Technologies` and `Solvent_Properties` rows for
project-scoped technology screening. `POST /api/process/projects/{project_id}/technology-screening/run`
screens and persists an assessment for the selected project and optional `scenario_id`;
`GET /api/process/projects/{project_id}/technology-screening` retrieves that persisted result.
Changed engineering-basis revisions and changed screening inputs mark prior assessments stale.
The primary list is limited to references explicitly scoped to post-combustion service;
pre-combustion and unclassified options are shown outside that comparison, while oxy-fuel is
shown separately as a major plant-modification alternative. The assessment retains the source
row, review status, missing applicability data, and unit limitations. A solvent row is linked
to a technology option only when its solvent name matches; it remains a reference candidate
and is not copied into project material records or used as a calculation input.

`POST /api/process/projects/{project_id}/scenarios/generate` accepts an optional `scenario_id`.
It creates preliminary project-owned technology/configuration scenarios only for primary
post-combustion candidates assessed as suitable or conditionally suitable. It excludes
insufficient-data, unsuitable, pre-combustion, unclassified, and major-modification options.
The endpoint retains the selected scenario's shared source/gas-stream inputs and workbook
provenance without copying technology-specific workbook defaults, and records reference
provenance and a deterministic generation fingerprint. Repeating generation with unchanged
inputs does not create duplicate scenarios. Existing engineering, energy, TEA, and carbon
calculations are persisted for each generated scenario, but retain their actual `ready` or
`blocked` status; missing inputs are not populated from reference values. These preliminary
scenarios do not imply that a validated technology-specific process model is available.
Comparison defaults to generated scenarios, but does not recommend an option while source
review, technology-specific performance, or comparable technical/economic/carbon evidence is
missing.
