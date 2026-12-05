# CARBONWISE engineering equations and references

This document lists equations that are implemented by CARBONWISE. Conventional engineering equations use "Reference requires verification" where the workbook or code does not provide an exact textbook/standard citation.

## 1. CO2 mass balance and annual emissions

**Purpose:** Compute hourly and annual inlet, captured and residual CO2.

**Equation**

\[
\dot m_{captured}=\dot m_{CO2,in}\eta_{capture}
\]
\[
\dot m_{residual}=\dot m_{CO2,in}-\dot m_{captured}
\]
\[
m_{annual,captured}=m_{annual,in}\eta_{capture}
\]

- \(\dot m_{CO2,in}\): inlet CO2 mass flow, kg/h
- \(\eta_{capture}\): capture fraction, dimensionless
- \(\dot m_{captured}\), \(\dot m_{residual}\): kg/h
- \(m_{annual}\): tonne/year

**Assumptions:** Steady state; workbook hourly CO2 and annual CO2 are retained separately; no co-capture or losses are invented.

**Reference:** Conventional material balance. Workbook basis in `3_Plant_&_Flue_Gas`, items 3.4 and 3.9.

**Implemented by:** `calculate_cement_benchmark_case()` in `backend/app/services/industrial_case.py`

**Project section:** Part 1 Industrial Plant & Flue Gas

## 2. Capture efficiency and residual CO2

**Purpose:** Apply the 90% target and calculate residual CO2.

**Equation:** \(\eta=m_{captured}/m_{inlet}\); \(\dot m_{residual}=\dot m_{inlet}(1-\eta)\).

**Variables:** kg/h or tonne/year.

**Assumptions:** Target fraction is an engineering benchmark.

**Reference:** Conventional capture balance. Workbook item 3.9a.

**Implemented by:** `calculate_cement_benchmark_case()`

**Project section:** Part 1

## 3. Adsorbent inventory and working capacity

**Purpose:** Convert bed volume and density to adsorbent inventory and calculate working capacity in kg/kg.

**Equations**

\[
m_{bed}=V_{bed}\rho_{bulk}
\]
\[
m_{inventory}=N_{beds}m_{bed}
\]
\[
q_{working}=q_{ads}-q_{res}
\]
\[
q_{kg/kg}=q_{mmol/g}\times M_{CO2}/1000
\]

- \(V_{bed}\): m3
- \(\rho_{bulk}\): kg/m3
- \(m\): kg
- \(q\): mmol/g or kg/kg
- \(M_{CO2}=44.01\): g/mol

**Assumptions:** Uniform bed packing, no safety factor, no degradation factor.

**Reference:** Conventional packed-bed inventory and capacity conversion. Workbook items 1.5b, 1.5d, 2.7, 4.2b and 4.3.

**Implemented by:** `calculate_cement_benchmark_case()`; existing `calculate_adsorbent_inventory()` in `backend/app/services/engineering.py`.

**Project section:** Parts 2 and 5

## 4. Adsorption/desorption cycle calculations

**Purpose:** Record the 48-minute four-bed cycle and expose its phases.

**Equation**

\[
t_{cycle}=t_{ads}+t_{evac}+t_{des}+t_{cool}
\]

- All cycle variables: min

**Assumptions:** Sequential out-of-phase four-bed operation; no dynamic breakthrough model.

**Reference:** Workbook item 4.5.

**Implemented by:** `calculate_cement_benchmark_case()` and existing `calculate_adsorption_cycle()` / `calculate_regeneration_cycle()`.

**Project section:** Part 3

## 5. Sensible heat duty

**Purpose:** Estimate adsorbent sensible duty.

**Equation**

\[
Q=mC_p\Delta T
\]

- \(m\): kg
- \(C_p\): kJ/(kg K)
- \(\Delta T\): K
- \(Q\): kJ

**Assumptions:** Constant average \(C_p\); workbook uses 1.38 kJ/kg K and a 55 K swing for the preliminary comparison.

**Reference:** Reference requires verification as an exact source; conventional sensible-enthalpy basis. Workbook items 7.2 and 7.4.

**Implemented by:** `calculate_cement_benchmark_case()` and the sensible-term logic in `calculate_energy_balance()` in `backend/app/services/engineering.py`.

