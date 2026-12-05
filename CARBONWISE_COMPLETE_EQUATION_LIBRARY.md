# CARBONWISE Complete Equation Library — Engineering Audit

**Audit date:** 2026-12-04  
**Repository state:** working tree already contained extensive uncommitted changes when this audit began. Those changes were preserved.  
**Audit status:** four equation/metric records have been retrieved and source-verified. One is implemented and benchmark-checked; three are explicitly blocked because their source-specific models are not implemented. The library remains substantially incomplete and is not production-ready or detailed process design.

## 1. Executive overview

CARBONWISE's agreed product scope is a conventional engineering platform for
CCUS design, process modeling, preliminary equipment sizing, techno-economic and
environmental assessment, and scenario comparison. The equation library is
scoped to that workflow. It is not a generic equation encyclopedia, an
AI/ML-prediction product, or a detailed commercial process simulator.

The audit identified **46 implemented calculation patterns** in the inspected
engineering services and model code. This is a count of distinct equation
patterns/catalog entries below, not a count of independently verified
scientific equations.

| Audit measure | Result |
|---|---:|
| Calculation patterns identified | 46 |
| Equations with equation-specific source text inspected and verified | 4 |
| Equation records registered by importer in isolated migration test | 4 |
| Equation records imported into a user/application database | 0 |
| Patterns mapped to implementation or explicitly marked unsupported | 46 |
| Equations benchmark-checked against an inspected source example | 1 |
| Source-verified but unsupported equations | 3 |
| Other observed calculation patterns without source-to-implementation verification | 45 |
| Missing capabilities / blocked calculations | See Sections 4–14 and coverage matrix |

Two scientific resources were retrieved and inspected for the limited claims
stated in Section 12: NIST's CO2 molecular-weight record and a peer-reviewed
membrane review. The NIST record supports the CO2 molecular-weight constant;
the review supports technology context and reports membrane data in a table.
Neither establishes the equations catalogued below. Therefore neither is
misrepresented as an equation-specific verification.

The previous audit identified no equation-specific source verification. This
increment retrieved and inspected the OpenStax Chemistry 2e ideal-gas-law
section and the full text of a peer-reviewed hollow-fiber membrane-contactor
CFD paper. Four equation/source records are now catalogued: one implemented
ideal-gas conversion with a worked-example check, and three HFMC-specific
equations/metrics that are explicitly blocked because CARBONWISE has no
matching validated spatial model. The register, gap report, and
implementation map are in the companion files listed at the end of this
document. This remains a narrow verified increment, not coverage of the
remaining process-model domains.

The normalized `engineering_equation_sources`,
`engineering_equation_records`, and `engineering_equation_source_links`
tables now store equation/source metadata and verification. A repeat-safe
importer registers the four reviewed records and has been tested after
migrations in isolated SQLite. No actual application database was modified or
migrated.

### Governing model-fidelity labels

| Fidelity type | Label |
|---|---|
| Conservation law or fundamental relation | `FUNDAMENTAL_BALANCE` |
| Equilibrium or thermodynamic property model | `THERMODYNAMIC_MODEL` |
| Fitted equation with a documented data range | `EMPIRICAL_CORRELATION` |
| Equipment sizing, hydraulic, or thermal design | `EQUIPMENT_DESIGN` |
| Financial/cost calculation | `ECONOMIC_MODEL` |
| Emissions and impact accounting | `ENVIRONMENTAL_MODEL` |
| Process topology/equipment-selection logic | `PROCESS_SYNTHESIS_RULE` |
| Mathematical optimization/comparison | `OPTIMIZATION_METHOD` |

Each entry also needs one fidelity label: `CONCEPTUAL`,
`PRELIMINARY_ENGINEERING`, `DETAILED_ENGINEERING`, or
`OUTSIDE_CURRENT_MODEL_CAPABILITY`. Current engineering-model runs are
preliminary at best; none of the reviewed code establishes detailed-engineering
fidelity.

## 2. CARBONWISE workflow and design basis

The required traceable workflow is:

1. **Industrial data ingestion:** inspect uploaded workbook/sheet/table data,
   extract reported values and units, preserve cell provenance, flag missing
   or ambiguous inputs, and retain the original value alongside normalized
   values.
2. **Project Engineering Basis:** separate plant-reported data, derived
   values, reference properties, accepted evidence, assumptions, and missing
   data. Never substitute benchmark values for plant measurements.
3. **Technology screening:** evaluate feed composition, CO2 partial pressure,
   operating conditions, contaminants, retrofit context, capture target, and
   model availability. Screening evidence alone does not make a technology
   executable.
4. **Material selection:** require condition-compatible, reviewed evidence and
   keep measured material properties distinct from process-model coefficients.
5. **Scenario generation:** generate only alternatives calculable from
   supported models and available data; retain exact basis and assumptions.
6. **Process calculations:** perform supported balances, property/equilibrium
   calculations, separation performance, energy, utility, and pressure-drop
   calculations.
7. **Process synthesis and sizing:** derive unit operations, streams,
   connections, and equipment records only to the fidelity supported by the
   calculations.
8. **Process Designer and 3D:** visualize persisted engineering records;
   geometry is not itself a sizing calculation.
9. **TEA:** use the incremental capture-island boundary; keep external
   transport/storage separate; identify currency, price year, capacity,
   operating hours, and cost-correlation range.
10. **Environmental assessment:** distinguish gross captured from net avoided
    CO2 and state the system boundary. Do not claim full LCA without lifecycle
    coverage.
11. **Comparison and recommendation:** compare only feasible, complete,
    compatible scenarios; do not score or rank unsupported alternatives.
12. **Reports:** trace every result to basis, scenario, equation/version,
    source, assumptions, inputs, and calculation run.

The code currently contains AI/ML and legacy prediction modules. They are
outside this agreed product basis and are not treated as evidence of CCUS
engineering capability in this equation audit.

## 3. Observed calculation inventory and code traceability

The table records formulas actually present in code, not formulas proven
scientifically valid for every process. `IMPLEMENTED_UNVERIFIED` means the
code path was inspected, but it has not passed independent source/benchmark
validation. An entry labelled `BLOCKED` or `UNSUPPORTED` is not executable
engineering capability.

