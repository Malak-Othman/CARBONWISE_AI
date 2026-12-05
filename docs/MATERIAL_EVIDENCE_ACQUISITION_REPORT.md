# Material Evidence Acquisition and Model Execution Report

## Outcome

Scientific values were inspected in an existing primary-source manuscript and an
accessible peer-reviewed review. They are useful evidence candidates, but they
have **not** been registered, reviewed, or accepted in a project. No
material-specific model run was executed or persisted. The configured local
database is missing the existing `material_property_evidence` relation, no
Helwan project was found, and no authorized reviewer/project was available.

Accordingly, the traceable end-to-end chain stops before registration and
qualification. No material is declared model-ready or ranked. Existing
workbook rows and model coefficients are not treated as newly measured
properties.

## Existing model input requirements

The distinctions below reflect the current model registry and execution
guards; a screening-template property is not necessarily consumed by a model.

| Family/material scope | Mandatory properties and units | Optional qualification properties | Minimum acceptable evidence | Existing model consumption and status |
|---|---|---|---|---|
| **Aqueous amines — MEA** | Template-mandatory: chemical identity; solution concentration (**wt%**); concentration basis; CO2 equilibrium/loading data with basis and units. | Template-optional: molecular weight (**g/mol**), density (**kg/m3**), heat capacity (**kJ/kg/K**), viscosity (**mPa s**), absorption kinetics/capacity, heat of absorption (**kJ/mol CO2**), regeneration energy (**MJ/kg CO2**), vapor pressure (**kPa**), degradation, corrosion, impurity sensitivity, solvent loss/reclaiming, and operating ranges. | Exact solvent identity/formulation; concentration and explicit mass basis; equilibrium/loading measurement or source data tied to temperature, pressure, and gas composition; primary source and exact page/table/figure; review acceptance. | `MEA-IECM-2019-1` model-mandatory property is accepted concentration evidence, mapped to `mea_concentration_wt_percent`; other template properties are not model inputs. Process-mandatory run inputs: feed molar flow (**kmol/s**), CO2 mole fraction, feed temperature (**degC**), capture fraction, lean loading, and concentration. The source-documented feed CO2, temperature, capture, lean-loading, and MEA-concentration limits apply. |
| **Aqueous amines — DEA, MDEA** | Same template-mandatory properties as MEA, recorded independently for each exact solvent and formulation. | Same optional qualification fields as MEA. | Same as MEA; blended solvent composition and each component's concentration basis must be explicit. Evidence for MEA is not evidence for DEA/MDEA. | No DEA- or MDEA-specific executable model is registered. MEA regressions cannot be transferred to these solvents. No extracted values qualify. |
| **PSA/VSA — ZIF-78, Zeolite 5A, SU-MAC, other adsorbents** | Template-mandatory: exact material identity/composition; CO2 cyclic working capacity (**mol/kg**); CO2/N2 selectivity (dimensionless); capacity retention (**%**) with cycle count; operating mode. Mode-specific mandatory qualification: adsorption/desorption pressure (**bar**) and temperature (**degC**) for PSA/VSA; pressure and vacuum conditions must be explicit for VSA. | Template-optional: isotherms, kinetics, heat of adsorption (**kJ/mol**), CO2/O2 and CO2/H2O selectivity, bulk density (**kg/m3**), particle dimensions (**mm**), moisture/impurity tolerance, mechanical stability, regeneration conditions, and cost. | Primary, material-specific cyclic measurements with exact adsorbent composition, feed gas/water conditions, temperature, adsorption and regeneration pressure, measured working capacity, selectivity method, cycle count and retention; source location and reviewer acceptance. A model coefficient or name alone is not measured performance. | `PSA-IECM-2017-1` / `VSA-IECM-2017-1` process inputs: feed flow/composition/temperature, swing pressures (**bar**), capture fraction, and supported adsorbent identity. Material-specific API gate uses reviewed IECM identity only. Regression coefficients are embedded in code; measured capacity/selectivity/cyclic data are **not** consumed. Separate configurations; no breakthrough/degradation model. |
| **TSA — adsorbents** | Template-mandatory adsorption identity, composition, working capacity (**mol/kg**), and operating mode; TSA mode additionally needs adsorption/desorption temperature (**degC**). | Template-optional: cycle time, desorption heat, kinetics, and material stability. | Primary, material-specific TSA cyclic data with exact temperature swing, adsorption/desorption conditions, feed composition, working capacity, and cycle retention; source location and reviewer acceptance. | `TSA-CONFIG-1` is marked unsupported. Configuration fields do not make a validated executable TSA model. PSA/VSA regressions must not be reused as TSA. |
| **Membranes — actual material identities** | Template-mandatory: exact material identity/composition; membrane geometry; CO2 permeance (**GPU**); CO2/N2 selectivity (dimensionless); gas-mixture basis; measurement temperature (**degC**) and pressure (**bar**). | Template-optional: selective-layer thickness (**um**), support layer, CO2/O2 and CO2/H2O selectivity, feed composition, humidity, contaminant exposure, pressure limits, aging, tested duration (**h**), module characteristics, and cost. | Primary test of the exact membrane with permeance and selectivity measured under matched mixed-gas composition, temperature, feed/permeate pressures, humidity, and geometry; measurement method and exact source location; reviewer acceptance. Review-table values without conditions do not meet this threshold. | `MEM-COMPONENT-1` additionally needs component flows (**mol/s**), feed/permeate pressures (**Pa**), component permeances (**GPU**), and stage cut. Accepted mixed-gas CO2 permeance plus condition-matched selectivity can derive N2 permeance; the equation and evidence IDs are retained. Single-stage balance only, not a multistage process model. |
| **Calcium looping — CaO/limestone/dolomite sorbents** | Template-mandatory: exact identity/composition; cyclic CO2 carrying capacity (**mol/kg**); carbonation conversion versus cycle (**%**); sorbent decay (**1/cycle**); calcination and carbonation conditions. Model gate additionally requires limestone purity and the three cyclic properties. | Template-optional: initial conversion, particle dimensions (**mm**), bulk density (**kg/m3**), attrition/sintering, calcination energy, and impurity effects. | Primary, exact-sorbent, cycle-resolved measurements of capacity/conversion/decay, with carbonation and calcination temperature, pressure/CO2 partial pressure, gas composition, purity/composition, method, and source location; reviewer acceptance. | API blocks material-specific execution because the balance does not propagate cyclic capacity/deactivation and calciner heat/oxygen balances are incomplete. No material-specific calcium-looping run is supported. |

