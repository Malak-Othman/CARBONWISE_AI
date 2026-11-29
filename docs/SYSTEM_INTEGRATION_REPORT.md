# System Integration Report

## Integrated workflow

1. Overview
2. Dataset Explorer
3. AI Material Lab
4. Process Designer
5. Capture Optimizer
6. Pilot Plant (explicit blocked state)
7. Carbon Impact
8. Investment Center
9. Scenario Comparison
10. Reports Center

## Shared state

Pages use account-owned projects and project-specific scenario records. Scenario calculations are retrieved by project and scenario ownership. Calculation history remains tied to the `calculation_runs` table and includes input hash, version, method, assumptions, sources, missing inputs, warnings, and results.

## Loading and incomplete states

The integration displays project and scenario empty states, loading states, API errors, blocked calculation states, missing inputs, and incomplete reports. It does not substitute placeholder engineering values.

## Isolation

FastAPI ownership checks require project ownership and scenario/project matching. Cross-project and cross-owner IDs return not found or forbidden according to existing API behavior.