| ID | Mathematical pattern / purpose | Inputs and output units | Classification / fidelity | Implementation and exposure | Tests / status / limitations |
|---|---|---|---|---|---|
| `BAS-01` | Annual production rate = annual production / annual operating hours | t/y, h/y → t/h | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `industrial_case.calculate_cement_benchmark_case`; benchmark workbook path | `test_industrial_case.py`; workbook-context consistency only; `IMPLEMENTED_UNVERIFIED`. No plant reconciliation. |
| `UNIT-01` | Explicit factors for mass/time, temperature, pressure, energy, flow, and capacity unit conversions | Original value/unit → normalized value/unit | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `units.normalize_engineering_value`, `capacity_to_mol_per_kg`; workbook and scenario ingestion | `test_engineering_data_extraction.py`, `test_engineering.py`; conversions are not a physical-property model. |
| `BAL-01` | \(\sum_i w_i=1\), \(\dot m_i=\dot m w_i\) | Total mass rate kg/s; mass fractions → component kg/s | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering._composition`, `calculate_mass_balance` | `test_mass_balance_closes_and_returns_component_flows`; no reaction, accumulation, split, or unreported loss terms. |
| `BAL-02` | \(\bar M=\sum_i y_iM_i;\ w_i=y_iM_i/\bar M;\ y_i=(w_i/M_i)/\sum_j(w_j/M_j)\) | Mole or mass fraction; kg/kmol → mixture fractions | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering._composition`, `_component_molar_masses` | `test_mass_balance_supports_explicit_molar_masses`; all component molar masses must be supplied. |
| `BAL-03` | \(\dot n=\dot V P_\mathrm{ref}/(RT_\mathrm{ref})\) | Explicit normal m3/s, Pa(a), K → kmol/s | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering.calculate_molar_balance`; used by CO2 capture | `test_normal_volume_molar_balance_and_capture_need_only_explicit_reference_state`; ideal-gas reference-state approximation only. |
| `BAL-04` | \(\dot n_i=\dot n y_i\) | kmol/s and mole fraction → component kmol/s | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering.calculate_molar_balance` | Same molar-balance tests; composition must close on an explicit wet/dry basis. |
| `BAL-05` | \(\dot m_{\mathrm{CO2}}=\dot n_{\mathrm{CO2}}M_{\mathrm{CO2}}\) | kmol/s, kg/kmol → kg/s | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering.calculate_molar_balance`, `calculate_co2_capture`; NIST constant 44.0095 kg/kmol | Capture tests; NIST supports the molecular weight only. Formula not independently benchmarked. |
| `BAL-06` | \(\dot m_\mathrm{captured}=\eta\dot m_\mathrm{in};\ \dot m_\mathrm{out}=(1-\eta)\dot m_\mathrm{in}\) | kg/s and fraction → kg/s | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering.calculate_co2_capture`, `industrial_case.calculate_cement_benchmark_case`, `phase3.calculate_phase3_mass_balance` | `test_co2_capture_uses_explicit_fraction_only`, `test_phase3_mass_balance_independent_numbers_and_recovery_definition`; single-pass accounting, not process performance. |
| `BAL-07` | Recovery = CO2 product / CO2 inlet; purity = CO2 in product / total product | Molar or mass flows/fractions | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering.calculate_co2_capture`; `engineering_models.execute_membrane`, `execute_psa` | Model and balance tests; generic capture service requires explicit product composition and does not infer purity. |
| `SCREEN-01` | \(p_{\mathrm{CO2}}=y_{\mathrm{CO2}}P_\mathrm{abs}\) | Mole fraction and absolute Pa → Pa | `THERMODYNAMIC_MODEL` / `CONCEPTUAL` | `technology_screening._absolute_pressure_pa`, `_reported_partial_pressure_pa`, `screen_technology_options` | `test_technology_screening.py`; screening rule only, not a separation model. |
| `MEA-01` | \(\ln(L/G)=-1.4352+0.1239y+3.4863\alpha+0.0174\eta_\%-0.0397c+0.0027T\) | y and capture in mol%; lean loading mol/mol; MEA wt%; °C → nominal kmol/kmol | `EMPIRICAL_CORRELATION` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_mea` | `test_mea_model_closes_co2_balance_and_calculates_iecm_regressions`; coefficients/domain not independently checked against IECM text in this audit. |
| `MEA-02` | \(Q/L=\exp(2.5919-0.0059y-6.3536\alpha+0.0259c-0.0015\eta_\%)\) | Model-specific inputs → MJ/kmol solvent | `EMPIRICAL_CORRELATION` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_mea` | Same test; model/source equivalence and calibration data not independently verified. |
| `MEA-03` | \(\dot n_\mathrm{solvent}=\dot n_\mathrm{gas}(L/G)\); alternate loading balance \(\dot n_\mathrm{captured}/(\alpha_\mathrm{rich}-\alpha_\mathrm{lean})\) | kmol/s; loading mol CO2/mol MEA | `FUNDAMENTAL_BALANCE` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_mea` | Same MEA test; rich-loading check is optional and not a rate-based column model. |
| `MEA-04` | \(Q_\mathrm{reb}=(Q/L)\dot n_\mathrm{solvent}\); MW ↔ GJ/h conversion | MJ/kmol × kmol/s → MWth | `EMPIRICAL_CORRELATION` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_mea` | Same MEA test; not a full heat/material balance, includes no water/heat recovery model. |
| `MEA-05` | \(M_\mathrm{lean}=16.907+2.333\alpha+0.204c\) (code regression) | Loading, MEA wt% → code uses kg/kmol | `EMPIRICAL_CORRELATION` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_mea` | No independent benchmark. Coefficients and units require source audit. |
| `MEA-06` | \(P_\mathrm{pump}=\dot V\Delta P/\eta\) | m3/s, Pa, fraction → W | `EQUIPMENT_DESIGN` / `CONCEPTUAL` | `engineering_models.execute_mea` | MEA model test; density, pressure drop, and efficiency defaults are assumptions, not project-derived design. |
| `MEA-07` | \(e_\mathrm{comp}=-51.632+19.207\ln(P_\mathrm{product,psig}+14.7)\) | psig → kWh/t in code | `EMPIRICAL_CORRELATION` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_mea` | No independent reference test; product pressure may default to 2000 psig. |
| `PSA-01` | \(f=a_1T_K^2+a_2T_KP_L+\ldots+a_{15}\), separate fixed coefficients for model outputs | °C converted to K; bar, CO2 fraction; output basis varies by coefficient set | `EMPIRICAL_CORRELATION` / `PRELIMINARY_ENGINEERING` | `engineering_models._psa_regression`, `execute_psa`; coefficient arrays `ZIF78`, `ZEOLITE5A`, `SUMAC25` | `test_psa_zif78_is_executable_and_closes_feed_balance`, temperature-domain test; source ranges/coefficients not independently verified. |
| `PSA-02` | Code-derived \(R_\mathrm{pred}=M_{\mathrm{CO2}}/[y(M_\mathrm{feed}+M_\mathrm{RP})]\); purity \(=M_{\mathrm{CO2}}/(M_{\mathrm{CO2}}+M_{\mathrm{N2}})\) | Regression outputs and y → fractions | `EMPIRICAL_CORRELATION` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_psa` | PSA test checks bounds, not independent product-performance validation. |
| `PSA-03` | \(\dot m_\mathrm{sorbent}=\dot n_{\mathrm{CO2}}\eta(1000/M_{\mathrm{CO2,code}})\) | kmol/s and model loading → kg/s | `FUNDAMENTAL_BALANCE` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_psa` | No cycle inventory, bed sizing, breakthrough, or degradation model. |
| `PSA-04` | Regression-derived vacuum/blower/compressor/expander power and specific electricity | Model coefficients, pressures, K, efficiencies → kW and kWh/t | `EQUIPMENT_DESIGN` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_psa` | No independent equipment benchmark. Nominal efficiencies and thermodynamic assumptions need equation/source and range verification. |
| `MEM-01` | \(1\ \mathrm{GPU}=3.347\times10^{-10}\ \mathrm{mol\,m^{-2}s^{-1}Pa^{-1}}\) | GPU → SI permeance | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering_models.GPU_TO_SI`, `execute_membrane` | `test_membrane_flux_balance_and_selectivity_invariant`; conversion constant requires authoritative-unit source verification. |
| `MEM-02` | \(J_i=\Pi_i(p_f x_i-p_p y_i)\), fixed-point permeate composition | GPU converted to SI; Pa; mole fractions → component flux/composition | `THERMODYNAMIC_MODEL` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_membrane` | Membrane tests; constant-pressure, single-stage approximation; no axial module model or area prediction is implemented. |
| `MEM-03` | \(\dot n_{p,i}=\theta\dot n_f y_i;\ \dot n_{r,i}=\dot n_{f,i}-\dot n_{p,i}\) | Component molar flow and stage cut → permeate/retentate flows | `FUNDAMENTAL_BALANCE` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_membrane` | Component closure test; stage cut may be supplied, not derived from area/flux. |
| `CAL-01` | Carbonator CaO + CO2 → CaCO3 stoichiometric balance and code-level circulation terms | kmol/s, conversion and makeup inputs | `FUNDAMENTAL_BALANCE` / `PRELIMINARY_ENGINEERING` | `engineering_models.execute_calcium_loop` | `test_calcium_looping_stoichiometric_balance`; no complete calciner heat, oxygen, fuel, solids, or emissions balances. |
| `ADS-01` | \(q=q_\mathrm{max}KP/(1+KP)\) | Source-matched q, K, P, units and optional T | `THERMODYNAMIC_MODEL` / `CONCEPTUAL` | `adsorption_science.langmuir_isotherm`; `POST /api/adsorption/langmuir` | `test_langmuir_reference_number`; API requires caller-supplied source string, no source validation or material qualification. |
| `ADS-02` | \(q=KP^{1/n}\) | q and K basis, n, pressure | `EMPIRICAL_CORRELATION` / `CONCEPTUAL` | `adsorption_science.freundlich_isotherm`; `POST /api/adsorption/freundlich` | `test_freundlich_reference_number`; no fitted range is enforced beyond matching pressure units. |
| `ADS-03` | \(\ln(P_2/P_1)=-(Q_{st}/R)(1/T_2-1/T_1)\) | Absolute T, positive P, isosteric heat → pressure ratio | `THERMODYNAMIC_MODEL` / `CONCEPTUAL` | `adsorption_science.clausius_clapeyron`; `POST /api/adsorption/clausius-clapeyron` | `test_clausius_clapeyron_reference_number`; constant isosteric heat assumption, no automatic equilibrium verification. |
| `ADS-04` | \(q_t=q_e-D_1e^{-K_1t}-D_2e^{-K_2t}\) | Capacity, rate constants and explicit time units | `EMPIRICAL_CORRELATION` / `CONCEPTUAL` | `adsorption_science.dual_exponential_kinetics`; `POST /api/adsorption/dual-exponential` | `test_dual_exponential_reference_number`; no breakthrough or mechanistic mass-transfer interpretation. |
| `HYD-01` | Ergun pressure gradient: \(150\mu(1-\epsilon)^2u/(d_p^2\epsilon^3)+1.75\rho u^2(1-\epsilon)/(d_p\epsilon^3)\) | SI viscosity, density, velocity, particle diameter, voidage, bed length | `EQUIPMENT_DESIGN` / `PRELIMINARY_ENGINEERING` | `adsorption_science.ergun_pressure_drop`; `POST /api/adsorption/ergun-pressure-drop`; separate benchmark implementation in `industrial_case.calculate_cement_benchmark_case` | `test_ergun_reference_number_and_missing_source_block`; source identifier is user-provided; no compressible/two-phase/wall-effect treatment. |
| `ADS-05` | \(t_\mathrm{cycle}=t_\mathrm{ads}+t_\mathrm{evac}+t_\mathrm{des}+t_\mathrm{cool}\) | Explicit cycle durations → s/min | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering.calculate_adsorption_cycle`, `calculate_regeneration_cycle`; benchmark workbook parsing in `industrial_case` | `test_adsorbent_degradation_and_process_run`; scheduling/accounting only, not dynamic cycle simulation. |
| `ADS-06` | \(q_\mathrm{work}=q_\mathrm{ads}-q_\mathrm{regen}\) or direct explicit cyclic working capacity | Same-basis mol/kg after normalization | `FUNDAMENTAL_BALANCE` / `PRELIMINARY_ENGINEERING` | `engineering.calculate_adsorbent_working_capacity`; `units.capacity_to_mol_per_kg` | `test_adsorbent_working_capacity_and_inventory_use_explicit_inputs`, direct-capacity test; not inferred from a single-point equilibrium uptake. |
| `ADS-07` | \(m_\mathrm{ads}= \dot m_{\mathrm{CO2,captured}}t_\mathrm{cycle}/q_\mathrm{work,kg/kg}\) | kg/s, s, kg CO2/kg adsorbent → kg | `FUNDAMENTAL_BALANCE` / `PRELIMINARY_ENGINEERING` | `engineering.calculate_adsorbent_inventory` | Inventory tests; excludes margins, losses, degradation, hydrodynamics, and vessel design. |
| `ENER-01` | \(Q=\dot m C_p\Delta T\) | kg/s, kJ/(kg K), K → kW | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering.calculate_energy_balance`; workbook-specific implementation in `industrial_case.calculate_cement_benchmark_case` | `test_explicit_sensible_energy_and_specific_energy`; only explicit sensible terms; latent heat, losses, recovery, and process enthalpies are not derived. |
| `ENER-02` | \(e_\mathrm{specific}=Q_\mathrm{kW}3600/(\dot m_{\mathrm{CO2,t/h}}1000)\) | kW and t/h → MJ/t CO2 | `FUNDAMENTAL_BALANCE` / `CONCEPTUAL` | `engineering.calculate_energy_balance` | Same test; result is per captured CO2, not automatically per avoided CO2. |
| `ENER-03` | Utility energy and cost annualization: specific use × captured t/h × operating h/y; convert kWh/MWh/GJ explicitly | Specific energy, captured rate, h/y, priced utility/currency | `FUNDAMENTAL_BALANCE` / `PRELIMINARY_ENGINEERING` | `phase3.calculate_energy_phase3` | `test_phase3_energy_uses_explicit_units_and_operating_hours`, imported-unit conversion test; currency conversion and unsupported prices remain blocked. |
| `EQ-01` | \(A=\dot V/u;\ D=\sqrt{4A/\pi};\ V=AL\) | m3/s, m/s, m → m2, m, m3 | `EQUIPMENT_DESIGN` / `PRELIMINARY_ENGINEERING` | `engineering.calculate_equipment_sizing` | `test_supported_preliminary_equipment_sizing`; no column internals, flooding, mass transfer, pressure-vessel or mechanical design. |
| `EQ-02` | \(A=Q/(U\Delta T_\mathrm{lm})\) | kW, W/(m2 K), K → m2 | `EQUIPMENT_DESIGN` / `PRELIMINARY_ENGINEERING` | `engineering.calculate_equipment_sizing` | Equipment sizing test; LMTD is supplied, not calculated; no correction factor or pressure-drop design. |
| `EQ-03` | \(P=\dot V(P_\mathrm{out}-P_\mathrm{in})/\eta\) | m3/s, Pa, fraction → W | `EQUIPMENT_DESIGN` / `CONCEPTUAL` | `engineering.calculate_equipment_sizing` | Equipment test; simple pressure-work estimate, not compressor thermodynamics. |
| `EQ-04` | \(P=\rho gH\dot V/\eta\) | kg/m3, m, m3/s, fraction → W | `EQUIPMENT_DESIGN` / `PRELIMINARY_ENGINEERING` | `engineering.calculate_equipment_sizing` | Equipment test; hydraulic power only, no pump curve/NPSH/mechanical design. |
| `TEA-01` | \(CRF=r(1+r)^n/((1+r)^n-1)\), with \(CRF=1/n\) at \(r=0\) | Fraction/year, years → 1/year | `ECONOMIC_MODEL` / `CONCEPTUAL` | `phase3._calculate_aggregate_tea`, `phase3.calculate_tea`, `industrial_case.calculate_cement_benchmark_case` | Phase 3 TEA tests; finance, tax, escalation and cash-flow convention limitations apply. |
| `TEA-02` | Installed cost = purchase cost × (1 + installation factor) × (1 + contingency factor) in modular TEA | Explicit currency/year/basis/source; cost and factors | `ECONOMIC_MODEL` / `PRELIMINARY_ENGINEERING` | `phase3.calculate_tea` | `test_tea_calculation_requires_explicit_complete_provenance`; workbook CAPEX addition in benchmark is reported data, not a cost correlation. |
| `TEA-03` | \(NPV=-CAPEX+\sum_{t=1}^n CF_t/(1+r)^t\) | Currency, annual cash flow, rate, years | `ECONOMIC_MODEL` / `CONCEPTUAL` | `engineering.calculate_economics`, `phase3.calculate_tea` | `test_economics_npv_and_payback_are_explicit`; constant annual cash-flow assumption where used. |
| `TEA-04` | Annualized cost/t captured = (annualized CAPEX + annual OPEX) / annual captured tonnes | Same currency/year, t/y | `ECONOMIC_MODEL` / `PRELIMINARY_ENGINEERING` | `phase3._calculate_aggregate_tea`, `phase3.calculate_tea`, `industrial_case.calculate_cement_benchmark_case` | TEA tests; not cost/tonne avoided unless avoided tonnes and common boundary are supplied. |
| `ENV-01` | \(\dot m_\mathrm{indirect}=\dot E_{\mathrm{kWh/s}} EF_{\mathrm{kg/kWh}}\) | kWh/s, kg CO2/kWh → kg CO2/s | `ENVIRONMENTAL_MODEL` / `CONCEPTUAL` | `engineering.calculate_emissions`, `phase3.calculate_carbon_accounting_phase3` | Emission-factor tests; requires explicit source, unit and boundary. |
| `ENV-02` | \(\dot m_\mathrm{avoided}=\dot m_\mathrm{baseline}-\dot m_\mathrm{residual}-\dot m_\mathrm{attributable}\) | kg CO2/s and explicit boundary | `ENVIRONMENTAL_MODEL` / `CONCEPTUAL` | `engineering.calculate_carbon_accounting`, `phase3.calculate_carbon_accounting_phase3` | `test_carbon_accounting_requires_boundary_and_source_metadata`, verified-factor test; not a full lifecycle model. |

### Common source and traceability fields still missing

For all 46 patterns, a production equation record must additionally capture
original published notation, exact source location, source access status,
equation-specific verification status, exact input/output dimensions, validity
range, equation version, frontend display location, and independent reference
test. The current static model registry and raw workbook reference rows do not
provide a complete equation record. A code comment, caller-supplied source
string, workbook label, or test constant is not evidence that a scientific
source supports an equation.

### APIs and frontend trace

| Workflow | API path / code path | Frontend |
|---|---|---|
| Generic persisted calculation | `POST /api/process/projects/{project_id}/scenarios/{scenario_id}/calculations`; `backend/app/api/engineering.py::run_calculation` | `frontend/src/ProcessDesigner.tsx`, `frontend/src/api.ts` |
| Scenario comparison | `POST /api/process/projects/{project_id}/scenarios/compare`; `backend/app/api/engineering.py::compare_scenarios` | `frontend/src/ScenarioComparison.tsx` |
| Technology model registry | `GET /api/engineering-models`, `GET /api/engineering-models/{model_id}`; `backend/app/api/engineering_models.py` | `frontend/src/ProcessDesigner.tsx`, `frontend/src/api.ts` |
| Persisted technology model execution | `POST /api/process/projects/{project_id}/scenarios/{scenario_id}/engineering-models/{model_id}/run` | `frontend/src/ProcessDesigner.tsx`, `frontend/src/api.ts` |
| Adsorption science endpoints | `POST /api/adsorption/{langmuir,freundlich,clausius-clapeyron,dual-exponential,ergun-pressure-drop}` | No dedicated equation-library frontend identified |
| Engineering reference rows | `GET /api/reference-library/workbooks`, `GET /api/reference-library/records` | Reference library components; raw rows, not equation records |

Process topology currently has frontend code in
`frontend/src/processTopology.ts` and `frontend/src/processDesignerData.ts`.
The former contains technology-family topology rules; those rules are
`PROCESS_SYNTHESIS_RULE`, not physical equations. The displayed scenario and
calculation data do not establish that all streams, duties, and equipment are
automatically synthesized from validated process models.

## 4. Technology-specific coverage

| Technology | Current implementation | Required but missing / blocking | Fidelity |
|---|---|---|---|
| Aqueous MEA | IECM-derived regressions, single-pass CO2 balance, estimated circulation, reboiler duty, pump and compression outputs | Independently verified coefficient transcription and regression ranges; rich/lean solvent and water/component balances; rate-based absorber/stripper, mass transfer, heat recovery, column sizing, emissions/degradation, full equipment/energy model | Preliminary regression balance only |
| PSA | Material-specific IECM coefficient arrays and process-output regressions | Independently verified coefficients, calibration domain, cyclic inventory, bed cycles, breakthrough, thermal balance and independently tested duties | Preliminary regression only |
| VSA | Uses the same PSA regression implementation with a VSA model ID; pressure is a scenario choice | Separate validated VSA coefficients/model boundary and pressure-vacuum equipment model | Not demonstrated as distinct model |
| TSA | Registry entry is explicitly unsupported | Validated temperature-swing capacity/heat/cycle model and condition-matched data | `UNSUPPORTED` |
| Membrane | Single-stage component permeance balance with supplied stage cut and pressures | Area/flux coupled solution, mixed-gas validated inputs, axial module behavior, pressure drop, compressor/vacuum integration, multistage/recycle model | Preliminary conceptual transport |
| Calcium looping | Carbonator/calciner stoichiometry and selected solid balances | Full CaO makeup/purge, cyclic conversion/deactivation, calciner heat/fuel/O2, solids circulation and integrated flue-gas/product balances | Partial preliminary balance |
| Physical absorption | Registry feasibility entry only | Solvent equilibrium/property data and executable model | `UNSUPPORTED` |
| Pretreatment/conditioning | Data fields and screening context exist | Cooling/quench, water condensation, contaminant removal, pressure drop and utilities are not executable validated unit models | `OUTSIDE_CURRENT_MODEL_CAPABILITY` |
| CO2 compression/delivery | Simple \(\dot V\Delta P/\eta\) estimate and an MEA compression regression | Staged real-gas compression, interstage cooling, dehydration, product-specification and delivery interface | Preliminary estimate only |

The model registry is in `backend/app/services/engineering_models.py::model_registry`;
execution is dispatched by `execute_model`. The explicit registry entries
`TSA-CONFIG-1` and `PHYS-ABSORPTION-1` are unsupported. A `preliminary`
registry status is not equivalent to independent validation.

## 5. Equipment design map

| Equipment | Existing equations | Missing for a defensible design |
|---|---|---|
| Adsorber/column | Area, diameter, volume from supplied flow, superficial velocity and height; benchmark Ergun calculation | Flow distribution, packing/bed dimensions from performance, flooding/pressure drop validation, material of construction, vessel thickness, pressure code, design margins |
| Heat exchanger | \(A=Q/(U\Delta T_\mathrm{lm})\) with user-supplied LMTD and U | LMTD calculation, correction factor, thermal/hydraulic rating, fouling, phase change, exchanger configuration |
| Pump | Hydraulic power from supplied density, head, flow, efficiency | System curve, pump curve, NPSH, motor selection and mechanical design |
| Compressor | Volumetric pressure-work screening or MEA regression | Isentropic/polytropic real-gas stage model, efficiencies, staging/intercooling, discharge temperature, surge and delivery spec |
| Packed bed | Ergun pressure gradient | Particle shape/size distribution, compressibility, wall effects, bed support, validated pressure-drop range |
| Tanks, knockout drums, filters, piping, valves, coolers, reactors | No general equipment sizing implementation identified | No sizing claim; specify process duty and source/model before implementation |

All current sizing is `PRELIMINARY_ENGINEERING` or `CONCEPTUAL`; none is
`DETAILED_ENGINEERING`.

## 6. Energy and utilities

- The generic energy service calculates explicit sensible terms only. It
  requires a boundary, reference states, a duty method, mass flow, heat
  capacity, temperature difference, and a valid capture flow.
- Phase 3 supports explicitly supplied specific electricity and thermal duty,
  utility prices, operating hours, and electricity emission factors. The
  captured CO2 rate is derived from the scenario; energy/cost unit conversions
  are retained.
- The cement benchmark calculation reports workbook values and separate
  formula-derived values. It must not be interpreted as a complete adsorption
  energy model.
- Thermal and electrical energy must remain separately labelled. Specific
  values are only comparable with matching denominators, boundaries, and
  captured/avoided CO2 bases.
- Steam, cooling water, vacuum, blower and compression duties are not all
  derived from first principles. Several workbook/model values are reported
  references or assumptions.

Relevant code: `engineering.calculate_energy_balance`,
`phase3.calculate_energy_phase3`, `engineering_models.execute_mea`,
`engineering_models.execute_psa`, and `industrial_case.calculate_cement_benchmark_case`.

## 7. TEA equation map and boundary

The available TEA calculations accept source-described monetary inputs and
calculate CRF, annualized CAPEX, explicit OPEX, NPV/payback, and cost per tonne.
They do **not** establish equipment purchase cost correlations, inflation
escalation, finance/tax treatment, or detailed plant economics. The project
boundary must be the incremental capture island unless a different boundary
is explicitly requested. Optional CO2 transport and storage must remain
separate.

Current code does not establish a complete, validated CAPEX estimate from
calculated equipment duties and dimensions. Benchmark workbook CAPEX values
are reported inputs, not a sourced cost-estimation correlation.

## 8. Environmental calculation map

The available services calculate indirect energy emissions from an explicitly
supplied factor and net avoided emissions from a stated baseline, residual
direct emissions, and attributable emissions. They distinguish capture from
storage/utilization allocation and guard against allocation fractions above
one. Electricity-only results are not full lifecycle results.

Missing factors and boundaries block results; no generic grid factor is
substituted. `kg CO2e/kWh` is not silently treated as `kg CO2/kWh`.

## 9. Unit and dimensional audit / historical cases

| Historical case | Inspection result |
|---|---|
| 340,000 Nm3/h versus nominal 94.4 Nm3/s | Workbook extraction test retains raw text `340,000 (Nominal: 94.4 Nm³/s)` and normalizes to 340,000 Nm3/h (94.444... Nm3/s). The workbook parser `_normal_flow_nm3_h` prefers the primary 340,000 Nm3/h value and does not treat 94.4 as Nm3/h. Test: `test_supplied_workbook_is_interpreted_with_cells_units_and_reference_classification`. |
| Normal-volume reference conditions | Generic molar balance requires explicit absolute reference temperature and pressure; gauge pressure is rejected. Before this audit, `engineering_models.common_feed` separately used a fixed 22.414 Nm3/kmol conversion. That path was corrected to call the explicit-reference molar-balance service and now blocks if the reference state is absent. See `test_mea_model_blocks_normal_volume_flow_without_reference_state` and `test_mea_model_converts_normal_volume_flow_at_explicit_reference_state`. |
| Regeneration-energy factor of 1000 | Phase 3 explicitly converts GJ/t CO2 to MJ/t with a factor of 1000 and GJ/t to J/kg with the dimensionally corresponding factor of 1,000,000. The targeted unit-conversion test passes. No remaining factor defect was established in this path. The historical benchmark's boundary/source still needs review. |
| Steam ratio 0.48 kg/kg and 58,000 kg/h | Benchmark code calculates a scenario steam rate as captured kg/h × supplied kg/kg ratio, then calculates latent duty with kJ/kg. It separately parses and reports the workbook's 58,000 kg/h value. These are separate bases; the audit does not force them to match. No independent source basis was acquired to decide whether the ratio applies to that flow. |
| Ergun particle diameter | Benchmark code parses the nominal cylindrical-extrudate diameter explicitly and converts mm to m; it does not intentionally select a particle-size-range minimum. The generic API requires explicit SI particle diameter and a caller-supplied source string. No independent packed-bed benchmark or focused parser regression test was run here. |
| Sensible heat | Workbook-specific calculation uses \(m C_p \Delta T\), with worksheet mass basis and average heat capacity, and reports per-bed and total mass results separately. The generic service uses explicitly supplied kg/s, kJ/(kg K), and K. The workbook result is not independently benchmarked; cycle/bed accounting remains a limitation. |

Unit behavior is not uniform across all model paths. In particular,
`engineering_models.common_feed` now requires explicit normal reference state
for normal-volume flow; actual-volume flow still blocks because its operating
state is not used to derive molar flow in that model. Mole/mass conversion
requires explicit molecular weights. Wet/dry basis must be stated.

No undocumented benchmark mismatch was “fixed” by forcing code outputs to
match workbook references.

## 10. Missing equations and implementation gaps

The following scientific calculations are within the agreed workflow but are
not established as executable, validated models by the inspected code:

- Plant data reconciliation, sensor uncertainty propagation, mass-balance
  reconciliation, and robust wet/dry normalization across mixed data sources.
- Real-gas compressibility/fugacity, validated gas mixture heat capacity,
  viscosity, enthalpy, dew point, and water/condensation properties.
- Gas-liquid equilibrium, Henry/VLE models, MEA chemical equilibrium, reaction
  heat, liquid loading balance, water balance, and absorber/stripper mass
  transfer.
- PSA/VSA cyclic equilibrium and working capacity, breakthrough, cycle
  productivity, bed thermal and mass-transfer balances, and validated
  pressure/vacuum equipment duties.
- TSA executable model and condition-specific sorbent cycling.
- Membrane area/flux coupling, module pressure drop, and multistage/recycle
  balances.
- Calcium-looping cyclic deactivation, complete solids, oxygen, fuel and
  calciner-heat balances.
- Pretreatment, contaminant removal, gas cooling/quenching, condensate, and
  utility models.
- Detailed CO2 dehydration, real-gas compression and delivery-specification
  calculations.
- Capture-island equipment cost correlations with documented price year,
  scale/capacity range, currency, and process boundary.
- A complete environmental boundary and lifecycle inventory.
- Evidence-backed feasibility constraints, uncertainty propagation, and
  comparable scenario Pareto/ranking methods.

Where an input is not derivable from an accepted equation and known data, it
must remain a named blocker with affected downstream calculations; it must
not be filled with a benchmark or arbitrary default.

## 11. Unsupported calculations and model limitations

- `engineering.calculate_capture_optimization` intentionally returns
  `blocked` without a validated model, objective, bounds, constraints, and
  domain. Other scenario-optimization code must not be interpreted as a
  universal CCUS optimization result.
- TSA and physical absorption have registry/configuration records, not
  executable validated models.
- PSA and VSA must not be conflated: the model registry exposes separate IDs,
  but the inspected implementation routes both through `execute_psa`; this
  does not establish a separately calibrated VSA model.
- The calcium-looping implementation is not a full integrated process model.
- Membrane execution is a single-stage component balance, not a process
  flowsheet or module-area design.
- The technology screener is a reference-data/rule comparison. It does not
  prove process feasibility or model availability.
- Frontend topology and 3D/diagram geometry are visualization and
  process-synthesis rules, not physical equipment sizing.
- Existing model tests cover code behavior, numerical invariants and selected
  regression values. They are not independent validation unless the test's
  expected value is traced to an inspected scientific source and method.

## 12. Source acquisition and verification

### Retrieved and inspected

1. **NIST Chemistry WebBook, SRD 69.** “Carbon dioxide,” CAS 124-38-9,
   molecular weight 44.0095. Official URL:
   <https://webbook.nist.gov/cgi/cbook.cgi?ID=C124389&Mask=1>. The WebBook
   page's CO2 identity and molecular-weight field were inspected. This is
   evidence for the molecular-weight constant used by CARBONWISE; it does not
   verify a process equation.
2. **Gkotsis, P.; Peleka, E.; Zouboulis, A. (2023).** “Membrane-Based
   Technologies for Post-Combustion CO2 Capture from Flue Gases: Recent
   Progress in Commonly Employed Membrane Materials.” *Membranes* 13(12), 898.
   DOI: <https://doi.org/10.3390/membranes13120898>. Full text:
   <https://pmc.ncbi.nlm.nih.gov/articles/PMC10744594/>. Sections 2.1, 3.1,
   3.2, 4.3 and Table 2 were inspected. Table 2 is review-compiled evidence
   with limited condition metadata; it is not the primary source for its
   cellulose-acetate row and does not validate CARBONWISE's membrane equation.

### Sources present as metadata in the repository; equation not reverified here

`backend/app/services/engineering_models.py::SOURCES` lists:

- University of Wyoming / IECM, *Amine-based Post-Combustion CO2 Capture —
  Technical Documentation* (2019), official PDF:
  <https://www.uwyo.edu/iecm/_bfiles/documentation/201901_iecmtd_amine-based-co2-cap.pdf>.
  The code's source metadata points to Section 3.4 and Table 2. The report
  content was not available as readable text in this audit, so the exact
  coefficient transcription, equation labels, units and calibration data
  remain **not independently verified** here.
- University of Wyoming / IECM, *Solid Sorbents with Pressure Swing
  Adsorption — Technical Documentation* (2017), official PDF:
  <https://www.uwyo.edu/iecm/_bfiles/documentation/201711_iecmtd_solid-sorbents-psa-models.pdf>.
  The code metadata points to Equations 1–5 and a coefficient table. The
  equation text, coefficient transcription and calibration ranges were not
  independently inspected here.
- University of Wyoming / IECM, *Calcium Looping Cycle for Post-Combustion CO2
  Capture — Technical Documentation* (2017), official PDF:
  <https://www.uwyo.edu/iecm/_bfiles/documentation/201711_iecmtd_post-comb-chem-loop-models.pdf>.
  The code metadata points to equations 1–20 and 24–31. Exact equation text
  and complete balance scope remain to be independently checked.

The code's claims such as `downloaded_and_text_inspected` are project
metadata, not a substitute for re-inspection of the source during a scientific
verification. Internal engineering workbooks and code constants are not
independent scientific citations. No DOI or source location is invented to
fill a missing citation.

## 13. Database, tests, and validation status

### Database and migration

- The new equation/source/source-link tables provide normalized catalog
  records.
- `engineering_reference_records` stores source workbook, sheet, row, values,
  and workbook hash. It is a raw reference-row catalog, not an equation
  catalog.
- `EngineeringModelRun` stores project/scenario execution provenance, inputs,
  outputs, assumptions, source IDs, status, and model version. It is not a
  reusable source-verified equation record.
- Equation-source metadata in `engineering_models.py` is static Python data.
- A repeat-safe importer and `GET /api/engineering-equations` endpoint are
  implemented; calculation runs embed the equation records used by the
  calculation.
- The isolated SQLite test applied the new migration and imported all four
  equation records twice. No user/application database was connected to,
  migrated, or modified.
  The existing `docs/MATERIAL_EVIDENCE_ACQUISITION_REPORT.md` reports that the
  configured local database was missing `material_property_evidence`; that
  state was not rechecked in this audit.

### Tests run for this change

Command:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests\test_engineering_models.py -q
```

