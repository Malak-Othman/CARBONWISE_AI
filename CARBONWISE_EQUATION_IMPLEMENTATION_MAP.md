# CARBONWISE Equation Implementation Map

## Current supported trace

The verified ideal-gas relationship is wired into the existing engineering
calculation path; it is not a disconnected equation demo:

1. `backend/app/services/engineering.py::calculate_molar_balance` computes
   molar flow only from a volumetric flow, explicit reference temperature,
   and absolute reference pressure.
2. Its method payload identifies `EQ-GAS-IDEAL-001` and version `1.0.0`.
3. `backend/app/api/engineering.py::run_calculation` resolves that ID against
   the normalized equation/source tables and stores the full equation record
   inside the persisted `CalculationRun.method` JSON alongside the actual
   result.
4. `GET /api/engineering-equations` exposes catalog entries. Process Designer
   loads the catalog and displays formula, purpose, applicability, limitations,
   validation state and source reference. The matching calculation panel also
   expands the full variable, input/output, workflow, assumption, validity,
   implementation and source details next to its output.
5. If an equation ID is referenced by a calculation but is absent from the
   catalog, the API preserves the calculation but adds an explicit warning;
   it does not invent source metadata.

The imported equation record does not make all use cases of the ideal-gas law
valid: its stated reference conditions, wet/dry basis, absolute pressure and
ideal-gas assumption remain required.

## Source-verified but blocked record

`EQ-HFMC-CONTINUITY-001` is registered against the 2024 aqueous-MEA
hollow-fiber membrane-contactor CFD paper and is returned by the equation
catalog endpoint. It has no implementation function. CARBONWISE currently has
no transient spatial CFD solver, so this record is not attached as the
calculation equation for a steady-state mass-balance result and is not
executed. Its status remains `SOURCE_VERIFIED` plus `BLOCKED`.

The same inspected paper contributes two additional records:
`EQ-HFMC-SPECIES-TRANSPORT-001` (Equation (9)) and
`EQ-HFMC-REMOVAL-EFFICIENCY-001` (Equation (14)). Both are returned by the
catalog endpoint but remain blocked: CARBONWISE has no corresponding HFMC
spatial process model. Equation (14) is a concentration-removal metric, not a
component mass-flow capture rate.

## Persistence

Migration `20261204_16_engineering_equation_catalog` creates:

- `engineering_equation_sources`: source identity and retrieval status.
- `engineering_equation_records`: formula, variables, units, workflow stages,
  applicability, assumptions, validity, limitations, implementation and
  verification metadata.
- `engineering_equation_source_links`: many-to-many equation/source records
  with exact source location and independent-validation status.

The repeat-safe `register_builtin_equation_catalog` importer inserts missing
primary-key records and source links without overwriting existing reviewed
rows. It is available as:

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.import_engineering_equations
```

Run only after the migration has been authorized and applied to the intended
database. In this task, both schema migration and importer were exercised only
against a temporary SQLite test database; no configured application database
was connected to or modified.

## Evidence and validation map

| Equation | Source evidence | Implementation | Tests/status | Not established |
|---|---|---|---|---|
| `EQ-GAS-IDEAL-001` | OpenStax *Chemistry 2e*, Section 9.2 and Example 9.9 inspected | `calculate_molar_balance` | Source-example numerical test; isolated registration and duplicate-import test; frontend type-check/build | Real-gas validity, separation performance, process design, or plant-specific reference-state correctness |
| `EQ-HFMC-CONTINUITY-001` | Bozonc et al. (2024), Eq. (1) in Section 2.1 inspected in full-text XML | None | Registered as `SOURCE_VERIFIED`, `BLOCKED` | CFD discretization, model replication, independent numerical validation, equipment sizing |
| `EQ-HFMC-SPECIES-TRANSPORT-001` | Bozonc et al. (2024), Eq. (9) in Section 2.5 inspected in full-text XML | None | Registered as `SOURCE_VERIFIED`, `BLOCKED` | Spatial solver, reaction-rate model, independent numerical validation |
| `EQ-HFMC-REMOVAL-EFFICIENCY-001` | Bozonc et al. (2024), Eq. (14) inspected in full-text XML | None | Registered as `SOURCE_VERIFIED`, `BLOCKED` | HFMC performance model and source-data reproduction; not component-flow capture |

## Remaining code-level work

- Add each source-verified equation to the normalized registry only after
  inspecting its actual source expression, units, assumptions, range and
  original calibration evidence.
- Associate IDs/versions with calculation outputs only where that exact
  equation is executed or explicitly cited as context; do not attach a
  generic equation to a different process model.
- Add source-example or independent benchmark tests for each implementation.
  Software regression tests alone do not prove scientific validity.
- Keep missing inputs and unsupported technology models explicitly blocked.
- Preserve equation/source history by versioning changed formulas rather than
  mutating an already-reviewed record in place.

## Validation executed in this increment

- Backend: focused ideal-gas equation test and full isolated migration/import
  test passed.
- Frontend: 45 tests passed; TypeScript check and Vite production build passed.
- No migration or catalog import was run on an application database.
- The Vite build continues to warn about existing output chunks larger than
  500 kB; no bundle-splitting change was part of this engineering task.
