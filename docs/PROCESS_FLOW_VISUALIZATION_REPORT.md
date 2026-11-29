# Process Flow Visualization Report

## Data source

The process-flow view reads the project-owned visualization snapshot. It uses persisted `mass_balance`, `co2_capture`, `energy_balance`, and `equipment_sizing` runs from the existing calculation-run API.

## Representation

The 2D view presents:

- Feed gas
- Adsorber
- CO2 capture
- Treated gas
- Regenerator
- CO2-rich outlet

Values are shown only when the corresponding ready run contains a known scalar. Missing values are explicitly labeled unavailable.

## 3D representation

The Three.js scene is lazy-loaded and uses a schematic adsorber, regenerator, heat exchanger, and conceptual stream. It supports rotate, zoom, pan, pointer selection, reset camera, and equipment/stream visibility toggles.

There is no dynamic process model, final geometry, pressure drop, validated duty, or equipment performance claim.
