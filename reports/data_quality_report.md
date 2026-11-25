# Phase 2 data quality report

## Record counts and status

- Raw workbook rows: 1336.
- Candidate-eligible future-modeling rows: 1241.
- Target formulas: 92 total; 85 record-level `Unresolved`, 7 temperature-derived and excluded.
- No target formula record is marked Verified.
- Missing target rows: 1.
- Exact duplicate copies: 2; copies stay in the cleaned table and are excluded only from the candidate modeling subset.
- Source workbook SHA-256: `b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce`.
- All source formula expressions are preserved in `formula__*` columns; cached values are kept in normalized columns and are not treated as source evidence.

## Missing values

`-` and blank placeholders in numeric fields were represented as missing; no averages or constants were inserted.

| Column | Missing records (raw rows) |
|---|---:|
| amine_ratio_raw | 2 |
| pore_diam | 47 |
| flow | 178 |
| ads_time | 13 |
| capacity | 1 |
| amine_eff | 1 |
| t_half | 645 |
| t_90 | 729 |
| des_temp | 1120 |
| wt_loss | 1283 |
| cap_loss | 1120 |
| cycle_n | 1120 |
| heat_ads | 1294 |
| unnamed_30 | 1336 |
| unnamed_31 | 1336 |

## Duplicates and repeated experiments

Repeated-condition classification is diagnostic only; repeated observations are not deleted. Exact duplicate-copy rows are retained in `cleaned_dataset.csv` and linked to their earlier row. Conflicting capacities under matching recorded descriptors may represent real replicate scatter or missing experimental variables.

| Repeat class | Record count |
|---|---:|
| unique | 1204 |
| cycling_or_regeneration_record | 98 |
| repeat_conflicting_capacity | 30 |
| exact_duplicate | 2 |
| repeat_same_capacity_no_cycle_info | 2 |

Potential same material/condition signatures across multiple DOIs are not asserted duplicates; 0 rows are flagged for source-aware review. Excel rows: `[]`.

## Formula-origin values and verification

| Target formula status | Count |
|---|---:|
| NO_TARGET_FORMULA | 1244 |
| PLAUSIBLE_PENDING_SOURCE_VERIFICATION | 77 |
| REVIEW_REQUIRED_KEPT_PROVISIONAL | 8 |
| EXCLUDE_PENDING_SOURCE_VERIFICATION | 7 |

All 85 affected rows are listed in `results/unresolved_records.csv` and excluded from the candidate modeling dataset. Rows 417-423 are listed in `results/excluded_records.csv` and remain excluded. The 85 unresolved records retain workbook formulas, formula literals/cached values and DOI references; the original paper evidence needed for units, values and conversion confirmation is unavailable. Formula/cache agreement was not treated as verification.

## Other quality findings

- Blank/whitespace formatting was normalized in canonical fields, with source values retained. Fields with whitespace in raw values: `{'unnamed_30': [2], 't_90': [27, 538, 539, 541, 542, 543], 'amine1': [31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 46, 678, 679, 680, 681, 690, 691, 692, 693, 694, 695, 696, 697, 705, 733], 'additive2': [32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 342, 343, 344, 360, 361, 362, 363, 364, 365, 366, 367, 382], 'doi': [46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73], 'cap_loss': [156, 170, 536, 538, 539, 540, 541, 542, 544], 'cycle_n': [156, 536, 538, 539, 540, 541, 542, 544, 545], 'support': [408, 409, 410, 412], 'amine_ratio_raw': [481, 842, 1102, 1103, 1104, 1105, 1106, 1107, 1108, 1109], 'des_temp': [536, 538, 539, 540, 541, 542, 544], 't_half': [538, 539, 541, 542, 543, 562]}`.
- Organic-content values over 100% are flagged, not invalidated: Excel rows `[431, 442, 971]`. The stated basis may be inconsistent or incompletely described.
- MW/Mn values at or above 10000 g/mol are flagged descriptively, not treated as impossible or excluded: 67 rows, Excel rows `[168, 169, 170, 604, 605, 606, 607, 608, 609, 610, 611, 612, 613, 614, 615, 616, 617, 618, 619, 792, 793, 794, 795, 796, 797, 798, 799, 800, 801, 802, 803, 804, 810, 811, 812, 813, 814, 894, 895, 896, 897, 898, 899, 900, 901, 902, 903, 904, 905, 906, 907, 908, 909, 910, 911, 912, 913, 914, 915, 1182, 1183, 1184, 1185, 1186, 1187, 1188, 1189]`. The marker is inherited from the prior quality audit; the MW-versus-Mn basis remains unresolved.
- Zero capacities are flagged but retained when otherwise eligible: Excel rows `[290, 481, 585, 587, 601, 603, 617, 619, 646, 648]`.
- Eligible-set 1.5-IQR capacity flags are descriptive only; no row was excluded for statistical unusualness. Excel rows `[470, 477, 659, 853, 1232, 1233, 1234, 1235, 1236, 1237]`.
- Possible Excel time-coercion rows in the amine-ratio field are `[290, 774]`. The canonical ratio is left missing; the original workbook cell is retained, and no intended ratio was inferred.
- Numeric parsing fails loudly for non-placeholder text that cannot be parsed. No such value is silently coerced.
- Column units are retained as stated in workbook headers; no unit conversion was performed by this pipeline. Additive ratio basis, MW vs Mn, total pressure, and several source-specific reporting conventions remain unresolved.
- No new arbitrary scientific validity bounds were imposed. Pressure, kinetics, capacity measurement protocol and equilibrium status remain incomplete.

## Treatment register

| Issue | Affected records | Treatment | Applied? |
|---|---|---|---|
| 85 unresolved target formulas | See `results/unresolved_records.csv` | Preserve and exclude from candidate modeling data | Yes |
| Temperature-derived target rows 417-423 | 7 rows | Preserve and exclude; no reinstatement | Yes |
| Missing target | Excel rows `[620]` | Preserve in cleaned data; omit from candidate modeling data | Yes |
| Exact duplicate copies | Excel rows `[239, 811]` | Keep in cleaned table; omit later copy from modeling subset | Yes |
| Repeated/conflicting experiments | Repeat classes above | Flag only; retain | Yes |
| Statistical outliers / unusual physical records | Rows `[470, 477, 659, 853, 1232, 1233, 1234, 1235, 1236, 1237]` and `[431, 442, 971]` | Flag only; retain | Yes |
| Missing inputs | Counts above | Leave missing; recommend fold-local imputation only in a future modeling phase | No imputation |
