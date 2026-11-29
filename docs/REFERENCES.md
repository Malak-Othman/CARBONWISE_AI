# References

## R1 - Dataset descriptor

- Authors: Wang E., Luo L., Wang J., Dai J., Li S., Chen L., Li J.
- Title: *A Dataset for Investigations of Amine-Impregnated Solid Adsorbent for Direct Air Capture.*
- Journal: Scientific Data, 12, article 724 (2025).
- DOI: https://doi.org/10.1038/s41597-025-05037-1
- Supports: dataset-level provenance and scope. It does not independently verify every primary-paper measurement in the workbook.
- Phase 2 use: provenance context only; no new scientific parameter or unit conversion was introduced.

## R2 - Dataset deposit

- DOI: https://doi.org/10.6084/m9.figshare.28761062.v1
- The full Phase 1 reference register in the retained project records version 1 and CC BY 4.0 as verified through the public Figshare API.
- The Phase 1 provenance note in that project also says the Figshare record, exact version, and license were not verified in its build environment. These stored statements conflict; Phase 2 did not independently re-fetch the record. Treat version/license metadata as requiring reconciliation before relying on it.
- The workbook itself was checksum-verified against SHA-256 `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`.

## R3 - Primary sources for records in the target-formula audit

The source DOI is retained per row in `SOURCE_VERIFICATION_RECORDS.csv`. The source-verification follow-up could not access table-bearing full text or supplements for record-level checking. The 85 affected records therefore remain `Unresolved`; no page, table, or figure is asserted here.

Affected DOI groups include:

- https://doi.org/10.1016/j.apenergy.2014.09.057
- https://doi.org/10.1021/ie300180u
- https://doi.org/10.1021/acs.chemmater.9b01474
- https://doi.org/10.1246/bcsj.20160286
- https://doi.org/10.1016/j.seppur.2023.124580
- https://doi.org/10.1021/am400661b

## Phase 3 Task 4 source screening

### Bibliographic metadata services

- OpenAlex, Works API: https://api.openalex.org/works/https://doi.org/{doi}. Accessed 2026-11-25. Used to retrieve bibliographic identification and open-access metadata for the DOI groups in `results/primary_source_verification.csv`. This is metadata, not primary-source content; it was not used to verify any capacity value, target definition, method, or dataset mapping.
- Crossref, REST API: https://api.crossref.org/works/{doi}. Accessed 2026-11-25 for spot checks. Bulk requests were rate-limited; Crossref metadata was not treated as source evidence. The DOI string `10.1021/acsenviro-u.3c00010` returned 404 and was left unchanged.

### R4 - Repository record for a source-paper abstract

- Authors: J. A. A. Gibson, Andrey Gromov, Stefano Brandani, E. E. B. Campbell.
- Title: *The effect of pore structure on the CO2 adsorption efficiency of polyamine impregnated porous carbons.*
- Journal: Microporous and Mesoporous Materials, volume 208, pages 129-139 (2015).
- DOI: https://doi.org/10.1016/j.micromeso.2015.01.044
- Repository record: https://www.research.ed.ac.uk/en/publications/the-effect-of-pore-structure-on-the-co2-adsorption-efficiency-of-/
- Access date: 2026-11-25.
- Exact consulted location: repository abstract. The abstract states thermogravimetric analysis was used and discusses CO2 capacity at 0.1 bar. No table, figure, page, or supplement location was verified. The accepted-author-manuscript link was present, but the PDF request returned HTTP 403.
- Used in: `docs/PHASE_3_PRIMARY_SOURCE_VERIFICATION_REPORT.md` and the row for this DOI in `results/primary_source_verification.csv`, solely to document limited abstract-level evidence.
- Limitation: the accessible abstract does not define the target endpoint, equilibrium criterion, original capacity unit or reporting basis, nor identify a dataset record/value. No record is source-verified by this reference.

## R7 - Master Prompt 3 calculation methods

- Identifier: `MP3-METHOD-1`
- Carbon accounting: user-supplied baselines, destination fractions, and indirect-emissions factors only.
- Emissions: `indirect emissions = energy consumption (kWh/s) * emission factor (kg CO2/kWh)`.
- Economics: constant annual cash-flow NPV and interpolated payback screening. No costs or factors are invented.
- Capture optimization: intentionally blocked until a validated process model and sourced objective/constraints are available.
- Limitations: every external factor, baseline, price, and cost must retain source, unit, date, applicability, and limitations.

## R5 - CARBONWISE internal steady-state mass-balance method

- Identifier: `MP2-MB-1`
- Method: component mass flow equals total gas mass flow multiplied by an explicitly supplied component mass fraction.
- Equation: `component_mass_flow = total_gas_mass_flow * component_mass_fraction`
- Closure criterion: absolute difference between the component mass-fraction sum and `1.000000` is no greater than `0.000001`.
- Scope: conservation bookkeeping only. It assumes steady state and no reaction, accumulation, phase change, or unreported loss.
- Limitation: it does not validate process performance, calculate working capacity, or substitute equilibrium capacity for an operating result.

## R6 - SI unit definitions

- Identifier: `MP2-SI-1`
- Exact conversions used by Master Prompt 2:
  - `1 kg/s = 1 kg/s`
  - `1 kg/min = 1/60 kg/s`
  - `1 kg/h = 1/3600 kg/s`
  - `1 g/s = 1/1000 kg/s`
  - `1 t/h = 1000/3600 kg/s`
- Limitation: no other units or temperature-dependent property conversions are inferred.

## R8 - Gibson 2015 PEI/TETA porous-carbon experiment

- Authors: J. A. A. Gibson, Andrei V. Gromov, Stefano Brandani, Eleanor E. B. Campbell.
- Title: *The effect of pore structure on the CO2 adsorption efficiency of polyamine impregnated porous carbons.*
- Journal: Microporous and Mesoporous Materials, 208, 129-139 (2015).
- DOI: https://doi.org/10.1016/j.micromeso.2015.01.044
- Repository: https://www.pure.ed.ac.uk/en/publications/the-effect-of-pore-structure-on-the-co2-adsorption-efficiency-of-
- Accepted manuscript: https://www.pure.ed.ac.uk/ws/portalfiles/portal/19035533/The_effect_of_pore_structure_on_the_CO2_adsorption_efficiency_of_polyamine_impregnated_porous_carbons_UoE_Pure_2.pdf
- Access date: 2026-11-25.
- Exact primary-source locations: manuscript Tables 1, 4, and 5; Figures 8 and 10; manuscript pages 7, 16, 23, and 31.
- Verified values include mesoporous-carbon surface areas/pore volumes, TGA temperatures and partial pressures, 5-hour capacities, cyclic 1.22 mmol/g uptake, and adsorption/desorption heat values.
- Limitation: this is a laboratory TGA/cyclic experiment, not an industrial flue-gas plant case or validated process. Equilibrium versus breakthrough versus working capacity is not substituted. He is a carrier gas and is not treated as industrial N2.
