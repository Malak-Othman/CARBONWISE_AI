# Mass Balance Methodology

## Component mass balance

For each component `i`:

`m_dot_i = m_dot_gas * x_i`

where `x_i` is an explicitly supplied mass fraction. Weight percentages are divided by 100 only as exact percentage conversion.

Supported gas-flow units are `kg/s`, `kg/min`, `kg/h`, `g/s`, and `t/h`. Unsupported units are blocked.

Closure is:

`abs(sum(x_i) - 1) <= 0.000001`

## CO2 calculation

With an explicit capture fraction `f_CO2` supplied as a fraction or percentage:

`captured_CO2 = inlet_CO2 * f_CO2`

`outlet_CO2 = inlet_CO2 - captured_CO2`

The result is a single-pass mass-accounting estimate. It is not a validated capture-technology performance claim.

## Required inputs

- Gas-stream selection
- Dry or wet composition basis
- Component mass fractions or weight percentages
- Positive total gas mass flow
- For CO2 recovery, an explicit capture fraction

## Blocked behavior

Missing values, negative values, unsupported units, unclosed fractions, unknown basis, missing CO2, or missing capture fraction produce explicit blocked/missing-input reports.
