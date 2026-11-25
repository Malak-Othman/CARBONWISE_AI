# Phase 3 - Task 4: Primary-Source Verification and Cohort Approval

**Project root:** `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI`  
**Candidate population:** 1,241 records in 50 DOI groups.  
**Evidence cut-off:** 2026-11-25.  

## Executive conclusion

The available evidence does **not** establish a source-traceable, scientifically comparable supervised-learning cohort. Bibliographic metadata was screened for all 50 DOI groups, but primary full text, official supplementary files, source tables/figures, and record-level value matches were not obtained for the candidate records. One accessible institutional-repository abstract confirms limited paper-level facts for one DOI; it does not identify the dataset values or their endpoint. One DOI string did not resolve.

No candidate record is marked Verified. Status counts are **0 Verified, 0 Partially Verified, 48 Unverified, 2 Inaccessible, and 0 Mismatch**. All 1,241 candidate records are assigned to a descriptive-only, unapproved group; **0 records are approved for supervised regression**. The project's 85 non-exclusion formula records remain Unresolved, and Excel rows 417-423 remain excluded.

**Final decision: NOT APPROVED FOR SUPERVISED MODELING.**

## Method and evidence boundary

The candidate DOI list and group counts were read from `results/target_comparability_summary.csv`; source rows, target values, and row-to-DOI assignments came from `data/processed/modeling_dataset.csv`. Bibliographic titles, publication years, venue names, author metadata, and OpenAlex open-access labels were used only to identify the cited works and characterize metadata availability. OpenAlex/Crossref metadata, article titles, and abstract text do not independently verify a reported value, measurement definition, or row mapping.

The DOI screening returned bibliographic records for 49 DOI strings. The string `10.1021/acsenviro-u.3c00010` returned HTTP 404 from DOI.org, Crossref, and OpenAlex during this check; it is retained as stored and has not been silently corrected. For the other 49, metadata alone was available in this audit.

Direct content access attempts were blocked or did not return paper text: the Wiley record for `10.1002/advs.202207253` returned 403; ACS pages for `10.1021/jacsau.2c00553` and `10.1021/acsomega.0c01515` returned 403/Cloudflare challenges; ScienceDirect for `10.1016/j.micromeso.2015.01.044` presented a robot challenge. The University of Edinburgh repository record for the latter DOI was accessible, but its accepted-manuscript PDF link returned 403. These access outcomes describe this audit's tools and date; they do not prove that no lawful access route exists elsewhere.

No source paper/SI text was available to identify a capacity table, figure, equation, supplementary file, page, or exact reported value for the 50 groups. Therefore no original units, capacity basis, endpoint, equilibrium criterion, total pressure, or method has been inferred from workbook values or titles. The `ads_time` field and the workbook unit label were not treated as source evidence.

## DOI-by-DOI findings

The title/year column is bibliographic metadata, not content verification. Candidate counts are from the current modeling dataset. The accessible repository abstract for one DOI provides limited paper-level facts, but the article and essential data location were inaccessible; that DOI remains Inaccessible and no dataset record or target value is verified. Full row-level details are in `results/primary_source_verification.csv`.