Template-mandatory refers to the current family qualification template;
model-mandatory refers to fields that the existing executable/API actually
requires. Optional fields are not substitutes for mandatory inputs. Project
feed flow/composition/temperature, swing pressures, membrane component flows,
pressures, and stage cut are run inputs, not material evidence; they must come
from a suitable project Engineering Basis or explicitly validated run inputs.

## Sources retrieved and inspected

1. **Gibson, J. A. A.; Gromov, A. V.; Brandani, S.; Campbell, E. E. B. (2015).**
   “The effect of pore structure on the CO2 adsorption efficiency of polyamine
   impregnated porous carbons.” *Microporous and Mesoporous Materials* 208,
   129–139. DOI [10.1016/j.micromeso.2015.01.044](https://doi.org/10.1016/j.micromeso.2015.01.044).
   [University of Edinburgh manuscript copy](https://www.pure.ed.ac.uk/ws/portalfiles/portal/19035533/The_effect_of_pore_structure_on_the_CO2_adsorption_efficiency_of_polyamine_impregnated_porous_carbons_UoE_Pure_2.pdf);
   inspected local copy: `external-data/gibson-2015/manuscript.txt`. This
   peer-reviewed author manuscript reports thermal-gravimetric measurements.
   The experimental section states 0.1 bar CO2 partial pressure, 0.9 bar He,
   50 cm3/min gas flow, and 90 C He regeneration before measurement. Table 5
   reports five-hour uptake at 75 C. Section 3.4 and Figure 10 report cyclic
   results at 75 C over 16 hours, four adsorption/desorption cycles, with
   two-hour adsorption steps at 0.1 bar CO2 / 0.9 bar He and desorption under
   pure He.
2. **Gkotsis, P.; Peleka, E.; Zouboulis, A. (2023).** “Membrane-Based
   Technologies for Post-Combustion CO2 Capture from Flue Gases: Recent
   Progress in Commonly Employed Membrane Materials.” *Membranes* 13(12), 898.
   DOI [10.3390/membranes13120898](https://doi.org/10.3390/membranes13120898).
   [Accessible full text at PubMed Central](https://pmc.ncbi.nlm.nih.gov/articles/PMC10744594/).
   Table 2 was inspected for reported cellulose-acetate performance; Section
   4.1 defines permeance and gives 1 GPU = 3.35e-10
   mol/(m2 s Pa). This is a review table, not a primary experiment report.
3. **University of Wyoming / IECM (2019).** *Amine-based Post-Combustion CO2
   Capture — Technical Documentation.*
   [Official PDF](https://www.uwyo.edu/iecm/_bfiles/documentation/201901_iecmtd_amine-based-co2-cap.pdf).
   The existing downloaded text was inspected for the nominal 30 wt% MEA
   Econamine FG process configuration and the modeled MEA range. These are
   process-model configurations/ranges, not new measured properties of a
   solvent sample.
4. **University of Wyoming / IECM (2017).** *Solid Sorbents with Pressure Swing
   Adsorption — Technical Documentation.*
   [Official PDF](https://www.uwyo.edu/iecm/_bfiles/documentation/201711_iecmtd_solid-sorbents-psa-models.pdf).
   The existing model source identifies coefficients for ZIF-78, Zeolite 5A,
   and SU-MAC. They are model regressions, not measured sample-specific
   values extracted for this acquisition.
5. **University of Wyoming / IECM (2017).** *Calcium Looping Cycle for
   Post-Combustion CO2 Capture — Technical Documentation.*
   [Official PDF](https://www.uwyo.edu/iecm/_bfiles/documentation/201711_iecmtd_post-comb-chem-loop-models.pdf).
   Existing code cites its mass-balance equations. No new sorbent value was
   extracted from this source in this acquisition.
6. **Erans, M.; Manovic, V.; Anthony, E. J. (2016).** “Calcium looping
   sorbents for CO2 capture.” *Applied Energy* 180, 722–742.
   [DOI 10.1016/j.apenergy.2016.07.074](https://doi.org/10.1016/j.apenergy.2016.07.074);
   [University of Valencia repository download attempted](https://roderic.uv.es/bitstreams/c6e226df-1737-419f-a440-c71cac3bf552/download).
   The download response was HTML, not a PDF, and extraction failed; no
   numerical data from this review are claimed.

### Actual extracted values

| Material | Property | Reported value (raw unit) | Normalized value/unit | Conditions and location | Interpretation |
|---|---|---:|---:|---|---|
| meso-AC-TETA(30) | CO2 uptake | 1.15 mmol/g | 1.15 mol/kg (dimensional conversion: 1 mmol/g = 1 mol/kg) | 75 C, 0.1 bar CO2, 0.9 bar He; Table 5, five-hour uptake | Primary-source adsorption uptake; not a PSA/VSA cyclic working capacity. |
| meso-AC-TETA(50) | CO2 uptake, run 1 | 1.67 mmol/g | 1.67 mol/kg | Same Table 5 conditions | Same limitation; run 2 was 1.33 mmol/g, illustrating run variability. |
| meso-AC-TETA(50) | CO2 uptake, run 2 | 1.33 mmol/g | 1.33 mol/kg | Same Table 5 conditions | Do not merge with run 1 as one value. |
| meso-AC-PEI600(100) | CO2 uptake during cyclic test | 1.22 mmol/g | 1.22 mol/kg | 75 C; 0.1 bar CO2 / 0.9 bar He adsorption; pure-He desorption; four cycles over 16 h; Section 3.4, Figure 10 | Stable over the reported four cycles, but this is He-sweep thermal/regeneration testing, not pressure/vacuum swing. |
| meso-AC-TETA(30) | Capacity change over cycles | 9% decline, cycle 1 to 4 | Not normalized | Same cyclic conditions; Section 3.4, Figure 10 | Directly reported degradation observation; insufficient to derive a general decay rate. |
| Cellulose acetate (review-table identity only) | CO2 permeance | 2.48e-7 mol/(m2 s Pa) | 741.0 GPU (rounded; calculated using the model conversion 1 GPU = 3.347e-10 mol/(m2 s Pa)) | Gkotsis et al., Table 2; no temperature, pressure, feed composition, humidity, or gas-mixture basis provided in that table | Review-compiled number; original study [84] was not retrieved here. Not qualified as mixed-gas model input. |
| Cellulose acetate (review-table identity only) | CO2/N2 selectivity | 40.17 (dimensionless) | 40.17 | Gkotsis et al., Table 2; experimental conditions not reported in table | Cannot infer mixed-gas selectivity or match it to the permeance conditions. |

The Gibson manuscript does not give a measurement uncertainty for the
individual Table 5 values; the second TETA(50) run is a separately reported
repeat, not a statistical uncertainty estimate. The membrane review table
does not provide uncertainty or test conditions for its cellulose-acetate
entry. The conversion of the Gibson uptake values above is a transparent
dimensional equivalence for reporting only. The existing evidence normalizer
does not validate `mmol/g` to `mol/kg`; these values were not submitted to it
or persisted as normalized evidence.

## Qualification, model mapping, and run status

| Evidence candidate | Existing input mapping | Evidence/review status | Model run |
|---|---|---|---|
| IECM 30 wt% MEA nominal configuration | `solvent_concentration_wt_percent` -> `mea_concentration_wt_percent` | Existing technical-model configuration; not newly registered material evidence, not reviewer accepted | None |
| Gibson meso-AC/TETA/PEI600 data | No supported PSA/VSA material input; uptake is not the IECM identity/coefficient | Extracted in source manuscript; not registered; not accepted; not compatible with an IECM supported adsorbent model | None |
| Cellulose acetate Table 2 values | Would require condition-compatible mixed-gas `co2_permeance` and `co2_n2_selectivity`; normalized permeance alone is not enough | Review-table candidate; source conditions and primary-source details absent; not registered or accepted | None |
| ZIF-78 / Zeolite 5A / SU-MAC | `model_supported_adsorbent_identity` maps to `adsorbent_id`; numerical regressions remain embedded in code | IECM model source/configuration, not newly acquired experimental material-property evidence; no project evidence accepted | None |
| Calcium-looping sorbents | Purity, cyclic carrying capacity, cyclic conversion, and decay are required by the material gate | No qualifying numerical sorbent dataset extracted; execution is explicitly blocked by current model/API limitation | None |
| DEA / MDEA | No registered executable material model | No model-compatible, qualified properties registered | None |

The existing API permits material-specific execution only with accepted
evidence. New evidence is forced into `NEEDS_REVIEW`; reviewer acceptance was
not bypassed. The model provenance path is designed to preserve evidence IDs,
source locations, conditions, and conversion details when an accepted run is
made, but **there are no persisted runs from this acquisition**. Accordingly,
the required persisted-output traceability table is:

| Material | Property | Extracted value | Unit | Source location | Evidence status | Model input | Model run |
|---|---|---:|---|---|---|---|---|
| meso-AC-TETA(30) | CO2 uptake | 1.15 | mmol/g (reporting equivalent 1.15 mol/kg) | Gibson et al., Table 5 | Candidate only; not registered/reviewed | None in supported PSA/VSA models | None |
| meso-AC-TETA(50) | CO2 uptake, run 1 / run 2 | 1.67 / 1.33 | mmol/g | Gibson et al., Table 5 | Candidate only; not registered/reviewed | None in supported PSA/VSA models | None |
| meso-AC-PEI600(100) | Cyclic uptake | 1.22 | mmol/g | Gibson et al., Section 3.4, Figure 10 | Candidate only; not registered/reviewed | Not a PSA/VSA working-capacity input | None |
| Cellulose acetate | CO2 permeance | 2.48e-7 (calculated 741.0) | mol/(m2 s Pa) (GPU) | Gkotsis et al., Table 2 | Review-level; conditions incomplete; not registered/reviewed | Blocked: compatible mixed-gas evidence absent | None |
| Cellulose acetate | CO2/N2 selectivity | 40.17 | dimensionless | Gkotsis et al., Table 2 | Review-level; conditions incomplete; not registered/reviewed | Blocked: matched conditions absent | None |

## Access limitations and workflow validation

- The application database was checked read-only. It has no
  `material_property_evidence` relation, so the existing evidence workflow
  cannot register or query evidence against that database until its schema is
  brought up to the application version. No migration or database write was
  performed.
- A read-only project lookup found no Helwan project. No project was selected
  for write operations, and no reviewer identity/session was available.
- Direct access attempts for ACS DOI
  [10.1021/je0496490](https://doi.org/10.1021/je0496490) and Taylor & Francis DOI
  [10.1080/01496395.2010.513360](https://doi.org/10.1080/01496395.2010.513360)
  returned HTTP 403. OpenAlex returned discovery metadata only, not inspectable
  full text. No numerical values from these articles are claimed.
- The University of Valencia calcium-looping repository download returned
  HTML rather than the advertised PDF. The document could not be inspected.
- Direct MDPI HTML access returned HTTP 403; the Gkotsis full text was
  successfully retrieved from PubMed Central. Its table lacks measurement
  conditions and refers to a primary source that was not retrieved.
- No live API source deduplication, evidence status enforcement, unit
  conversion, project-isolation, stale-run invalidation, or Material Lab
  display test was performed against a project database in this acquisition.
  No new evidence, accepted review, model run, or frontend result was created.

## Defensible comparison and next actions

- **NOT_RANKED.** The Gibson materials are not the supported IECM adsorbents
  and their test protocol is not PSA/VSA. The cellulose-acetate table values
  lack compatible conditions and a verified primary source. The sources do
  not support cross-family or universal scoring.
- No DEA/MDEA material comparison is possible using the registered executable
  models. No calcium-looping material comparison is possible using the
  current blocked execution path.
- Next: make the existing application schema available in a non-production
  environment; identify an authorized project owner/reviewer; register the
  source records and extracted values through the existing workflow as
  review-required candidates; have a reviewer accept only evidence meeting
  the stated qualification and condition rules; then run the compatible model
  against that project and verify persisted input/evidence provenance and
  Material Lab output.
- For supported adsorption, obtain primary, condition-complete PSA/VSA data
  for ZIF-78, Zeolite 5A, or SU-MAC that can qualify the model identity and
  document that the model still uses its fixed regression coefficients. For
  membranes, retrieve the primary study behind Gkotsis et al. Table 2 and
  verify the cellulose-acetate grade, measurement protocol, gas mixture,
  temperature, pressure, and humidity. For calcium looping, obtain a
  condition- and cycle-resolved primary sorbent study, while treating
  material-specific execution as blocked until the existing balance
  limitations are resolved.
