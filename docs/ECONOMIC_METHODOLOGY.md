# Economic Methodology

## Implemented support

The economics run provides simple constant-cash-flow NPV and payback screening.

`NPV = -CAPEX + sum_t[annual net cash flow / (1 + discount rate)^t]`

Payback is the interpolated point where cumulative annual net cash flow recovers initial CAPEX.

## Required inputs

- CAPEX
- Annual OPEX
- Energy/utility cost
- Adsorbent replacement cost
- Maintenance cost
- Labor cost
- Annual net cash flow
- Project lifetime in whole years
- Discount rate fraction

Every monetary input must include value, currency, cost basis, date, and source. All entered currencies must match.

CO2 transport, utilization, storage, revenue, incentives, and carbon-price inputs are optional but, when supplied, require the same complete metadata.

## Limitations

The method does not model tax, depreciation, inflation, financing, escalation, working capital, or equipment-cost correlations. It is screening only and is blocked unless all required traceable inputs are present.