| DOI | Candidate records | Bibliographic identification (metadata only) | Source access / evidence result | Status |
|---|---:|---|---|---|
| `10.1002/advs.202207253` | 28 | Mixed Diethanolamine and Polyethyleneimine with Enhanced CO 2 Capture Capacity from Air (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1002/cphc.201700828` | 22 | Comparative Study of Molecular Basket Sorbents Consisting of Polyallylamine and Polyethylenimine Functionalized SBA‐15 for CO2 Capture from Flue Gas (2017) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1002/cssc.201000355` | 3 | Amine‐Tethered Solid Adsorbents Coupling High Adsorption Capacity and Regenerability for CO 2 Capture From Ambient Air (2011) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1002/cssc.201600834` | 15 | Enhanced Adsorption Efficiency through Materials Design for Direct Air Capture over Supported Polyethylenimine (2016) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1002/cssc.201800438` | 53 | Oxidatively‐Stable Linear Poly(propylenimine)‐Containing Adsorbents for CO2 Capture from Ultradilute Streams (2018) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1002/sus2.141` | 8 | Additives enhancing supported amines performance in CO2 capture from air (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1007/s10450-019-00171-w` | 21 | Silica supported poly(propylene guanidine) as a CO2 sorbent in simulated flue gas and direct air capture (2019) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1007/s10934-019-00733-x` | 22 | Amine-impregnated carbon aerogels with ultra-high pore volume synthesized by pH adjusting for efficient CO2 Capture (2019) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.apenergy.2014.09.057` | 1 | The influence of polyethyleneimine type and molecular weight on the CO2 capture performance of PEI-nano silica adsorbents (2014) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.ccst.2023.100167` | 23 | Direct air CO2 capture using coal fly ash derived SBA-15 supported polyethylenimine (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.cej.2018.11.064` | 20 | Chitosan-derived mesoporous carbon with ultrahigh pore volume for amine impregnation and highly efficient CO2 capture (2018) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.cej.2021.131875` | 29 | Operating temperatures affect direct air capture of CO2 in polyamine-loaded mesoporous silica (2021) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.cej.2024.150025` | 36 | Carbon dioxide adsorption capacity of porous carbon after polyamine impregnation under different pore structures and temperatures (2024) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.cherd.2023.09.021` | 3 | Piperazine-impregnated silica aerogel for direct air capture of CO2 for prevention of urea formation (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.energy.2020.119093` | 52 | Rational design of silicas with meso-macroporosity as supports for high-performance solid amine CO2 adsorbents (2020) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.fuel.2013.12.018` | 22 | Guanidinylated poly(allylamine) supported on mesoporous silica for CO2 capture from flue gas (2013) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.fuel.2023.128874` | 16 | Fly ash-derived mesoporous silica with large pore volume for augmented CO2 capture (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.jcou.2018.07.007` | 96 | Comprehensive study of CO2 capture performance under a wide temperature range using polyethyleneimine-modified adsorbents (2018) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.jece.2021.106709` | 32 | Role of brush-like additives in CO2 adsorbents for the enhancement of amine efficiency (2021) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.jece.2022.107239` | 15 | Mixed polyamines promotes CO2 adsorption from air (2022) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.micromeso.2015.01.044` | 13 | The effect of pore structure on the CO2 adsorption efficiency of polyamine impregnated porous carbons (2015) | Repository abstract accessible; states TGA and CO2 capacity at 0.1 bar. Full article/SI and data mapping unavailable. | Inaccessible |
| `10.1016/j.micromeso.2022.111956` | 49 | Amine-impregnated nanoarchitectonics of mesoporous silica for capturing dry and humid 400 ppm carbon dioxide: A comparative study (2022) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.micromeso.2023.112714` | 22 | Direct air capture on amine-impregnated FAU zeolites: Exploring for high adsorption capacity and low-temperature regeneration (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.seppur.2014.01.048` | 4 | Effect of amine structure on CO2 adsorption over tetraethylenepentamine impregnated poly methyl methacrylate supports (2014) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.seppur.2015.10.009` | 13 | Post-combustion CO2 capture using polyethyleneimine impregnated mesoporous cellular foams (2015) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.seppur.2023.124346` | 72 | Comparison of characteristics and performance between PEI and DETA impregnated on SBA-15 for CO2 capture (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1016/j.seppur.2024.126735` | 93 | The influence of pore size and pore structure of silica-based material on the amine-modified adsorbent for CO2 capture (2024) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acs.chemmater.9b01474` | 35 | Aminopolymer-Impregnated Hierarchical Silica Structures: Unexpected Equivalent CO 2 Uptake under Simulated Air Capture and Flue Gas Capture Conditions (2019) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acs.iecr.2c01484` | 25 | Reinforced CO2 Capture on Amine-Impregnated Organosilica with Double Brush-like Additives Modified (2022) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acs.iecr.2c02268` | 5 | Direct Air Capture of CO2 over Amine-Modified Hierarchical Silica (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acs.iecr.7b04912` | 4 | Thermal Stability Enhanced Tetraethylenepentamine/Silica Adsorbents for High Performance CO 2 Capture (2018) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acs.iecr.9b02742` | 9 | Inhibitors of Oxidative Degradation of Polyamine-Modified Silica Sorbents for CO2 Capture (2019) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acsami.1c17132` | 45 | Insights into the Critical Role of Abundant-Porosity Supports in Polyethylenimine Functionalization as Efficient and Stable CO 2 Adsorbents (2021) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acsami.3c17126` | 15 | Amine-Functionalized Meso-Macroporous Polymers for Efficient CO 2 Capture from Ambient Air (2024) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acsami.5b07545` | 33 | Role of Additives in Composite PEI/Oxide CO2 Adsorbents: Enhancement in the Amine Efficiency of Supported PEI by PEG in CO2 Capture from Simulated Ambient Air (2015) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acsami.8b12182` | 21 | Open and Hierarchical Carbon Framework with Ultralarge Pore Volume for Efficient Capture of Carbon Dioxide (2018) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acsapm.9b00788` | 35 | Poly(glycidyl amine)-Loaded SBA-15 Sorbents for CO2 Capture from Dilute and Ultradilute Gas Mixtures (2019) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acsenviro-u.3c00010` | 24 | Unknown (DOI unresolved) (Unknown) | DOI.org/Crossref/OpenAlex returned 404; no source identified; DOI left unchanged. | Inaccessible |
| `10.1021/acsomega.0c01515` | 29 | Enhancement of CO2 Adsorption/Desorption Properties of Solid Sorbents Using Tetraethylenepentamine/Diethanolamine Blends (2020) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acssuschemeng.0c03706` | 17 | Alkyl-Aryl Amine-Rich Molecules for CO2 Removal via Direct Air Capture (2020) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/acssuschemeng.6b01692` | 10 | Direct Air Capture of CO 2 Using Amine Functionalized MIL-101(Cr) (2016) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/am400661b` | 18 | Polyethylenimine-Impregnated Resin for High CO 2 Adsorption: An Efficient Adsorbent for CO 2 Capture from Simulated Flue Gas and Ambient Air (2013) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/ef201224v` | 10 | Mesoporous Alumina-Supported Amines as Potential Steam-Stable Adsorbents for Capturing CO 2 from Simulated Flue Gas and Ambient Air (2011) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/ef502656t` | 32 | Response Surface Optimization of Impregnation of Blended Amines into Mesoporous Silica for High-Performance CO2 Capture (2015) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/ie300180u` | 9 | AM-TEPA Impregnated Disordered Mesoporous Silica as CO 2 Capture Adsorbent for Balanced Adsorption–Desorption Properties (2012) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/jacs.7b00235` | 20 | Design of Aminopolymer Structure to Enhance Performance and Stability of CO2 Sorbents: Poly(propylenimine) vs Poly(ethylenimine) (2017) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/jacsau.1c00414` | 17 | Sub-Ambient Temperature Direct Air Capture of CO 2 using Amine-Impregnated MIL-101(Cr) Enables Ambient Temperature CO 2 Recovery (2022) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/jacsau.2c00553` | 27 | Single-Walled Zeolitic Nanotubes: Advantaged Supports for Poly(ethylenimine) in CO2 Separation from Simulated Air and Flue Gas (2023) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1021/la505037f` | 6 | Effect of Pore Structure on CO2 Adsorption Characteristics of Aminopolymer Impregnated MCM-36 (2015) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |
| `10.1039/c9nj03822a` | 12 | Polyethylenimine (PEI)-impregnated resin adsorbent with high efficiency and capacity for CO 2 capture from flue gas (2019) | Bibliographic metadata only; primary paper/SI and source location not inspected. | Unverified |

## Target definition, measurement method, and reporting basis

For the 48 Unverified groups and both Inaccessible groups, target definition, measurement method, equilibrium status, reporting basis, and original capacity unit remain **Unknown / not verified from primary sources**. The repository abstract for one Inaccessible group gives limited method and condition information, but the target endpoint, reporting basis, and original capacity unit remain Unknown. The workbook label `CO2 Capacity (mmol/g)` is not an independent definition of the reported capacity. No group can be classified as equilibrium, finite-time, maximum/saturation, dynamic/breakthrough, working capacity, or another source-defined quantity from the available primary-source evidence.

For `10.1016/j.micromeso.2015.01.044`, the accessible University of Edinburgh repository abstract says the study compared CO2 capacity at 0.1 bar and used thermogravimetric analysis. The abstract does not establish endpoint/equilibrium status, source reporting unit, per-mass basis, exact table/figure, or a match to the 13 candidate rows. The linked accepted manuscript could not be retrieved. This supports a limited paper-level partial status only.

The DOI group `10.1021/acsenviro-u.3c00010` remains unresolved because the stored DOI did not resolve in the attempted DOI and metadata services. No replacement DOI is proposed.

## Experimental conditions and traceability

The candidate dataset contains workbook values for temperature, CO2 volume fraction, RH, flow, and adsorption time, but this audit did not establish source-paper definitions or per-record correspondence for those fields. Total pressure is absent from the candidate dataset schema. A CO2 volume fraction is not partial pressure when total pressure is unavailable. The 0.1 bar statement in the one accessible abstract cannot be generalized to its DOI group or mapped to particular dataset rows.

For all 50 groups, `matched_dataset_records` is 0: no individual dataset capacity value was matched to a source table, figure, equation, or supplement. This means no match was established, not that the source necessarily conflicts with the dataset. Except for the unresolved DOI string, source-to-record discrepancies are not assessable.

## Cohort decision

No source-supported equilibrium, finite-time, maximum/saturation, dynamic/breakthrough, working-capacity, or other comparable cohort can be approved. The registry contains one accounting bucket, `UNCLASSIFIED_DESCRIPTIVE`, with all 1,241 current candidate records and all 50 DOI groups. It is suitable only for descriptive tracking of compiled workbook values; it is explicitly **not eligible for supervised regression**.

| Proposed grouping | Records | DOI groups | Supervised regression | Decision |
|---|---:|---:|---|---|
| `UNCLASSIFIED_DESCRIPTIVE` (compiled workbook capacity; endpoint unresolved) | 1,241 | 50 | No | Descriptive accounting only; not a scientifically approved modeling cohort |
| Any source-defined comparable cohort | 0 | 0 | No | None established |

No record qualifies for supervised modeling. No record was individually source-matched. Record-level assignments mark every candidate as Unverified and retain it only in the descriptive accounting group; they do not alter any dataset.

## Formula-derived target records and exclusions

The pre-existing target formula distinctions remain unchanged: **85 non-exclusion formula records remain `Unresolved`**; Excel rows **417-423** remain excluded. Neither set is in the 1,241-record candidate modeling dataset. This task did not restore, revise, or approve any formula-derived target.

## Limitations and evidence needed

The research environment did not return publisher full text or source supplements; the primary source access attempts and metadata-only evidence are documented in the CSV. Bibliographic metadata and abstracts cannot substitute for record-level source verification. To reconsider any cohort, obtain each original paper and official SI; locate the exact capacity value and original units; verify endpoint, method, equilibrium criterion, basis, material/formulation, and experimental conditions; then map each selected value to its source location. The invalid DOI string requires human resolution against the source workbook/reference record before any correction.

See `results/primary_source_verification.csv`, `results/modeling_cohort_registry.csv`, `results/record_level_cohort_assignment.csv`, and the append-only Task 4 note in `docs/REFERENCES.md`.

## Final decision

**NOT APPROVED FOR SUPERVISED MODELING**

No records or cohorts qualify for supervised regression. The sole populated registry row is descriptive-only and not approved. Human review and accessible primary sources are required before reconsideration.
