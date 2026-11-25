# Industry and Source Architecture

## Scope

The Master Prompt 1 data foundation adds project-scoped registries and scenario inputs. The industry registry contains only the seven labels supplied for this milestone:

| Code | Display label |
|---|---|
| `steel` | Steel |
| `cement` | Cement |
| `natural_gas` | Natural Gas |
| `coal_power` | Coal Power |
| `refinery_petrochemical` | Refinery/Petrochemical |
| `chemical_industry` | Chemical Industry |
| `other_custom` | Other/Custom |

These are classifications, not populated reference cases or assertions about typical industrial conditions.

## Data domains

- **Industry registry:** global, read-only category labels seeded by the additive database migration.
- **Emission sources:** user-entered records owned by a project. A project may contain multiple sources in one industry; source category, location, operator, optional metadata, classification, status, and supplied reference remain separate fields.
- **Gas streams:** multiple records per project/source/industry. Component values and original units are stored as supplied. Wet/dry basis, flow reference conditions, temperature, total pressure, CO2 partial pressure, and humidity are separate fields.
- **Literature reference cases:** user-entered project records. No literature cases or benchmark values are pre-seeded. A DOI, URL, citation, or abstract alone is not source verification.
- **Capture technologies:** one registry label records the initial scope, amine-impregnated solid adsorbents. Project users may add project-scoped technology labels. These labels include no capture-performance data.
- **Process configurations:** project-owned descriptions linked to a technology, with optional adsorber type, cycle metadata, and operating-condition metadata. Empty or missing fields are not defaulted.
- **Materials:** existing project-scoped Material Lab records are reused. The Process Designer references these records rather than creating duplicate material tables.
- **Scenarios:** saved, project-owned input snapshots. Scenario comparisons show recorded inputs and missing-input warnings only.

## Ownership and lineage

Every project record is filtered by the authenticated owner and project. A linked record from another project or owner is treated as not found. Built-in registry entries are read-only; user-created technologies are scoped to their creating project.

When a gas stream is imported from an uploaded dataset, the user selects a processed version, source row, explicit column mapping, and original unit. The gas stream retains dataset ID, processed-version ID, source row, source filename, and source SHA-256. Formula cells are rejected for this use. The original upload is not modified.

## Scientific boundary

Data classification and verification status are independent metadata. Source verification is performed by an assigned reviewer using evidence from the original source; the application does not retrieve metadata and call it verification. No missing units, plant cases, or literature values are inferred. Process calculations, carbon accounting, optimization, and economics are outside this milestone.