Result: **9 passed**. This includes two new normal-volume reference-state
regressions:

- `test_mea_model_blocks_normal_volume_flow_without_reference_state`
- `test_mea_model_converts_normal_volume_flow_at_explicit_reference_state`

Full backend suite:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q
```

Result: **197 passed**, with 6 pre-existing Starlette deprecation warnings.

Earlier migration test:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests\test_migrations.py -q
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini heads
```

That checkpoint passed at revision `20261203_15`. The new migration/import
test now passes at revision `20261204_16`; no migration was applied to the
configured application database.

Frontend:

```powershell
npm test
npm run build
```

The earlier frontend suite had 44 passing tests. After adding the equation
catalog view and API test, **45 passed**; TypeScript check and Vite production
build succeeded. Vite reports a chunk-size warning for bundles over 500 kB.
Current targeted backend validation: **29 passed** across
`test_engineering.py` and `test_migrations.py`. The complete backend suite has
not been rerun after these equation-catalog changes.

### Independent-validation status

`EQ-GAS-IDEAL-001` is source-verified and benchmark-checked against OpenStax
Example 9.9. Its test checks the existing molar-flow implementation against
the source's rounded methane example. This validates only the ideal-gas
conversion at the stated reference state, not a CCUS separation process,
real-gas behavior, or equipment design. The three HFMC records are
source-verified but blocked and not independently validated because the
corresponding spatial process model is not implemented. The other observed
patterns remain unverified against equation-specific sources.

