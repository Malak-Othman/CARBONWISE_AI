# Emissions Methodology

## Implemented support

The emissions run calculates indirect energy emissions only:

`indirect emissions (kg CO2/s) = energy consumption (kWh/s) * emission factor (kg CO2/kWh)`

Supported energy rates are `kWh/s` and `kWh/h`.

## Required metadata

Energy consumption and the emission factor must include:

- Numeric value
- Unit
- Source or source reference

The factor must be applicable to the stated system boundary and time basis.

## Scope

No direct, lifecycle, grid, or scope 3 database is assumed. Residual direct emissions remain a separate process-boundary result. Missing factors and unsupported units return `BLOCKED`.
