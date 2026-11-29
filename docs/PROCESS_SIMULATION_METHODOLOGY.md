# Process Simulation Methodology

## Status

Master Prompt 2 provides a preliminary engineering calculation foundation. It does not implement a rigorous steady-state flowsheet simulator or a dynamic process model.

## Implemented method

- Input snapshots are taken from owner-scoped Process Designer scenarios.
- The system evaluates a steady-state component mass-accounting boundary.
- Component inputs must be explicit mass fractions or weight percentages.
- Total gas flow must use a supported mass/time unit.
- A supported run is versioned and immutable in `calculation_runs`.

## Explicitly blocked

- Energy balances require enthalpy/heat-capacity data, reference states, boundary definitions, heat loss/duty information, and a documented method.
- Equipment sizing requires geometry, fluid properties, a sourced sizing method, and design factors.
- Dynamic simulation is deferred.
- Carbon accounting, emissions impact, economics, and optimization are out of scope.

## No scientific bypass

No equilibrium capacity, material prediction, missing unit, missing composition basis, or capture fraction is inferred. Unsupported units and negative/physically impossible values return blocked states.