## 14. Final coverage matrix

| Workflow domain | Equation coverage | Source coverage | Code mapping | Unit validation | Test coverage | Remaining blockers |
|---|---|---|---|---|---|---|
| Industrial ingestion / project basis | Partial | Workbook and NIST constant; one generic ideal-gas relation | Extraction, workbook loader, data access, units | Partial; 340,000 Nm3/h parsing tested | Focused extraction tests | Full provenance/reconciliation and reference-state consistency |
| Screening | Rule-based partial pressure / eligibility | Reference workbooks, not equation-specific citations | `technology_screening.py` | Some pressure/fraction guards | Technology screening tests | No performance model validation |
| Material qualification | Evidence gates; no material property equation library | Limited inspected sources; review table is not primary data | `material_selection.py`, evidence model/services | Property-dependent and condition gates | Material tests | Evidence acceptance and condition-compatible data per material |
| MEA | Source regressions in code | Metadata only in this audit | `engineering_models.execute_mea` | Mixed; units/default assumptions need verification | Model tests | Source reinspection, independent benchmark, full process/column/heat balance |
| PSA/VSA/TSA | PSA regression; VSA not separately established; TSA unsupported | Metadata only in this audit | `engineering_models.execute_psa`; registry | Partial | Model tests | Separate VSA evidence, cyclic beds, TSA model |
| Membrane | Single-stage permeance balance; three HFMC-specific reference equations/metrics | HFMC CFD paper equations inspected; standalone membrane source not verified | `engineering_models.execute_membrane`; HFMC records have no implementation | GPU conversion and mass balance tested; HFMC records blocked | Model tests | Primary condition-compatible standalone membrane evidence, area and process model |
| Calcium looping | Partial stoichiometric balance | Metadata only | `engineering_models.execute_calcium_loop` | Partial | Stoichiometric test | Calciner heat/O2/fuel/solids and cyclic deactivation |
| Pretreatment / conditioning | Mostly absent | No equation-specific source acquisition | No executable unit model identified | Not applicable | None | Cooling, condensation, contaminant removal, utilities |
| Equipment design | Basic column/HX/compressor/pump; Ergun | No independently inspected design equation source | `engineering.calculate_equipment_sizing`, `adsorption_science.ergun_pressure_drop` | Input-unit checks, limited | Equipment/Ergun tests | Design ranges, vendor/mechanical checks, sourced correlations |
| Energy / utilities | Explicit sensible duty and supplied utility accounting | No equation-specific source verification | `engineering.calculate_energy_balance`, `phase3.calculate_energy_phase3` | Several conversions covered | Engineering/Phase 3 tests | Complete process energy integration and material-specific duties |
| CO2 compression / delivery | Simplified estimates | No independent source check | MEA regression and equipment screening | Partial | Model tests | Real-gas, stages, dehydration, product specs |
| TEA | CRF, NPV, cost normalization | User-provided source metadata only | `phase3.py`, `engineering.calculate_economics` | Currency/year/basis guards | TEA tests | CAPEX correlations and comparable capture-island boundary |
| Environmental accounting | Indirect emissions and avoided emissions | Factor required from caller; no universal factor | `engineering.py`, `phase3.py` | Unit/boundary checks | Carbon tests | Full boundary/LCA and upstream/material emissions |
| Scenario comparison / optimization | Incompatibilities shown; generic capture optimizer blocked | Not applicable | `engineering.py`, `phase3.py`, API comparison | Boundary completeness partial | Phase 3/process tests | Feasibility model and justified objective/constraints |
| Synthesis / Process Designer / reports | Topology rules and persisted outputs | Not physical-equation sources | `processTopology.ts`, `processDesignerData.ts`, report services | Data display only | Frontend/process tests exist | Automated validated process synthesis and complete calculation trace |

