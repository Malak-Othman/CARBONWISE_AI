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
