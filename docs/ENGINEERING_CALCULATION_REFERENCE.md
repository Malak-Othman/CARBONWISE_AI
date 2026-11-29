# Engineering Calculation Reference

## Mass balance

For total mass flow `F` and component mass fraction `w_i`:

- `m_i = F * w_i`
- Component mass fraction sum must equal `1.0` within `0.000001`.
- Supported flow units: kg/s, kg/min, kg/h, g/s, t/h.

When explicit molar masses `M_i` are supplied in kg/kmol or g/mol:

- `molar_basis_i = w_i / M_i`
- mole fraction `y_i = molar_basis_i / sum(molar_basis_i)`
- `total kmol/s = F kg/s * sum(molar_basis_i kmol/kg)`

No molecular weight is inferred.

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

## Preliminary equipment sizing

- Adsorption column area `= volumetric_flow / superficial_velocity`
- Column diameter `= sqrt(4A/pi)`
- Heat-exchanger area `= duty(W) / (U(W/m2-K) * deltaT(K))`
- Preliminary compressor power `= flow(m3/s) * pressure_difference(Pa) / efficiency`
- Preliminary pump power `= rho*g*head*flow/efficiency`

These equations do not constitute final mechanical design.

## Process run

The executable workflow executes composition validation, component mass balance, CO2 capture, and a balance closure check. The model scope is steady-state material accounting only.
