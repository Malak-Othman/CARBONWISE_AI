# Energy Balance Methodology

## Status: intentionally blocked

No energy-balance equation is numerically implemented in Master Prompt 2 because the project does not contain sufficiently sourced enthalpy/heat-capacity data, enthalpy reference states, boundary temperatures, heat-loss or efficiency methods, or duty definitions.

## Required future inputs

- Defined system boundary
- Inlet and outlet states
- Temperature and pressure bases
- Heat-capacity or enthalpy source and applicability
- Reference states
- Heat duty and heat-loss terms
- Assumptions and uncertainty

## Missing-data behavior

`energy_balance` requests return `status: blocked` with explicit missing input categories. The API does not use arbitrary constants or fabricate an energy duty.
