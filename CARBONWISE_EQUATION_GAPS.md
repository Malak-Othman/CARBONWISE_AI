# CARBONWISE Equation Acquisition Gaps

**Status:** partial acquisition. Four equation/metric records have been
source-verified. One is implemented and benchmark-checked; three HFMC-specific
records are blocked because their source-specific model is unavailable. This
report does not claim scientific completeness or technical readiness of any
capture technology.

## Workflow-stage disposition

Status meanings follow the requested categories: acquired/source-verified and
applicable; acquired but not independently validated; implemented but
scientifically unverified; missing and requiring acquisition; blocked by
missing source data; outside current supported capability; or not applicable.

| Stage | Current status | Exact unresolved work |
|---|---|---|
| 1. Industrial data ingestion | Implemented methods; no equation-source verification needed for extraction semantics | Unit maps, standard-condition conventions, provenance retention, workbook reconciliation and contradiction resolution need standards and fixture coverage by format. |
| 2. Extraction, interpretation, normalization, validation | Implemented but not scientifically verified | Source and methods for uncertainty handling, wet/dry basis inference, unit recognition, and conflicting measurement reconciliation are not yet catalogued; ambiguous basis must remain blocked. |
| 3. Project Engineering Design Basis | One applicable equation acquired; other basis calculations unverified | `EQ-GAS-IDEAL-001` supports explicit ideal-gas flow conversion. Operating-hour normalization, production rates, specific emissions, capacity, and cross-source reconciliation need their own equation/method records and references. |
| 4. Flue-gas characterization and properties | Partial; ideal-gas relation is limited | Real-gas EOS (including Peng–Robinson/SRK evaluation), mixture properties, molecular weights, Cp, viscosity, thermal conductivity, water dew point, fugacity/activity, enthalpy, and VLE require source selection, parameter provenance, and condition-specific validation. |
| 5. Technology eligibility | Rule-based partial; equation evidence unverified | Partial pressure, feed/contaminant bounds, pretreatment eligibility, capture target, retrofit constraints, and model-availability gates need source-specific criteria. No unsupported technology becomes executable from screening alone. |
| 6. Material/solvent selection | Evidence gates exist; process-property equations missing | MEA, DEA, MDEA, physical solvents, adsorbents, membranes, and CaO require distinct, condition-compatible equilibrium/kinetic/property records. No material ranking is source-validated. |
| 7. Scenario generation | Existing generation rules are not equation evidence | Feasibility constraints and supported-model availability must be machine-enforced; no unsupported scenario should be generated. Weights/objectives remain unspecified. |
| 8. Capture-process calculations | One model-independent reference-state relation; process models unresolved | MEA equilibrium/rate/heat, adsorption cycles and configuration-specific PSA/VSA/TSA, standalone membrane transport, and calcium-looping kinetics/energy require source equations and benchmark matching. |
| 9. Overall/component balances | Basic implementation exists; only ideal-gas conversion is benchmark-checked | The component molar-flow relation \(\dot n_i=y_i\dot n\) is executed but not separately source-registered. Steady component and phase balances need equation/source tests. The HFMC transient continuity PDE and its concentration-removal metric are catalogued as `EQ-HFMC-CONTINUITY-001` and `EQ-HFMC-REMOVAL-EFFICIENCY-001`, but both are blocked as process calculations because no HFMC model is implemented. Capture, recovery, purity, slip, residual and avoided CO2 must remain distinct outputs. |
| 10. Heat/energy balances | Implemented patterns; no equation-specific source verification | Sensible/latent heat, heat of absorption/adsorption, reboiler/condenser, regeneration, cycle bed basis and thermal/electric/mechanical utility separation need sourced property data and tests. |
| 11. Heat/mass transfer | One HFMC reactive species-transport equation source-verified, but unsupported | `EQ-HFMC-SPECIES-TRANSPORT-001` is the liquid-shell reactive transport PDE from the cited aqueous-MEA HFMC CFD paper; it is blocked without a spatial solver and reaction-rate model. The HFMC continuity source is not a transfer law. Film/two-film resistance, enhancement, diffusivity, Sherwood/Nusselt correlations, geometry and flow-regime ranges still need original-source verification. |
| 12. Hydraulics/pressure drop | Implemented Ergun pattern is unverified | Ergun/Darcy friction factors, particle diameter and density basis, void fraction, superficial velocity, local losses, pump/blower/compressor duties need source-specific implementation tests. The existing model must not silently choose the first particle-size range value. |
| 13. Preliminary equipment sizing | Partial patterns, no independent design-source validation | Absorber/stripper, bed, membrane area, HX, separator, pump, blower, compressor, reactor, vessel, and piping methods require geometry, valid ranges, design factors, and a clear preliminary—not mechanical design—boundary. |
| 14. Process configuration/synthesis | Topology rules are not validated physical models | Required equipment/stream topology must be generated only from an eligible executable technology model; equipment tags and geometry must not imply a completed design. |
| 15. CO2 purification/dehydration/compression | Simplified patterns; no complete source-verified chain | Staged real-gas compression, efficiency basis, intercooling, dehydration, phase behavior and transport specification checks remain unresolved. No pipeline/storage readiness claim is supported. |
| 16. Utilities/energy integration | Partial accounting; equations unverified | Steam, cooling, electricity, heat recovery, integration, and specific energy require explicit physical basis and traceable utility/emissions factors. |
| 17. CAPEX/OPEX | Methods present; cost sources and scaling unresolved | Equipment correlations, scale/location/material factors, cost index, currency/year, installation/contingency, maintenance, labor and capture-island boundary need source records. Historical prices need escalation data. |
| 18. Techno-economic assessment | Financial arithmetic exists; process-cost evidence incomplete | CRF/NPV/payback/cost-per-tonne implementations require formula source/benchmark checks; commercial cost correlations and transport/storage boundary remain separate and unresolved. |
| 19. Environmental assessment | Accounting code exists; source factors/boundary incomplete | Baseline, capture-system, residual, utility emissions and avoided emissions need traceable factors and an explicit boundary; no full LCA is supported. |
| 20. Comparison/optimization | Comparison logic exists; no justified optimization basis | Feasibility constraints, Pareto objectives, uncertainty, sensitivity and any weighted decision method need explicit evidence and user-approved objective definitions. |
| 21. Reports/traceability | Ideal-gas equation metadata is visible with its run | Other calculations need equation IDs/versions, exact source locations, assumptions, validity and provenance in persisted run outputs; unsupported calculations need visible blocked status. |

