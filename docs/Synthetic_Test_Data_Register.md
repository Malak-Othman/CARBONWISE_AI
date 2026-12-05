# Synthetic Test Data Register

No synthetic value is used to replace uploaded Cement Benchmark measurements. It supplements missing process-design, cost, and environmental inputs for workflow testing.

| Test parameter | Value | Unit | Classification | Storage | Intended use |
|---|---:|---|---|---|---|
| Pilot capacity fraction | 0.01 | fraction | SYNTHETIC / ENGINEERING ASSUMPTION | ccus_pilot_runs | Pilot scale-down |
| Pilot sensitivity low | 0.005 | fraction | SYNTHETIC | ccus_pilot_runs.results | Low pilot scale |
| Pilot sensitivity high | 0.02 | fraction | SYNTHETIC | ccus_pilot_runs.results | High pilot scale |
| Bed superficial velocity | 1.0 | m/s | SYNTHETIC / ENGINEERING ASSUMPTION | process synthesis equipment records | Adsorber dimensions |
| Bed height | 4.0 | m | SYNTHETIC / ENGINEERING ASSUMPTION | process synthesis equipment records | Adsorber volume |
| Cooling duty fraction | 0.25 | fraction of regeneration duty | SYNTHETIC / ENGINEERING ASSUMPTION | process synthesis streams | Cooling-water stream |
| Product purity | 0.95 | mol/mol | SYNTHETIC / ENGINEERING ASSUMPTION | engineering model outputs | CO2 product label |

## Supplementary dataset

Supplementary values are stored in:

- [Cement_Benchmark_Supplementary_Test_Data.json](../data/supplementary/Cement_Benchmark_Supplementary_Test_Data.json)
