# CARBONWISE Equation Source Register

**Scope:** equation-specific external sources actually retrieved and inspected
for this acquisition increment. Search metadata is kept separate from
source-verified equation evidence.

## Verified equation-source relationships

### EQ-GAS-IDEAL-001 — Ideal gas law

| Field | Verified record |
|---|---|
| Equation | \(PV=nRT\); implemented flow form \(\dot n=\dot V P_\mathrm{ref}/(RT_\mathrm{ref})\) |
| Source | Paul Flowers, Klaus Theopold, Richard Langley, and William R. Robinson, *Chemistry 2e* |
| Year / publisher | 2019; OpenStax, Rice University |
| DOI | None identified for the online textbook section |
| Stable URL | https://openstax.org/books/chemistry-2e/pages/9-2-relating-pressure-volume-amount-and-temperature-the-ideal-gas-law |
| Exact location | Section 9.2, “The Ideal Gas Law”; Example 9.9. The source does not assign a formal equation number to \(PV=nRT\). |
| Retrieval / inspection | Retrieved as readable full section content. The equation, variable definitions, units for common forms of \(R\), ideal-gas assumptions, low-pressure/high-temperature qualitative caveat, standard conditions note, and Example 9.9 were inspected. |
| License | CC BY-NC-SA 4.0, as stated on the OpenStax *Chemistry 2e* preface page. |
| Applicability | The equation is applicable to ideal-gas basis conversion at the stated reference state. The book is a general chemistry textbook, not a flue-gas design standard or process-model validation source. |
| Source verification | `SOURCE_VERIFIED` |
| Independent check | Example 9.9 publishes 655 g CH4, 25 °C, 745 torr, 40.8 mol, and a rounded volume of \(1.02\times10^3\) L. Reversing the relation using the rounded volume and conditions gives about 40.9 mol. The implementation test uses a one-second rate basis and is within the source's rounding precision. |
| Independent validation status | `INDEPENDENTLY_VALIDATED` for the ideal-gas numerical conversion only; not a CCUS model validation. |
| Current implementation | `backend/app/services/engineering.py::calculate_molar_balance` |
| Scope note | The implementation also distributes total molar flow by supplied mole fractions; that separate component-flow relation is not covered by this source record and remains unverified. |

### EQ-HFMC-CONTINUITY-001 — Transient mass continuity