## 15. Required follow-up to reach completion

1. The normalized equation/source schema, source relationship, and
   idempotent importer are now present; the importer was tested against an
   isolated SQLite database after applying migrations. Do not apply a
   migration or import to a user/application database without authorization.
2. Retrieve and inspect equation-bearing primary sources, technical reports,
   and standards across each unresolved domain; record exact equation/page/
   table locations and reconcile units, coefficients, and validity ranges.
3. Add source-value tests for every retained implementation, and resolve the
   remaining unit/basis defects, including steam circulation, Ergun particle
   basis, and sensible-heat cycle basis.
4. Implement only missing models supported by qualified data and sources;
   keep unsupported technologies blocked.
5. Continue acquiring and integrating each supported equation with its
   equation ID/version, source, assumptions, validity and limitations; do not
   associate contextual equations as though the calculation executes them.
6. Validate subsequent work in isolated migration databases and only later
   migrate an authorized non-production application database.

Until those actions are complete, the accurate project status is **partial
equation library with one implemented, benchmark-checked fundamental relation
and three source-verified but blocked HFMC-specific relations/metrics**, not a
complete verified equation library.

## 16. Acquired and catalogued equation records

### 16.1 Ideal-gas reference-state flow conversion

| Field | Record |
|---|---|
| Equation ID / version | `EQ-GAS-IDEAL-001` / `1.0.0` |
| Domain / subdomain | Thermodynamics and physical properties / ideal-gas reference-state flow conversion |
| Name | Ideal gas law |
| Source expression | \(P V = n R T\) |
| Implemented flow form | \(\dot n = \dot V P_\mathrm{ref}/(R T_\mathrm{ref})\) |
| Variables | \(P\): absolute pressure, Pa; \(V\): volume, m3; \(n\): amount, kmol; \(R\): universal gas constant, Pa·m3/(kmol·K); \(T\): absolute temperature, K; dotted values are rates, with \(\dot V\) in m3/s and \(\dot n\) in kmol/s |
| Required inputs / outputs | Reference-state volumetric flow, absolute reference pressure, absolute reference temperature → total molar flow |
| Purpose / technology | Convert explicitly normalized gas flow to total molar flow; technology-independent feed-basis calculation |
| Workflow stages | 3. Project Engineering Design Basis; 4. Flue-gas characterization and thermodynamic properties; 9. Overall and component mass balances |
| Assumptions | Ideal gas at the declared reference state; absolute pressure; absolute temperature; consistent wet/dry basis |
| Validity | Source gives qualitative guidance only: ideal behavior is reasonable at relatively low pressure and high temperature. It supplies no numerical threshold. |
| Limitations | Not a real-gas EOS; do not infer missing normal-volume conditions or mixture mass without molecular weights. Component-flow multiplication by supplied mole fractions is a separate relation and is not supported by this source record. |
| Source location | OpenStax, *Chemistry 2e*, Section 9.2, “The Ideal Gas Law”; Example 9.9. No formal equation number is printed. |
| Source/verification | Retrieved and inspected; source expression and assumptions checked. Example 9.9 was recalculated at its published rounding precision. |
| Implementation | `backend/app/services/engineering.py`, `calculate_molar_balance`; persisted per-run method includes equation ID and version. |
| Registration / UI | Normalized source/equation/source-link tables; repeat-safe importer; equation metadata is included with the calculation run and shown in Process Designer. |
| Status | `SOURCE_VERIFIED`, `IMPLEMENTED`, `UNIT_TESTED`, `INDEPENDENTLY_VALIDATED` (worked-example check only), `REGISTERED` (isolated test DB), `FRONTEND_VISIBLE` (production build passed). |

