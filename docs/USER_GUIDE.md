# User Guide

## Projects

Register or log in, create a project, and open its workspace. Projects and scenarios are owner-scoped.

## Scientific foundation

Use Scientific Foundation to:

- Review scientific parameter records
- Record DOI, URL, source location, acquisition method, and limitations
- Review evidence
- Create versioned engineering design bases
- Inspect unresolved data gaps

## Dataset and ML

The protected modeling dataset remains scientifically unapproved for supervised prediction. The trained Phase 5 XGBoost model is exploratory only.

An exploratory prediction must display:

- `EXPLORATORY`
- Model name and version
- `mmol/g`
- Dataset cohort
- Non-approved limitations

## Process design

In Process Designer:

1. Select feed/source and gas stream data.
2. Select capture technology and material/configuration.
3. Save the scenario.
4. Run `process_chain` or individual calculations.
5. Review missing inputs and blocked stages.
6. Review equipment sizing as preliminary only.

## Optimization

Optimization is executable only for supported, traceable variables and constraints. Solver convergence is mathematical and does not certify engineering validity.

## Carbon and economics

Missing emission factors, utility prices, CAPEX, currency bases, and economic assumptions block dependent outputs. Missing values are not guessed.

## Reports

CSV, XLSX, and PDF exports use saved calculation runs. Blocked and stale runs remain identifiable.
