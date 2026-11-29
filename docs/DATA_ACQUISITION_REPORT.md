# Data Acquisition Report

## Audit

All eight acquisition templates were present and header-only before this acquisition task. No acquisition-template data rows existed. The project data folders contained only the protected research workbook and processed datasets. No `external-data` directory existed.

## Sources accessed

1. Gibson et al. 2015 accepted-author manuscript, DOI `10.1016/j.micromeso.2015.01.044`
   - Primary source inspected and text extracted.
   - Downloaded PDF retained at `external-data/gibson-2015/The_effect_of_pore_structure_on_the_CO2_adsorption_efficiency_of_polyamine_impregnated_porous_carbons_UoE_Pure_2.pdf`.
   - SHA-256: `2B851D199EB57C05BEB741C2F482EE6E42CA3DB16ACF63F9D41C1A15F498C90E`.
2. IEA cement-sector web information
   - Sector overview accessed, but no exact flue-gas composition table was confirmed. Not used for numerical process values.
3. Scholes et al. 2014 cement-kiln membrane article
   - DOI and bibliographic/repository metadata accessed. Full text was blocked or unavailable in this session. No composition values were extracted.
4. Miao et al. 2023 Wiley PEI/DEA study
   - DOI and landing page were identified, but direct source access was blocked and no exact table/page value was extracted. All findings remain unverified.

## Downloaded datasets

- One primary-source PDF was downloaded.
- No industrial numerical dataset was downloaded because exact full-text/primary-source plant composition could not be confirmed.
- No economic dataset or cost records were downloaded.

## Populated templates

| Template | Records added | Verification |
|---|---:|---|
| `capture_technologies.csv` | 1 | Literature Data / Verified primary-source match |
| `flue_gas_composition.csv` | 1 | Laboratory TGA gas condition; Verified |
| `industrial_source_metadata.csv` | 0 | No industrial plant source verified |
| `operating_conditions.csv` | 5 | Verified for exact Gibson 2015 conditions |
| `process_configurations.csv` | 1 | Verified experimental TGA cycle metadata |
| `sorbent_properties.csv` | 5 | Verified exact Table 1/Table 5 values |
| `energy_and_emissions.csv` | 3 | Verified exact Table 4 adsorption heats |
| `economic_inputs.csv` | 0 | No reliable cost values obtained |

## Exact verified numerical values

- `meso-AC-TETA(30)`: BET 274 m2/g; total pore volume 0.46 cc/g; 5-hour CO2 capacity 1.15 mmol/g.
- `meso-AC-TETA(50)`: 5-hour first-run CO2 capacity 1.67 mmol/g; second run 1.33 mmol/g.
- `meso-AC-PEI600(100)`: cyclic TGA CO2 uptake 1.22 mmol/g over four adsorption/desorption cycles.
- CO2 partial pressure: 0.1 bar; He partial pressure: 0.9 bar; temperature: 75 C.
- TGA initial helium flow: 50 cm3/min; adsorption mixture: 5 cm3/min CO2 plus 45 cm3/min He.
- Adsorption heat: meso-AC-PEI600(100) 92.5 kJ/mol; meso-AC-TETA(30) 87.8 kJ/mol; meso-AC-TETA(50) 91.2 kJ/mol.
- Cyclic experiment: 16 h total, 4 adsorption and 4 desorption steps.

## Protected data

No protected Wang workbook or processed derivative was modified. Hashes remain unchanged.

## Integration and validation

- Added `POST /api/process/projects/{project_id}/acquisition/import` to validate exact acquisition CSV headers and import supported existing record types.
- Imported literature values start unverified in database records until the evidence-gated scientific reviewer workflow is applied; exact template source-status metadata is retained.
- No schema migration was required.
- Focused acquisition/process/migration tests: 21 passed.
- Full SQLite backend suite: 56 passed.
- PostgreSQL integration: 6 passed.
- Frontend tests: 11 passed.
- Production build: passed.
- Alembic: `20261125_05 (head)`; no schema drift.
- Backend `/health`: `{"status":"ok"}`.
- Frontend HTTP: 200.

## Exact files created or modified

Created:
- `external-data/SOURCE_ACCESS_LOG.csv`
- `external-data/gibson-2015/The_effect_of_pore_structure_on_the_CO2_adsorption_efficiency_of_polyamine_impregnated_porous_carbons_UoE_Pure_2.pdf`
- `external-data/gibson-2015/manuscript.txt`
- `backend/app/services/acquisition.py`
- `docs/DATA_ACQUISITION_REPORT.md`
- `docs/SOURCE_VERIFICATION_REPORT.md`
- `docs/REFERENCE_CASES_REPORT.md`
- `docs/MISSING_PROCESS_DATA_REPORT.md`

Modified:
- `backend/app/api/process_design.py`
- `backend/app/schemas/process_design.py`
- `backend/tests/test_process_design.py`
- `docs/API.md`
- `docs/PROCESS_DATA_ACQUISITION_PLAN.md`
- `docs/MISSING_PROCESS_INPUT_REGISTER.md`
- `docs/REFERENCES.md`
- `docs/parameters_registry.csv`
- `templates/capture_technologies.csv`
- `templates/economic_inputs.csv`
- `templates/energy_and_emissions.csv`
- `templates/flue_gas_composition.csv`
- `templates/industrial_source_metadata.csv`
- `templates/operating_conditions.csv`
- `templates/process_configurations.csv`
- `templates/sorbent_properties.csv`

## Remaining blockers

- No exact industrial flue-gas composition was acquired.
- No reliable economic or cost records were acquired.
- No pilot plant scale regeneration, pressure-drop, inventory, or complete energy data was acquired.
- Wiley, cement-paper, and other source attempts remain unverified or inaccessible.
- ML readiness remains unchanged and process/equipment/optimization calculations remain blocked where supporting equations and data are unavailable.