### Source benchmark

OpenStax Example 9.9 gives 655 g CH4 at 25 °C and 745 torr, calculates
40.8 mol, and rounds the ideal-gas volume to \(1.02\times10^3\) L. Reversing
the relation with the rounded reported values (0.980 atm, 298 K, 1.02e3 L)
gives about 40.9 mol. The approximately 0.2% difference is consistent with
the worked example's rounded values. The test adapts the example to a one-second
flow basis and checks the `calculate_molar_balance` output within that
rounding tolerance; this does not validate any capture technology model.

### 16.2 Transient continuity for the cited HFMC model

| Field | Record |
|---|---|
| Equation ID / version | `EQ-HFMC-CONTINUITY-001` / `1.0.0` |
| Expression | \(\partial \rho_i/\partial t + \nabla\cdot(\rho_i \mathbf{u}_i)=0\) |
| Variables / units | \(\rho_i\): phase density, kg/m3; \(t\): s; \(\mathbf{u}_i\): phase velocity, m/s; \(\nabla\): spatial operator, 1/m; residual: kg/(m3·s) |
| Purpose | Transient local mass conservation for each phase in the paper's 3D hollow-fiber membrane-contactor CFD model |
| Source location | Bozonc et al. (2024), Section 2.1, “Continuity Equation”, Equation (1) |
| Applicability and assumptions | Gas/liquid phases; source model assumes isothermal conditions, non-wetted membranes, Henry-law CO2 solubility in aqueous MEA, and fully developed laminar flow |
| Source operating example | 1–3 L/min gas; 10–30 L/h liquid; 10 vol% CO2; 5 wt% MEA; 298 K; 1 bar. These are that study's conditions, not universal bounds. |
| Implementation / status | No transient spatial CFD solver exists in CARBONWISE. `SOURCE_VERIFIED`, `REGISTERED`, `FRONTEND_VISIBLE`, `BLOCKED`; not used to produce any current calculation result. |
| Independent validation | Not performed because there is no corresponding implementation to compare. |

