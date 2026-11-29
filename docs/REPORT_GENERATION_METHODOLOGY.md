# Report Generation Methodology

## Source of truth

Every report is generated only from the selected scenario and its persisted `CalculationRun` records. The frontend does not independently recalculate results.

## Formats

- CSV: UTF-8 with BOM, one row per calculation run.
- XLSX: summary, calculation runs, and traceability sheets.
- PDF: plain-text engineering trace report generated without external PDF dependencies.

## Required report traceability

Each report contains:

- Project ID/name
- Scenario ID/name
- Generation timestamp
- Calculation run ID/version
- Input snapshot reference or hash
- Run status, results, missing inputs, and warnings
- Method, assumptions, and sources
- Governance limitation statement

## Incomplete reports

No runs or blocked runs produce transparent incomplete sections. Report generation does not fabricate values.