**Project section:** Part 4

## 6. Adsorption/desorption thermal duty

**Purpose:** Calculate specific regeneration duty and full-scale duty.

**Equations**

\[
Q_{regen}=2.60\ \mathrm{GJ/t}\times \dot m_{CO2,captured}
\]
\[
P_{regen}=Q_{regen}/3600
\]

- \(Q_{regen}\): GJ/h
- \(P_{regen}\): MWth
- \(m_{CO2,captured}\): tonne/h

**Assumptions:** Specific duty is used as a workbook benchmark, not as a derived adsorption enthalpy when exact thermal integration data are unavailable.

**Reference:** Workbook item 7.7; exact NCCC/DOE evidence appears in the workbook's evidence text. The exact NCCC report/DOI for this row requires verification.

**Implemented by:** `calculate_cement_benchmark_case()` and `calculate_energy_balance()`.

**Project section:** Part 4

## 7. Steam requirement and energy balance

**Purpose:** Estimate steam flow from steam-to-CO2 ratio.

\[
\dot m_{steam}=R_{steam/CO2}\dot m_{CO2,captured}
\]
\[
\dot Q_{latent}=\dot m_{steam}h_{fg}
\]

- \(R_{steam/CO2}=0.48\): kg steam/kg CO2
- \(\dot m_{steam}\): kg/h
- \(h_{fg}=2201\): kJ/kg
- \(\dot Q_{latent}\): kW

**Reference:** Workbook items 7.6a and 7.6b. Exact IAPWS/NIST citation not independently verified here.

**Implemented by:** `calculate_cement_benchmark_case()`.

**Project section:** Part 4

## 8. Cooling duty

**Purpose:** Retain calculated/pilot/workbook cooling duty and condenser duty.

**Equation implemented for temperature-based duty:** \(Q=\dot m C_p\Delta T\), with the same variable definitions as sensible heat.

**Reference:** Workbook items 4.7a, 4.7b and 7.8.

**Implemented by:** `calculate_cement_benchmark_case()` exposes 34.5 MWth and 8.2 MWth benchmarks; `calculate_energy_balance()` evaluates explicit sensible terms.

**Project section:** Part 4

## 9. Ergun packed-bed pressure drop

**Purpose:** Preliminary packed-bed pressure-drop estimate.

\[
\Delta P/L=
\frac{150\mu(1-\varepsilon)^2u}{d_p^2\varepsilon^3}
+
\frac{1.75\rho_g(1-\varepsilon)u^2}{d_p\varepsilon^3}
\]

- \(\Delta P/L\): Pa/m
- \(\mu\): gas viscosity, Pa s
- \(\varepsilon=0.42\): bed void fraction
- \(u=0.45\): m/s
- \(d_p=0.0025\): m nominal pellet diameter
- \(\rho_g=1.34\): kg/m3
- \(L=7.5\): m

**Applicable conditions:** Laminar-to-turbulent fixed packed bed; spherical-equivalent particles; uniform void fraction. This is preliminary and not a mechanical vessel check.

**Reference:** Conventional Ergun correlation. Reference requires verification as an exact edition/page/standard.

**Implemented by:** `calculate_cement_benchmark_case()` in `backend/app/services/industrial_case.py`; adsorption Science API also exposes an Ergun model endpoint.

**Project section:** Part 5

## 10. Vessel and bed sizing

**Purpose:** Calculate bed cross-sectional area, diameter and volume.

\[
A=\dot V/u
\]
\[
D=\sqrt{4A/\pi}
\]
\[
V=A L
\]

- \(\dot V\): m3/s
- \(u\): m/s
- \(A\): m2
- \(D\): m
- \(L\): m
- \(V\): m3

**Reference:** Conventional preliminary vessel sizing. Reference requires verification.

**Implemented by:** `calculate_equipment_sizing()` in `backend/app/services/engineering.py`.

**Project section:** Part 5

## 11. Gas velocity and flow

**Purpose:** Calculate superficial velocity or required cross section.

\[
u=\dot V/A
\]

- SI units: m/s, m3/s, m2

**Reference:** Conventional volumetric-flow continuity. Reference requires verification.

**Implemented by:** `calculate_equipment_sizing()`.

**Project section:** Part 5