This is not the solution-diffusion membrane flux equation and does not
establish standalone membrane separation capability.

### 16.3 Reactive liquid-shell species transport

| Field | Record |
|---|---|
| Equation ID / version | `EQ-HFMC-SPECIES-TRANSPORT-001` / `1.0.0` |
| Expression | \(\partial c_j/\partial t+\nabla\cdot(-D_{j,L}\nabla c_j)+\mathbf{u}\cdot\nabla c_j=R_j\) |
| Variables / units | \(c_j\): liquid species concentration, mol/m3; \(t\): s; \(D_{j,L}\): liquid diffusivity, m2/s; \(\mathbf{u}\): liquid velocity, m/s; \(R_j\): volumetric reaction production rate, mol/(m3·s); \(\nabla\): spatial operator, 1/m |
| Purpose | Transient reactive species balance in the aqueous-MEA liquid shell of the cited HFMC model |
| Source location | Bozonc et al. (2024), Section 2.5, “Species Transport—Shell”, Equation (9) |
| Applicability and assumptions | Three-dimensional HFMC with liquid shell flow; source model assumes isothermal operation, non-wetted membrane and fully developed laminar flow |
| Implementation / status | No spatial transient solver or source-specific reaction-rate model exists in CARBONWISE. `SOURCE_VERIFIED`, `REGISTERED`, `FRONTEND_VISIBLE`, `BLOCKED`; not executed |
| Independent validation | Not performed; no corresponding implementation or independently reproduced benchmark is available |

