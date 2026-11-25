# Dataset provenance and Phase 2 preparation

## Verified dataset-level provenance

- Source workbook used: `C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\raw\dataset.xlsx`, SHA-256 `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`. The input was opened read-only; the source file was not altered.
- Dataset descriptor: Wang E., Luo L., Wang J., Dai J., Li S., Chen L., Li J. *A Dataset for Investigations of Amine-Impregnated Solid Adsorbent for Direct Air Capture.* Scientific Data 12, 724 (2025). DOI: https://doi.org/10.1038/s41597-025-05037-1.
- Deposit: Figshare DOI https://doi.org/10.6084/m9.figshare.28761062.v1. The retained Phase 1 reference register reports version 1 and CC BY 4.0 as verified through the public API, while the retained Phase 1 provenance note says version/license were not verified. These records conflict; Phase 2 did not independently re-fetch the deposit metadata.
- The workbook contains 1336 observation rows, 52 DOI groups and 1378 formula cells.

These are dataset-level provenance statements. They do not independently verify every primary-paper measurement.

## Row-level target formula status

The source-verification table documents 85 non-exclusion target formula records as `Unresolved`. Seven temperature-derived formula records (Excel rows 417-423) remain excluded. No formula record is marked Verified. The compiled archive did not include source supplements needed to confirm record-specific values, units, or conversion equations. The candidate modeling table excludes all 92 target formula records.

## Phase 2 reproducibility

The raw workbook was read without editing or recalculating it. Working and cleaned tables preserve each source column, a normalized name, the original cell representation, exact formula text where present, and cached workbook values. The workbook hash is checked before processing. Run from the project root:

```text
python -m src.data_engineering --input "C:\Users\Original VIP\OneDrive\Desktop\CARBONWISE_AI\data\raw\dataset.xlsx"
```

Missing values remain missing. No unit conversions, inferred ratio repairs, statistical outlier deletions, feature selection, splitting or model fitting were performed.

## Scope limitations

The source is a heterogeneous literature compilation, not a single controlled study. Total pressure is absent; CO2 volume fraction cannot be converted to partial pressure. Experimental protocols, capacity definitions, MW/Mn basis, additive-ratio basis and source-specific units may vary. Industrial flue-gas applicability is not established by this dataset.
