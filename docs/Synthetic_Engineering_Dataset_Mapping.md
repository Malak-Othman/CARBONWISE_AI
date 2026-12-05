# Synthetic Engineering Dataset Import Mapping

The upcoming external synthetic dataset is imported through
`POST /api/synthetic-datasets/validate`. The endpoint is read-only and does not
write to the live database.

## Domains

| Domain | Existing CARBONWISE mapping |
|---|---|
| `plant` | Project/source metadata and industrial operating basis |
| `flue_gas` | Gas stream composition and feed conditions |
| `technology` | Capture technology registry and screening candidates |
| `material` | Material record and evidence/qualification properties |
| `operating_conditions` | Process scenario and model inputs |
| `mass_energy_balance` | Engineering model and process synthesis streams |
| `correlations` | Equation/catalog/model applicability inputs |
| `equipment` | Process synthesis equipment and preliminary sizing |
| `utilities` | Phase 3 energy and utility calculations |
| `environment` | Carbon accounting factors and boundary data |
| `economics` | Phase 3 TEA and financial outputs |
| `scenarios` | Conservative, base, and optimistic scenario snapshots |
| `optimization` | Bounds, constraints, objectives and candidate sets |
| `pilot` | Pilot scale factor and scale-up assumptions |

## Classification rules

- `EXPERIMENTAL`: source-identified measured result.
- `LITERATURE`: source-identified published value.
- `USER_INPUT`: user-entered project value.
- `ASSUMED_SYNTHETIC`: author-created placeholder or design assumption.
- `CALCULATED_FROM_ASSUMPTIONS`: value derived from another assumption.

Every record requires:

- `parameter`
- numeric `value`
- explicit `unit`
- `data_classification`

Optional provenance fields:

- `conditions`
- `source`
- `assumption_rationale`
- `applicable_model`
- `confidence`