### 16.4 HFMC concentration-removal efficiency

| Field | Record |
|---|---|
| Equation ID / version | `EQ-HFMC-REMOVAL-EFFICIENCY-001` / `1.0.0` |
| Expression | \(\eta_{\mathrm{CO2}}=(1-C_{\mathrm{CO2,outlet}}/C_{\mathrm{CO2,inlet}})\times100\%\) |
| Variables / units | Inlet and outlet CO2 concentrations in the same concentration unit and measurement basis; result is percent |
| Purpose | Reproduce the concentration-decrease metric reported for the paper's HFMC simulations |
| Source location | Bozonc et al. (2024), Equation (14); validation discussion in Section 3.1 |
| Applicability and assumptions | Cited aqueous-MEA HFMC model and experimental comparison only; consistent inlet/outlet concentration basis required |
| Limitation | This is not a CO2 mass-flow rate, recovery, product purity, or avoided-emissions calculation. It cannot replace inlet/outlet component-flow balances. |
| Implementation / status | No HFMC model produces this output in CARBONWISE. `SOURCE_VERIFIED`, `REGISTERED`, `FRONTEND_VISIBLE`, `BLOCKED`; not executed |
| Independent validation | The paper reports comparison against experimental data, but CARBONWISE has not reproduced that dataset/model independently |

The current molar-balance implementation also calculates component molar
flows from supplied mole fractions. That separate relation is not covered by
the ideal-gas source record and remains in the unverified mass/component-
balance gap.

## 17. Incremental validation performed

- `backend\tests\test_engineering.py::test_molar_balance_matches_openstax_ideal_gas_example`
  passed. It converts the rounded OpenStax Example 9.9 values to a one-second
  flow basis and returns `0.0408782608595783 kmol/s`, consistent with the
  rounded source amount of 40.8 mol.
- `backend\tests\test_migrations.py` passed with a fresh SQLite database,
  applying migrations through `20261204_16`, importing all four equation records
  twice, confirming the second import inserted zero duplicates, then
  downgrading the isolated database to base.
- Frontend tests: 45 passed. Production build/type-check passed. The existing
  Vite large-chunk advisory remains.
- No migration or catalog import was run against a user/application database.