## 12. Blower and vacuum power

**Purpose:** Report workbook benchmark blower/vacuum power only.

**Power equation where outlet and inlet states are explicit in existing engineering APIs**

\[
P=\dot V\Delta P/\eta
\]

- \(\dot V\): m3/s
- \(\Delta P\): Pa
- \(\eta\): efficiency, dimensionless
- \(P\): W

**Status:** Workbook values are retained (blower 1650 kW, vacuum 2400 kW). Independent recomputation is NOT IMPLEMENTED because all required efficiencies/thermodynamic inlet states are not supplied consistently.

**Reference:** Conventional fan/pump power. Reference requires verification.

**Project section:** Part 5

## 13. CO2 compression power

**Purpose:** Report 11,800 kW compressor benchmark.

**Status:** NOT IMPLEMENTED as an independently calculated isentropic compression duty. The workbook supplies mass flow, discharge pressure and power, but detailed stage efficiencies and intercooling states are insufficient for full recomputation.

**Project section:** Part 5

## 14. CAPEX estimation and installation factors

**Purpose:** Separate purchased equipment and installed CAPEX.

\[
CAPEX_{installed}=CAPEX_{equipment}+CAPEX_{BOP/EPC}
\]

- Values: USD (2024 base year)
- Workbook: 52.3M + 86.2M = 138.5M

**Reference:** Workbook item 5.2, 5.3. NETL QGESS is named in the workbook, but exact edition/pages are not supplied and remain not verified here.

**Implemented by:** `calculate_cement_benchmark_case()` for workbook loads.

**Project section:** Part 6

## 15. Annual OPEX calculations

**Purpose:** Total and normalized annual operating cost.

\[
OPEX_{annual}=C_{electricity}+C_{steam}+C_{labor}+C_{maintenance}+C_{sorbent}
\]

- All variables: USD/year
- Workbook total: 30.42M USD/year
- Specific cost: USD/t

**Reference:** Workbook item 5.7. Exact NETL/IEA edition requires verification.

**Implemented by:** Workbook benchmark is reported by `calculate_cement_benchmark_case()`; the existing `calculate_economics()` function supports explicit user-supplied annual costs.

**Project section:** Part 6

## 16. Capital recovery factor and discounted cash flow

**Purpose:** Annualize CAPEX and calculate discounted cash flow where sufficient inputs exist.

\[
CRF=\frac{r(1+r)^n}{(1+r)^n-1}
\]
\[
NPV=-CAPEX+\sum_{t=1}^{n}\frac{CF_t}{(1+r)^t}
\]

- \(r=0.08\): dimensionless
- \(n=25\): years
- \(CF_t\): net annual cash flow, USD/year

**Reference:** Conventional DCF/CRF. Workbook item 5.9 names NETL QGESS; exact edition/page requires verification.

**Implemented by:** `calculate_cement_benchmark_case()` calculates CRF. `calculate_economics()` implements NPV for explicit annual data.

**Project section:** Part 6

## 17. Cost of CO2 captured

**Purpose:** Calculate annualized capture cost.

\[
C_{CO2}=\frac{CAPEX\times CRF+OPEX}{m_{CO2,captured,annual}}
\]

- USD/tonne CO2

**Reference:** Conventional levelized capture-cost equation. Workbook item 5.12.

**Implemented by:** `calculate_cement_benchmark_case()`.

**Project section:** Part 6

## 18. Energy-related emissions and net CO2 avoided

**Purpose:** Subtract power-related indirect emissions from captured CO2.

\[
m_{indirect}=m_{captured}e_{electricity}EF_{grid}/1000
\]
\[
m_{net}=m_{captured}-m_{indirect}
\]
\[
f_{net}=m_{net}/m_{annual,in}
\]

- \(e_{electricity}\): kWh/t
- \(EF_{grid}=0.420\): kg CO2/kWh
- \(m\): tonne/year

**Assumptions:** Electricity term only; no steam combustion/emissions factor is supplied.

**Reference:** Workbook item 5.10 and 5.11. Reference standard for grid factor is not independently verified here.

**Implemented by:** `calculate_cement_benchmark_case()` and the existing `calculate_emissions()` / `calculate_carbon_accounting()` methods.

**Project section:** Part 6
