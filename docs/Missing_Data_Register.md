# Missing Data Register

This register identifies data absent from the Cement Benchmark workbook or not sufficiently qualified for construction-ready design.

| Missing parameter | Unit | Affected module | Current status | Why needed | Default handling |
|---|---|---|---|---|---|
| Vendor adsorption isotherm | mol/kg vs pressure | Adsorption model | Missing | Working capacity and breakthrough | Preliminary 2.5 mol/kg assumption |
| Bed superficial velocity | m/s | Adsorber sizing | Missing | Area and diameter | 1.0 m/s conceptual assumption |
| Bed height | m | Adsorber sizing | Missing | Volume and inventory | 4.0 m conceptual assumption |
| Heat-transfer coefficient | W/m2-K | Heat exchanger sizing | Missing | Required heat-exchanger area | Pending source-qualified design factor |
| Pressure drop allowance | kPa | Blower/compressor sizing | Missing | Duty and equipment selection | Preliminary model output only |
| Electricity emission factor | kg CO2/kWh | Carbon impact | Supplemented | Indirect electricity emissions | 0.386 kg CO2/kWh engineering assumption |
| Electricity price | USD/kWh | TEA | Supplemented | Annual electricity cost | 0.10 USD/kWh engineering assumption |
| Heating price | USD/GJ | TEA | Supplemented | Annual thermal cost | 5.00 USD/GJ engineering assumption |
| Installed CAPEX | USD | TEA | Supplemented | Annualized capital cost | 150,000,000 USD conceptual assumption |
| Annual fixed OPEX | USD/year | TEA | Supplemented | Annual operating cost | 6,000,000 USD/year assumption |
| Pilot hydraulic performance | dimensionless | Pilot plant | Missing | Scale-up prediction | 0.5%-2% capacity sensitivity only |
| Pilot breakthrough curve | time/composition | Pilot plant | Missing | Bed validity | No validated pilot performance claimed |
| Sorbent degradation | capacity/cycle | Material qualification | Missing | Replacement interval | No degradation model claimed |
| Heat-exchanger area | m2 | Equipment sizing | Missing | Equipment count and cost | Illustrative geometry only |
| CO2 product purity | mol/mol | Compression/product | Partially derived | Product specification | Preliminary 95 mol/mol TSA assumption |

## Mapping to original workbook

- Supply verified worksheet rows and source references for each missing value before commercial or construction use.
- Keep these values in separate supplementary records; do not overwrite the uploaded workbook.