| Field | Verified record |
|---|---|
| Equation | \(\partial\rho_i/\partial t+\nabla\cdot(\rho_i\mathbf{u}_i)=0\) |
| Source | Alexandru-Constantin Bozonc, Vlad-Cristian Sandu, Calin-Cristian Cormos, and Ana-Maria Cormos, “3D-CFD Modeling of Hollow-Fiber Membrane Contactor for CO2 Absorption Using MEA Solution” |
| Year / publication | 2024; *Membranes*, 14(4), Article 86; MDPI |
| DOI | [10.3390/membranes14040086](https://doi.org/10.3390/membranes14040086) |
| Stable full-text URL | https://pmc.ncbi.nlm.nih.gov/articles/PMC11052018/ |
| Exact location | Section 2, “Mathematical Model Approach”; Section 2.1, “Continuity Equation”; Equation (1). |
| Retrieval / inspection | Europe PMC full-text XML was retrieved. The equation's MathML and adjacent text identifying it as the gas- and liquid-phase continuity equations solved in dynamic conditions were inspected. |
| License | CC BY 4.0, stated in the article. |
| Source assumptions | The study assumes isothermal fluids, non-wetted membranes, Henry-law CO2 solubility in aqueous MEA, and fully developed laminar flow in both phases. |
| Source conditions | The paper lists 1–3 L/min gas, 10–30 L/h liquid, 10 vol% CO2, 5 wt% MEA, 298 K, and 1 bar. These are study conditions, not universal equation validity bounds. |
| Applicability | Transient local conservation in a 3D aqueous-MEA hollow-fiber membrane contactor CFD model. It is not the solution-diffusion membrane equation and is not a general packed-column or PSA model. |
| Source verification | `SOURCE_VERIFIED` |
| Independent check | No source-to-implementation comparison was possible because CARBONWISE has no corresponding transient spatial CFD solver. |
| Independent validation status | `BLOCKED` |
| Current implementation | None. The equation is catalogued as a source-verified but unsupported reference. |

### EQ-HFMC-SPECIES-TRANSPORT-001 — Liquid-shell reactive species balance

| Field | Verified record |
|---|---|
| Equation | \(\partial c_j/\partial t+\nabla\cdot(-D_{j,L}\nabla c_j)+\mathbf{u}\cdot\nabla c_j=R_j\) |
| Source | Alexandru-Constantin Bozonc, Vlad-Cristian Sandu, Calin-Cristian Cormos, and Ana-Maria Cormos, “3D-CFD Modeling of Hollow-Fiber Membrane Contactor for CO2 Absorption Using MEA Solution” |
| Year / publication | 2024; *Membranes*, 14(4), Article 86; MDPI |
| DOI / URL | [10.3390/membranes14040086](https://doi.org/10.3390/membranes14040086); https://pmc.ncbi.nlm.nih.gov/articles/PMC11052018/ |
| Exact location | Section 2.5, “Species Transport—Shell”, Equation (9). |
| Retrieval / inspection | Europe PMC full-text XML was retrieved; the displayed MathML and adjacent model description were inspected. The text identifies diffusion, convection, and a reaction-rate source in the liquid shell. |
| Variables / units | \(c_j\), molar concentration (mol/m3); \(t\), s; \(D_{j,L}\), liquid diffusivity (m2/s); \(\mathbf{u}\), liquid velocity (m/s); \(R_j\), volumetric species production rate (mol/(m3 s)); \(\nabla\), spatial operator (1/m). These are consistent SI units for the source model variables. |
| Applicability / assumptions | Liquid shell of the cited aqueous-MEA HFMC model; isothermal, non-wetted membrane, fully developed laminar flow. The equation requires a spatial solver and a separate reaction-rate model. |
| Source conditions | The article's study includes 5 wt% MEA, 298 K, 1 bar, 1–3 L/min gas and 10–30 L/h liquid. These are study conditions, not generic limits for the balance law. |
| Source verification / independent validation | `SOURCE_VERIFIED`; no CARBONWISE implementation or independent solver benchmark exists, so independent validation is `BLOCKED`. |
| Current implementation | None; catalogued as a blocked reference. |

### EQ-HFMC-REMOVAL-EFFICIENCY-001 — HFMC concentration-removal efficiency

| Field | Verified record |
|---|---|
| Equation | \(\eta_{\mathrm{CO2}}=(1-C_{\mathrm{CO2,outlet}}/C_{\mathrm{CO2,inlet}})\times100\%\) |
| Source | Bozonc et al., “3D-CFD Modeling of Hollow-Fiber Membrane Contactor for CO2 Absorption Using MEA Solution” |
| Year / publication | 2024; *Membranes*, 14(4), Article 86; MDPI |
| DOI / URL | [10.3390/membranes14040086](https://doi.org/10.3390/membranes14040086); https://pmc.ncbi.nlm.nih.gov/articles/PMC11052018/ |
| Exact location | Equation (14); model-validation discussion in Section 3.1. |
| Retrieval / inspection | Full-text XML and equation MathML were inspected. The paper labels this a CO2 capture-rate percentage based on inlet and outlet concentrations; the catalog calls it concentration-removal efficiency to distinguish it from mass-flow capture rate. |
| Variables / units | Inlet and outlet concentrations in the same concentration unit and measurement basis; output in percent. |
| Applicability / limitation | The cited aqueous-MEA HFMC model only. This concentration ratio does not calculate captured component mass flow, recovery, purity, or avoided emissions and cannot replace component-flow balances. |
| Source verification / independent validation | `SOURCE_VERIFIED`; the paper reports comparison with experimental data, but CARBONWISE has not reproduced the model or data, so independent validation is `BLOCKED`. |
| Current implementation | None; the catalog entry is a blocked reference, not an output from a CARBONWISE HFMC calculation. |

## Search leads that are not verified equation sources

These are bibliographic discovery results only. The underlying equation text
was not retrieved and inspected in this increment, so none can be cited as
support for a formula or coefficient.

| Domain | Discovery lead | Discovery identifier / access note | Status |
|---|---|---|---|
| MEA rate-based absorption | Moioli, Pellegrini, and Gamba, “Simulation of CO2 Capture by MEA Scrubbing with a Rate-Based Model” (2012) | DOI `10.1016/j.proeng.2012.07.558`; OpenAlex listed a ScienceDirect PDF location | `SOURCE_IDENTIFIED_NOT_RETRIEVED` for equation evidence |
| PSA | Chung, Kim, and Lee, “First-principles based surrogate modeling of pressure swing adsorption processes for CO2 capture” (2022) | DOI `10.1016/j.ifacol.2022.07.462`; bibliographic search result only | `SOURCE_IDENTIFIED_NOT_RETRIEVED` |
| PSA | Riboldi and Bolland, “Evaluating Pressure Swing Adsorption as a CO2 separation technique in coal-fired power plants” (2015) | DOI `10.1016/j.ijggc.2015.02.001`; repository landing page discovered, underlying text not inspected | `SOURCE_IDENTIFIED_NOT_RETRIEVED` |
| Polymeric membranes | Han and Ho, “Polymeric membranes for CO2 separation and capture” (2021) | DOI `10.1016/j.memsci.2021.119244`; accepted manuscript location discovered, not inspected | `SOURCE_IDENTIFIED_NOT_RETRIEVED` |
| Calcium looping | Erans, Manovic, and Anthony, “Calcium looping sorbents for CO2 capture” (2016) | DOI `10.1016/j.apenergy.2016.07.074`; repository PDF location discovered, not inspected | `SOURCE_IDENTIFIED_NOT_RETRIEVED` |
| Packed-bed hydraulics | Erdim, Akgiray, and Demir, “A revisit of pressure drop-flow rate correlations for packed beds of spheres” (2015) | DOI `10.1016/j.powtec.2015.06.017`; repository metadata discovered, not inspected | `SOURCE_IDENTIFIED_NOT_RETRIEVED` |

Crossref, OpenAlex, and Europe PMC search results were used for discovery.
Search snippets and metadata are not treated as source inspection or
verification. The 2024 membrane-contactor paper was retrieved and inspected;
its continuity equation, reactive species-transport equation, and
concentration-removal metric are individually registered above. Other
equations visible in that paper, including transfer-resistance expressions
and correlations, have not yet been assessed for variable definitions,
original-source provenance, or applicability and are not registered.
