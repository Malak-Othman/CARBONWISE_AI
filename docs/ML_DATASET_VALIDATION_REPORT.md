# ML Dataset Validation Report

## Source and provenance

The protected modeling dataset is derived from the existing read-only workbook and processing pipeline. The raw workbook hash remains unchanged.

Existing project evidence establishes a compiled workbook label for `CO2 Capacity (mmol/g)`, but does not establish source-verifiable target endpoint definition for all records.

## Dimensions

- 1,241 candidate rows
- 25 columns
- 50 DOI-derived publication groups
- 10 zero-capacity observations
- 0 exact duplicate rows

## Target

The target column is `capacity`, with values labelled as CO2 Capacity (mmol/g).

The project documents unresolved endpoint definitions: equilibrium, finite-time, and maximum states are not comparably established. Therefore this target is not approved for supervised modeling.

## Core eligible features

- support
- amine1
- organic_pct
- bet
- pore_vol
- pore_diam
- temp_c
- co2_vol
- rh

## Excluded or grouping-only fields

The following are excluded:

- amine_eff
- t_half
- t_90
- des_temp
- wt_loss
- cap_loss
- cycle_n
- heat_ads

DOI and `publication_group_for_split` are used only for source grouping and DOI-based GroupKFold. Neither DOI nor the publication group is a predictive feature.

## Data-quality observations

- Missing values are retained and handled with median or most-frequent imputation inside the training pipeline.
- `-` and whitespace-only values are converted to missing values.
- Zero capacities are retained and explicitly reported.
- Negative capacity values are rejected for any scientific training run.
- Physically questionable values require DOI/source review and are not silently corrected.

## Approval result

The dataset is currently:

**Rejected for supervised predictive modeling pending source and target evidence.**
