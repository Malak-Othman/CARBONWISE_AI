# Carbon Accounting Methodology

## Implemented support

Carbon accounting consumes the existing CO2 capture mass result and requires explicit carbon-boundary inputs:

- CO2 entering the process
- CO2 captured
- Permanent-storage fraction
- Recovered/utilized fraction
- Residual direct emissions
- Indirect emissions
- Baseline reference

Captured CO2 is never assumed to be stored or avoided. Permanent storage and recovered/utilized fractions are separate, mutually exclusive allocations and must sum to no more than 1.

## Equation

`net avoided CO2 = baseline reference - residual direct emissions - indirect energy emissions`

The residual direct component is the outlet CO2 mass flow from the existing capture calculation. Indirect emissions require an explicit energy use and emission factor.

## Required inputs

- A closed Master Prompt 2 CO2 capture result
- Explicit permanent-storage fraction with unit and source
- Explicit recovered/utilized fraction with unit and source
- Baseline reference in `kg CO2/s` with source
- Energy consumption and source
- Emission factor in `kg CO2/kWh` with source

## Blocking behavior

Missing values, missing evidence metadata, unsupported units, or overlapping allocations return `BLOCKED`. Permanently stored CO2 and utilized CO2 are not claimed without explicit evidence.
