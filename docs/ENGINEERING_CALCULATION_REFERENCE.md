# Engineering Calculation Reference

## Mass balance

For total mass flow `F` and component mass fraction `w_i`:

- `m_i = F * w_i`
- Component mass fraction sum must equal `1.0` within `0.000001`.
- Supported flow units: kg/s, kg/min, kg/h, g/s, t/h.

Declared mole/volume fractions are accepted in mol/mol, mol%, vol%, and ppmv. Volume fractions are treated as mole fractions only for the same gas phase and stated wet/dry basis. They must close to `1.0` within `0.000001`.

When explicit molar masses `M_i` are supplied in kg/kmol or g/mol, mole fractions are converted to mass fractions using:

- `mean_molecular_weight = sum(y_i * M_i)`
- `w_i = y_i * M_i / mean_molecular_weight`

- `molar_basis_i = w_i / M_i`
- mole fraction `y_i = molar_basis_i / sum(molar_basis_i)`
- `total kmol/s = F kg/s * sum(molar_basis_i kmol/kg)`

No molecular weight is inferred. A missing or invalid component molecular weight blocks mole/volume-to-mass conversion.

Normal-volume flow units (`Nm3/s`, `Nm3/min`, `Nm3/h`, and `Nm3/hour`) are converted with the ideal-gas equation and require explicit absolute reference pressure, reference temperature, and every component molecular weight. The gas's operating temperature and pressure are not substituted for the normal-volume reference conditions. Gauge pressure and unspecified reference conditions are unsupported.

Every conversion result retains the input value and unit, converted value and unit, reference state, and method. Workbook values are not converted merely because their units appear familiar.

## CO2 capture

- Inlet `CO2 = F * w_CO2`
- Captured `= inlet * capture_fraction`
- Outlet `= inlet - captured`
- Closure `= abs((captured + outlet) - inlet)`, tolerance `0.000001 kg/s`

The capture fraction accepts fractions or percentages only. CO2 product purity is calculated only when the product composition is explicitly supplied.

## Adsorbent

- Working capacity `= adsorption_capacity - regeneration_capacity`
- Both capacities must use the same explicitly stated unit.
- Inventory `= captured_CO2_kg/s * cycle_time_s / working_capacity_kg_CO2/kg_adsorbent`
- Cycle-average degradation `= (initial_capacity - final_capacity) / initial_capacity`

## Energy

Sensible duty:

`Q(kW) = mass_flow(kg/s) * cp(kJ/kg-K) * deltaT(K)`

Specific energy:

`MJ/t CO2 = Q(kW) * 3600 / (captured_t_CO2/h * 1000)`

The energy calculation requires explicit boundary, reference states, duty method, mass flow, heat capacity, and temperature change.

Phase 3 energy accounting also accepts explicit specific electricity (kWh/t CO2 captured) and specific thermal duty (MJ or GJ/t CO2 captured). It multiplies these only by the calculated captured-CO2 tonne/hour rate. Utility prices must include their currency and a supported denominator (kWh, MWh, or GJ); energy-denominator conversion uses `1 MWh = 1000 kWh` and `1 GJ = 277.777... kWh`. Original price values and conversion results are retained. Currency conversion is not performed.

## Preliminary equipment sizing

- Adsorption column area `= volumetric_flow / superficial_velocity`
- Column diameter `= sqrt(4A/pi)`
- Heat-exchanger area `= duty(W) / (U(W/m2-K) * deltaT(K))`
- Preliminary compressor power `= flow(m3/s) * pressure_difference(Pa) / efficiency`
- Preliminary pump power `= rho*g*head*flow/efficiency`

These equations do not constitute final mechanical design.

## Process run

The executable workflow executes composition validation, component mass balance, CO2 capture, and a balance closure check. The model scope is steady-state material accounting only.

## Excel cement benchmark industrial case

The Process Designer's **Excel cement benchmark** calculation loads `industrial_data/CO2_Capture_Verified_Benchmark_Data (1).xlsx` read-only and records the workbook SHA-256 with the persisted calculation result. Workbook measurements, engineering assumptions, benchmark values, classifications, units, worksheet names, and source conditions remain separate from computed values and warnings.

- The workbook is the sole active cement reference case.
- `Nm3` is interpreted using the normal conditions stated by the worksheet.
- Captured and residual CO2 are calculated by target fraction.
- Workbook benchmark equipment, energy, and financial values are retained without forcing agreement with separately calculated values.

This case is preliminary mass accounting, not a validated capture-process design, emissions certification, or performance guarantee.
