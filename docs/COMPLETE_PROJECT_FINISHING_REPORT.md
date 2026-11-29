# Complete Project Finishing Report

## Status

**SOFTWARE COMPLETE. SCIENTIFIC PRIMARY-COHORT APPROVAL INCOMPLETE. INDUSTRIAL VALIDATION INCOMPLETE.**

## Exact cohort reconciliation

The active source files reconcile as follows:

- Raw workbook: 1,336 rows, 30 columns, 52 normalized DOI groups.
- Cleaned dataset: 1,336 rows, 109 columns, 52 normalized DOI groups.
- Modeling candidate: 1,241 rows, 25 columns, 50 DOI groups.
- Primary-source registry: 50 DOI groups and 1,241 record assignments.
- Working derivative formula capacity values: 92.
- Modeling population: formula-derived target candidates are already excluded; no formula value was moved into the ML population.
- The 52-to-50 DOI difference is exactly `10.1016/j.seppur.2023.124580` and `10.1246/bcsj.20160286`.

This reconciliation is derived from the actual source files and exposed by `/api/scientific-validation/cohort-reconciliation`.

## Public scientific sources retrieved

### Wang et al. 2025

- Scientific Data DOI: `10.1038/s41597-025-05037-1`
- Figshare DOI: `10.6084/m9.figshare.28761062.v1`
- License: CC BY
- Archive: `external-data/wang-2025/dataset-and-code.zip`
- Archive SHA-256: `F8E6F3A805FEF64F92A428DA0795E5EEF5E0D6CAF402E3B32FC214F7F9571480`
- The archive contains `dataset.xlsx`, equation code, model code, and figure code.
- The archive workbook SHA-256 exactly matches the protected raw workbook:
  `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`
- The workbook has 1,336 rows and 30 columns.

### Gibson et al. 2015

- DOI: `10.1016/j.micromeso.2015.01.044`
- Crossref metadata resolved.
- Existing accepted manuscript and exact extracted locations remain documented.
- Exact available evidence: Tables 1, 4, and 5; Figures 8 and 10; manuscript text/pages 7, 16, 23, and 31.
- This evidence is laboratory TGA/cyclic evidence, not industrial process design evidence.

## Scientific dataset catalogue

Created:

- `docs/SCIENTIFIC_DATA_CATALOGUE.csv`
- `docs/EQUATION_AND_CORRELATION_REGISTER.csv`
- `docs/REFERENCES.md`
- `docs/parameters_registry.csv`
- `external-data/SOURCE_ACCESS_LOG.csv`

The catalogue distinguishes archive match, bibliographic metadata, verified primary-source values, and source-code provenance. Formula-derived and unresolved records remain excluded or marked blocked.

## Adsorption science implemented

- Langmuir isotherm
- Freundlich isotherm
- Clausius-Clapeyron temperature/pressure screening
- Dual-exponential kinetics
- Ergun pressure-drop screening

All implemented calculations require explicit inputs and source provenance. Unsupported extrapolation, kinetics validity, breakthrough validity, and pressure-drop certification are clearly limited.

## Engineering and process design

The platform includes:

- Feed gas composition and mass/molar flow
- CO2 capture and recovery
- Working capacity and inventory
- Cycle, sensible duty, and preliminary equipment sizing
- Carbon accounting
- TEA
- Sensitivity
- SLSQP constrained optimization
- Capture-versus-energy grid Pareto analysis
- Scenario persistence and exports

No dynamic breakthrough model, validated pressure-drop equipment model, pressure-vessel certification, or industrial vendor sizing is invented.

## ML

- Reproducible 5-fold DOI-grouped exploratory training
- Dummy, Ridge, Random Forest, HistGradientBoosting, SVR, MLP, and XGBoost
- Real grouped-CV metrics and XGBoost artifacts
- Primary scientific cohort remains blocked
- Exploratory model remains unmistakably labeled and unavailable for approved engineering use

## Platform

- Authentication and project ownership
- Scientific foundation
- Dataset, process, optimization, carbon, TEA, and report workflows
- Exploratory prediction API and frontend
- Adsorption science API and frontend controls
- Pareto API and frontend controls
- Health and readiness endpoints
- Docker deployment
- Installation, deployment, user guide, and release checklist

## Independent validation commands

- Backend: full suite passed — 117 tests
- Frontend: full test suite passed — 20 tests
- Frontend production build passed
- Python compilation passed
- Migration head/current/check passed at `20261130_10`; no new upgrade operations
- Protected SHA-256 verification passed

## External measurements still required

- Source-by-source target endpoint and record mapping for all candidate ML rows
- Verified isotherm parameters and uncertainty
- Breakthrough and mass-transfer curves
- Humidity and competing-gas equilibrium data
- Regeneration enthalpy and desorption kinetics
- Pressure-drop geometry and equipment vendor specifications
- Industrial safety factors and pressure-vessel design evidence
- Utility, emission-factor, and economic inputs

No real experiment or unavailable proprietary measurement is represented as complete.

