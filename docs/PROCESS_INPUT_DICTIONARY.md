# Process Input Dictionary

## Industry and source

| Field | Meaning | Missing-data behavior |
|---|---|---|
| `industry_code` | One of the seven registered categories | Required to create a source, stream, reference case, configuration linkage, or scenario |
| `source_name` | User-supplied plant/source label | Never generated from industry |
| `source_category` | User-supplied source classification | No category is assumed |
| `location`, `operator` | Optional source metadata | Null when unavailable |
| `metadata_values` | Optional structured source details | No inferred values |

## Gas composition

Each component is a separate record with `component_code`, original `value` text, `unit`, optional `unit_source`, data classification, verification status, and optional source reference. The user-facing template includes CO2, N2, O2, H2O, SOx, NOx, and particulates. No component is prepopulated. Values must be finite and non-negative; a supplied value without an original unit is rejected. Missing components and units without a recorded source are reported.

`composition_basis` is `wet`, `dry`, or `unknown`. A value reported as a fraction is not converted into pressure. The implementation does not renormalize composition values.

## Flow and operating conditions

Each numeric input is stored as supplied text with its unit, optional unit source and basis, classification, status, and source reference:

- gas flow rate;
- flow reference temperature and flow reference pressure;
- operating temperature;
- total pressure;
- CO2 partial pressure;
- humidity;
- wet/dry basis.

Total pressure and CO2 partial pressure are distinct fields. No derivation occurs. When both values use the exact same unit, the UI/API warns if the partial pressure exceeds total pressure; values in differing units are not compared. Flow reference conditions are not assumed from the operating conditions.

## Literature and material inputs

Literature parameters retain reported value/unit and unit source, definition/basis, source DOI/URL/citation/location, experimental conditions, classification/status, applicability, uncertainty, and limitations. Material properties reuse Material Lab's existing value/unit-source/provenance model.

## Configuration and scenario

Configurations record a technology code, user-defined name, optional adsorber type, cycle metadata, typed operating-condition entries with value/unit/unit-source metadata, and classification. Scenario snapshots reference the chosen industry, source, gas stream or literature case, technology, configuration, material, and user-entered overrides/notes.

Scenario validation reports missing fields and warnings. It does not claim that a process is valid or calculate mass/energy, capture, emissions, productivity, cost, or optimization outputs.
