# Process Data Acquisition Plan

## Acquisition principles

1. Keep each project source, gas stream, literature case, material, configuration, and scenario as a separate record.
2. Record an original value and unit only when supplied. Preserve reported text and its classification.
3. Keep experimental observations, literature data, user inputs, estimates, assumptions, and model predictions distinguishable.
4. Record source DOI/URL, citation, page/table/figure, parameter definition, basis, experimental conditions, applicability, uncertainty, and limitations where applicable.
5. Unknown or absent information stays missing. Do not infer units, measurement conditions, gas basis, total pressure, or endpoint definitions.
6. Structural validity of an uploaded file does not establish scientific validity.

## Recommended workflow

1. Create or select an owned project and choose one of the registered industry labels.
2. Add one or more emission sources using the source metadata template.
3. Upload a CSV/XLSX file through Dataset Explorer or enter a gas stream manually.
4. For an upload, create a processing version with explicit column mappings. Return to Process Designer, choose a source row, map columns to gas components/conditions, and state original units.
5. Add a literature reference only with available source metadata. Leave it unverified until an assigned reviewer checks the original source and records a note.
6. Reuse an existing project material or add one through Material Lab.
7. Record a project technology/configuration and save a scenario draft.
8. Review missing inputs, structural warnings, and evidence status before comparing scenarios.

## Reusable templates

The `templates/` directory contains CSV acquisition schemas:

- `industrial_source_metadata.csv`
- `flue_gas_composition.csv`
- `sorbent_properties.csv`
- `capture_technologies.csv`
- `process_configurations.csv`
- `operating_conditions.csv`
- `energy_and_emissions.csv`
- `economic_inputs.csv`

Templates have not been expanded with fabricated values. Source-inspected Gibson 2015 laboratory values now populate capture technology, flue-gas condition, sorbent property, operating condition, process configuration, and energy/emissions templates. Industrial source metadata and economic input templates remain header-only. Importing a template creates existing project record types only where supported and does not establish scientific readiness.

## Follow-up before scientific use

Define project-specific sampling plans, source-system exports, measurement methods, reference conditions, uncertainty methods, and reviewer procedures with qualified domain experts. No universal industry composition or operating setpoint is supplied by this implementation.
