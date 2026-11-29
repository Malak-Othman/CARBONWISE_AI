# Preliminary Equipment Sizing

## Status: intentionally blocked

Preliminary equipment sizing is not implemented. It requires a documented sizing boundary and sourced methods for the selected equipment type.

## Required future inputs

- Equipment type and configuration
- Geometry or characteristic dimensions
- Gas/liquid/solid properties
- Flow and operating conditions
- Pressure-drop or transport constraint
- Applicable sourced design correlation
- Validity range
- Design margin and its source
- Assumptions and uncertainty

## Missing-data behavior

`equipment_sizing` requests return `status: blocked` with explicit missing input categories. No arbitrary design factors or sizes are generated.