## Required domains not yet source-verified

| Domain | Current implementation / source status | Exact source/data needed |
|---|---|---|
| Unit conversion and gas-flow reference conventions | Unit logic exists; no domain-wide authoritative mapping | Documented unit system references and explicit standard conditions per reported flow; preserve original and normalized values. |
| Gas properties and real-gas thermodynamics | Ideal-gas source verified; non-ideal behavior unresolved | EOS original/authoritative source, binary interaction parameters, component critical data, mixture rules, and validation across actual pressure/composition ranges. |
| VLE, Henry/activity/fugacity | Not source-verified | System-specific MEA/H2O/CO2 equilibrium parameters and temperature/composition range; do not extend to other solvents without evidence. |
| Mass balances and capture metrics | Basic conservation code exists; source-to-code validation incomplete | Separate tested definitions for capture fraction, recovery, purity, slip, captured CO2, residual emissions and avoided CO2. |
| Pretreatment and gas conditioning | Not executable as complete unit models | Applicable cooler/condensation, filtration, desulfurization, drying, blower and exchanger correlations for the actual feed and configuration. |
| Chemical absorption and solvent regeneration | MEA regression exists; detailed verified model absent | Primary MEA equilibrium/kinetics, mass transfer, packing hydraulics, solvent circulation, reboiler/condenser, degradation/loss and calibration data. Other solvents need separate models. |
| PSA/VSA/TSA adsorption | PSA partial; VSA not independently established; TSA unsupported | Gas-specific isotherms, competitive adsorption, kinetics, cycle-step balance and energy/vacuum model for each distinct cycle and condition. |
| Standalone membranes | Single-stage balance exists; source-specific applicability absent | Mixed-gas permeance/permeability under feed pressure, temperature, humidity and composition; staged balances and area validation. HFMC absorption is a different model. |
| Calcium looping | Partial stoichiometric balance | Carbonation/calcination equilibrium, cyclic conversion/deactivation, solids circulation, calciner heat/fuel/O2 and reactor hydrodynamics. |
| Heat/mass transfer correlations | Existing use unverified | Original correlation, variable definitions, units, geometry, Reynolds/Schmidt/Prandtl range and uncertainty. |
| Hydraulics and equipment sizing | Ergun and preliminary patterns only | Original correlation and tested particle/void/flow definitions; applicable standard for detailed design, which is not currently claimed. |
| CO2 product conditioning | Simplified calculation only | Water and impurity specifications, dehydration model, CO2 phase model, compression stages, efficiencies, and delivery standard. |
| TEA | User-supplied/legacy values may exist | Location- and year-specific commercial cost basis, currency, capacity, scale, installed-factor applicability and capture-island scope. |
| Environmental accounting | Factors passed by caller | Authoritative emission factors with region, year, scope and electricity/heat basis; lifecycle inventory if LCA is claimed. |
| Optimization and uncertainty | No evidence-based objective weights | Explicit constraints, objective definitions, uncertainty distributions, sensitivity method and decision-maker-approved weights. |

## Historical unit/basis defects still requiring evidence

1. **340,000 Nm3/h vs 94.4 Nm3/s:** parsing/regression coverage exists, but
   the plant source value and stated reference conditions must be kept distinct.
   The arithmetic conversion is 340,000/3,600 = 94.444... Nm3/s; do not
   label it Nm3/h.
2. **kJ/g CO2 vs GJ/t CO2:** dimensional equivalence is 1 kJ/g = 1 GJ/t.
   Existing test coverage does not establish process-energy validity; source
   energy basis, heating/cooling boundary and denominator must be checked.
3. **Steam ratio and flow:** verify kg steam/kg CO2 versus kg/h and any
   multiplication by operating hours; the original workbook's reference basis
   and conversion record are needed.
4. **Ergun sizing:** document particle diameter selection, particle versus
   bulk density, void fraction and valid flow regime. A range must not be
   reduced by silently selecting its first value.
5. **Sensible heat:** reconcile cycle basis, bed count, temperature interval,
   heat capacity, recovered heat and unit mass before comparing with a source.

No Helwan plant measurements are inferred from cement benchmark data. The
benchmark is not a plant measurement, and each historical defect remains open
until its source basis is traced.
