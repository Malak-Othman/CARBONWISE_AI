# Phase 2 exploratory data analysis

## Scope and evidence labels

EDA uses the candidate-eligible records only. The target formula audit is complete at the record level: 85 records are `Unresolved` and excluded from this table; rows 417-423 remain excluded. The values in this report are descriptive observations from the compiled Wang et al. workbook, not independent source-paper verification or causal findings.

## Dataset overview

- Original workbook data rows: 1336.
- Candidate-eligible records for EDA: 1241.
- Publication DOI groups represented: 50.
- Unique support labels: 31.
- Unique amine labels: 30.
- Distinct formulation signatures (support, amine, organic %, N content): 648.
- Distinct condition signatures (DOI, support, amine, temperature, CO2 concentration, RH, flow, adsorption time): 391.
- Capacity distribution (mmol/g): n=1241, mean=1.899, SD=1.434, median=1.605, IQR=2.01, min=0, max=6.93.
- CO2 concentration screening windows (descriptive only): `{"Concentrated (>=50 vol%)": 585, "DAC-range (<=0.1 vol%)": 431, "Flue-like range (5-20 vol%)": 223, "Gap (20-50 vol%)": 2}`.

No values were imputed. Missing feature fields remain blank. No test/train split, model, model score, or model-performance metric was generated.

## Numerical variables and feature-target associations

Spearman coefficients are pairwise-complete descriptive associations on the eligible subset; they do not establish causal effects and do not account for study clustering.

| Input candidate | Spearman rho with capacity | Pairwise n |
|---|---:|---:|
| mw | -0.08053669184988996 | 1241 |
| organic_pct | 0.6297291510299002 | 1241 |
| n_content | 0.5981394819852689 | 1241 |
| add2_ratio | 0.27723541638920146 | 1241 |
| add3_ratio | 0.11097626821710187 | 1241 |
| oh_to_n | 0.10413037800996786 | 1241 |
| bet | -0.24663398163349148 | 1241 |
| pore_vol | 0.48195774551413867 | 1241 |
| pore_diam | 0.41586105994172307 | 1218 |
| rh | 0.05079329081954966 | 1241 |
| co2_vol | 0.431451581489918 | 1241 |
| flow | -0.18061255473607618 | 1064 |
| ads_time | -0.2520344483972356 | 1228 |
| temp_c | 0.20520299985328558 | 1241 |

Full descriptive statistics are in `results/numerical_summary.csv`. The histograms, heatmap and scatterplots are listed below.

## Categorical variables

Support and amine label distributions are shown in `figures/phase2/categorical_frequencies.png`. Full counts for support, amine1, additive2 and additive3 are in `results/categorical_frequencies.csv`. Whitespace was trimmed only; the original source labels remain in the cleaned table.

## Publication-level structure

There are 50 DOI groups among candidate-eligible records. Group sizes are heterogeneous (minimum 1, median 21.0, maximum 96). The largest ten groups are:

| DOI | Eligible records |
|---|---:|
| `10.1016/j.jcou.2018.07.007` | 96 |
| `10.1016/j.seppur.2024.126735` | 93 |
| `10.1016/j.seppur.2023.124346` | 72 |
| `10.1002/cssc.201800438` | 53 |
| `10.1016/j.energy.2020.119093` | 52 |
| `10.1016/j.micromeso.2022.111956` | 49 |
| `10.1021/acsami.1c17132` | 45 |
| `10.1016/j.cej.2024.150025` | 36 |
| `10.1021/acsapm.9b00788` | 35 |
| `10.1021/acs.chemmater.9b01474` | 35 |

Many observations share publication-specific materials, protocols and reporting conventions. Future validation should group by publication DOI to reduce study leakage. Matching material/condition signatures across DOIs are flagged as possible cross-publication repeats, not asserted duplicates.

## Chemical-engineering interpretation and limitations

- Temperature, CO2 volume fraction, amine loading, surface area and pore descriptors are plotted and summarized, but the compiled records are heterogeneous across papers. Any thermodynamic/material interpretation is a hypothesis for future source-aware analysis, not a causal result from these pooled correlations.
- CO2 volume fraction is not a partial pressure: total pressure is absent. Consequently, the adsorption driving force cannot be reconstructed consistently from these fields.
- Organic content and N content have mixed reporting/formula provenance; three organic-content values exceed 100% on the stated adsorbent basis and remain flagged, not removed.
- Finite adsorption time and flow rate are protocol variables. They may distinguish kinetics or test protocols from equilibrium capacity and should not be assumed to be transferable material properties.
- Pressure, working capacity, detailed gas impurities, kinetics protocol equivalence and cyclic degradation are not sufficiently complete for industrial flue-gas or process claims.

## Future feature assessment

| Candidate | Meaning/unit | Reported or derived | Leakage/quality risk | Recommendation |
|---|---|---|---|---|
| support, amine1, additive2/3 | material labels / unitless | Reported categories | Publication/material identity can dominate; sparse categories | Candidate with DOI-grouped validation; never use DOI as a predictor |
| mw | g/mol (MW or Mn) | Reported | MW vs Mn definition varies | Conditional candidate; preserve definition uncertainty |
| organic_pct | % | Reported | Three values >100%; basis issue | Candidate after basis-aware sensitivity review |
| n_content | mmol/g | Reported and formula-derived in some rows | Formula provenance and relationship to loading/MW | Conditional candidate; retain formula provenance and assess redundancy |
| amine_ratio_raw | ratio as recorded | Reported text | Two possible Excel time-coercions; parsing could invent values | Exclude until original intended ratios are confirmed |
| add2_ratio/add3_ratio | as recorded | Reported numeric | Mass/molar basis is not specified | Exclude until ratio basis is documented |
| oh_to_n | ratio | Reported/definition unavailable | Definition and derivation are unclear | Conditional; verify definition first |
| bet/pore_vol/pore_diam | m2/g, cm3/g, nm | Reported support properties | Study-specific methods; pore diameter missing in some rows | Candidate with missingness and study-group sensitivity checks |
| rh/co2_vol/temp_c | %, vol%, deg C | Operating conditions | CO2 total pressure absent; operating conditions confounded by DOI | Candidate inputs; retain units and group by DOI |
| flow/ads_time | mL/min, min | Test protocol | Could proxy study protocol/kinetics | Optional protocol sensitivity only; not assumed transferable |
| DOI and source row | identifier | Provenance | Direct publication leakage if used as predictor | Grouping/audit only, never predictor |
| amine_eff, t_half, t_90, des_temp, wt_loss, cap_loss, cycle_n, heat_ads | outcomes/various units | Post-capacity or stability outcomes | Target leakage or post-outcome information | Excluded from the modeling table |

No feature selection by model performance was performed.

## Figures

- `figures/phase2/target_distribution.png`
- `figures/phase2/numerical_feature_distributions.png`
- `figures/phase2/numerical_feature_boxplots.png`
- `figures/phase2/spearman_correlation_heatmap.png`
- `figures/phase2/feature_target_relationships.png`
- `figures/phase2/categorical_frequencies.png`
- `figures/phase2/publication_group_sizes.png`
- `figures/phase2/eligible_feature_missingness.png`
