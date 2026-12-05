# CARBONWISE data sources and inputs

## Reference workbook

- Filename: `CO2_Capture_Verified_Benchmark_Data (1).xlsx`
- Role: sole active Excel reference-data source for the cement benchmark.
- Project-relative location: `industrial_data/CO2_Capture_Verified_Benchmark_Data (1).xlsx`
- Loader: `backend/app/services/workbook_loader.py`
- Industrial benchmark service: `backend/app/services/industrial_case.py`
- The original workbook is read only and is not modified or copied.

## Worksheet mapping

| Worksheet | CARBONWISE section |
|---|---|
| `Cover_&_References` | Reference metadata and source scope |
| `1_Material_Properties` | Adsorbent and material properties |
| `2_Adsorption_&_Kinetics` | Adsorption/desorption and cycle performance |
| `3_Plant_&_Flue_Gas` | Industrial plant and flue gas |
| `4_Process_&_Equipment` | Equipment and process design |
| `5_TEA_&_Financials` | Techno-economic and carbon analysis |
| `6_ML_&_Validation_Data` | Legacy/excluded ML and validation data |
| `7_Energy_&_Heat_Balance` | Thermodynamics and energy requirements |

## Classification rules

- Published experimental data: workbook rows explicitly tied to a supplied DOI/report in the evidence field. The 7.1 adsorption-heat DOI is retained; other exact publications require separate workbook evidence.
- Engineering assumption: TEA baseline and project-level sizing assumptions.
- Calculated value: values produced by CARBONWISE equations.
- Unverified benchmark: workbook benchmark values not backed by a directly supplied peer-reviewed or regulatory source in the workbook row.
- User input: project-specific values supplied through CARBONWISE forms or explicitly identified in an uploaded plant workbook.

Missing values are left missing and blockers or warnings are returned. They are never silently converted to zero.

## Project workbook uploads

The project-scoped dataset endpoint accepts CSV and XLSX uploads. The original bytes are stored unchanged with the filename, upload time, size, format, project ID, and SHA-256 hash. Automatic interpretation is implemented by `backend/app/services/engineering_data_extraction.py`; normalized SI values use the conversions in `backend/app/services/units.py`.

The interpreter discovers worksheets, merged header cells, multi-row headers, tables, labels, units, values, and source cells. Each extracted parameter retains its reported value and unit, normalized value and unit when the conversion is supported, classification, confidence, extraction method, source worksheet/cell, supplied reference, assumptions, and validation status. The result is persisted in the existing dataset `structure` JSON and returned by the dataset preview API; the source workbook is not rewritten.

Automatic parsing is bounded to 10,000 rows, 128 columns, and 20,000 extracted parameters per upload. Reaching a bound is reported as a warning; the stored original remains available. Unsupported, ambiguous, contradictory, unmapped, or missing values remain visible for review and are not given success-shaped defaults.

A gas-stream project record is created only when the upload identifies a supported industry, stream name, composition basis, complete composition, flow, and a closure-valid component sum, and the fields are classified as user input. Unverified benchmark/reference candidates are retained in the interpretation for review but are not promoted to plant records. Existing project streams are not overwritten. Promoted records keep their project scope, source dataset ID, file hash, source filename, row, cell references, original units, and user-input classification.

## Project engineering basis

`GET /api/projects/{project_id}/engineering-basis` exposes interpreted workbook observations for the owned project, grouped by engineering concept and entity scope. The response retains original and normalized values and units, worksheet/cell, classification, confidence, validation state, assumptions, and source references. Only mapped `user_input` observations with supported normalized values are eligible for downstream inputs. Published/reference records, explicit assumptions, missing values, invalid units, and unresolved alternatives remain separately classified.

Conflicting values are not resolved by selecting the newest workbook. Project-wide values that conflict with an entity-scoped value are reported as scope ambiguities, and unresolved values are not applied. Normal-volume flow is supplied to calculations only when its explicit reference state is usable; actual-volume flow is not silently treated as normal-volume flow.

Engineering calculations, technology screening, generated scenario snapshots, Phase 3 calculations, MP8/process analysis, comparison, and reports attach the selected project's basis revision and available provenance. Basis-derived values are refreshed when the project basis changes; explicitly supplied scenario values remain untouched. Engineering records persist the calculation input snapshot, while XLSX reports include an Engineering Basis sheet with imported values, classifications, confidence, and source locations. Metrics that lack a supported model or required input remain blocked or unavailable.

## Actual parameters used

Values below are exact supplied workbook values except where a value is a nominal selection stated in the workbook. Worksheet and item traceability is included.

### Material properties

| Worksheet/item | Parameter/value | Unit | Source condition | Classification | Consumer |
|---|---|---|---|---|---|
| `1_Material_Properties` / 1.3 | 45-50 wt%; nominal 46.5 | wt% | Wet impregnation, vacuum dry | Unverified benchmark | Adsorbent identification and inventory |
| `1_Material_Properties` / 1.5b | 500-580; nominal 520 | kg/m3 | Tapped density, ASTM D4164 | Unverified benchmark | Bed inventory |
| `1_Material_Properties` / 1.5d | 0.40-0.44; nominal 0.42 | fraction | Inter-particle bed voidage | Unverified benchmark | Ergun pressure drop |
| `1_Material_Properties` / 1.5a | 1.5-3.0; nominal 2.5 mm extrudate | mm | Industrial pellet form | Unverified benchmark | Ergun particle diameter |
| `1_Material_Properties` / 1.8b | 1.30-1.45; nominal 1.35 at 60 C | kJ/(kg K) | DSC | Unverified benchmark | Sensible heating |
| `1_Material_Properties` / 1.10 | 14-20; baseline 15 | USD/kg | Bulk procurement estimate | Engineering assumption | Sorbent replacement cost |

### Adsorption and kinetics

| Worksheet/item | Parameter/value | Unit | Source condition | Classification | Consumer |
|---|---|---|---|---|---|
| `2_Adsorption_&_Kinetics` / 2.1b | 2.55; 112.2 | mmol/g | 60 C, 15 vol% CO2, dry | Unverified benchmark | Adsorption capacity comparison |
| `2_Adsorption_&_Kinetics` / 2.3a | 3.5-5.0; nominal 4.2 | min | 60 C packed bed | Unverified benchmark | Kinetic reference comparison |
| `2_Adsorption_&_Kinetics` / 2.3b | 12-18; nominal 14.5 | min | 60 C, 15 vol% CO2 | Unverified benchmark | Saturation reference comparison |
| `2_Adsorption_&_Kinetics` / 2.4a | 14.2 | min | 50 g bed, 2 L/min | Unverified benchmark | Breakthrough reference comparison |
| `2_Adsorption_&_Kinetics` / 2.4b | 22.8 | min | 15 vol% CO2 | Unverified benchmark | Exhaustion reference comparison |
| `2_Adsorption_&_Kinetics` / 2.5a | 4.5-6.2; nominal 5.4 | cm | u = 0.35 m/s | Unverified benchmark | Mass-transfer-zone reference |
| `2_Adsorption_&_Kinetics` / 2.6 | 110-120 C; vacuum 0.15-0.25 bar; 15-20 min | C, bar, min | TVSA steam purge | Unverified benchmark | Regeneration conditions |
| `2_Adsorption_&_Kinetics` / 2.7 | 1.95-2.15; nominal 2.05 mmol/g; 90.2 g CO2/kg | mmol/g | Adsorption minus residual | Unverified benchmark | Working capacity and inventory |
| `2_Adsorption_&_Kinetics` / 2.8 | 86.5% retention; 0.027%/cycle | % / cycle | 500 cycles | Unverified benchmark | Cycle retention warning/comparison |

### Plant and flue gas

| Worksheet/item | Parameter/value | Unit | Source condition | Classification | Consumer |
|---|---|---|---|---|---|
| `3_Plant_&_Flue_Gas` / 3.2b | 1,200,000; 8,000 h/year | tonne/year, h/year | 91.3% capacity factor | Engineering assumption / industrial benchmark | Production and annual emissions |
| `3_Plant_&_Flue_Gas` / 3.4a | 123,750 | kg CO2/h | 825 kg CO2/t clinker | Unverified benchmark | Inlet mass flow |
| `3_Plant_&_Flue_Gas` / 3.4b | 990,000 | tonne CO2/year | 123.75 tonne/h x 8,000 h | Unverified benchmark | Annual emissions |
| `3_Plant_&_Flue_Gas` / 3.5a | 18.5 wet; 20.8 dry | vol% | CEMS/NDIR | Unverified benchmark | Composition |
| `3_Plant_&_Flue_Gas` / 3.5b | 67.2 | vol% | Inert balance | Unverified benchmark | Composition |
| `3_Plant_&_Flue_Gas` / 3.5c | 4.8 nominal; 4.8-5.5 | vol% | Oxygen sensor | Unverified benchmark | Composition |
| `3_Plant_&_Flue_Gas` / 3.5d | 9.0; range 8-11 | vol% | Moisture content | Unverified benchmark | Composition |
| `3_Plant_&_Flue_Gas` / 3.6a | 340,000 | Nm3/h | 0 C, 1.013 bar | Unverified benchmark | Gas flow |
| `3_Plant_&_Flue_Gas` / 3.6b | 514,000 | m3/h | 140 C, 1.015 bar | Unverified benchmark | Stack volume |
| `3_Plant_&_Flue_Gas` / 3.7b | 1.015 | bar(a) | Stack pressure | Unverified benchmark | Blower/basis |
| `3_Plant_&_Flue_Gas` / 3.7c | 1.34 density; 1.92e-5 viscosity; 1.08 Cp | kg/Nm3, Pa s, kJ/kg K | Mixture properties | Unverified benchmark | Hydraulic/thermal calculations |
| `3_Plant_&_Flue_Gas` / 3.9a | 90.0 | % | Capture fraction | Engineering assumption / benchmark target | Capture calculation |
| `3_Plant_&_Flue_Gas` / 3.9b | >95.5 mol%; >99.6 post-dryer | mol% | Product specification | Unverified benchmark | Purity validation |
| `3_Plant_&_Flue_Gas` / 3.9c | 891,000; 111.38 tonne/h | tonne/year, tonne/h | 90% of emissions | Calculated workbook benchmark | Captured CO2 |

### Process and equipment

| Worksheet/item | Parameter/value | Unit | Source condition | Classification | Consumer |
|---|---|---|---|---|---|
| `4_Process_&_Equipment` / 4.1 | 4-Bed TVSA | - | 4 modular trains | Unverified benchmark | Cycle architecture |
| `4_Process_&_Equipment` / 4.2a | 6.2 diameter; 12.5 total height; 7.5 bed height | m | ASME vessel context | Unverified benchmark | Preliminary vessel sizing |
| `4_Process_&_Equipment` / 4.2b | 226 per bed; 4 vessels; 904 total | m3, count | u = 0.45 m/s | Unverified benchmark | Bed volume |
| `4_Process_&_Equipment` / 4.3 | 520 kg/m3; 117.5 tonne/bed; 470 tonnes total | kg/m3, tonne | Packing basis | Unverified benchmark | Adsorbent inventory |
| `4_Process_&_Equipment` / 4.4 | u 0.45 m/s; delta P 5.2 kPa | m/s, kPa | 50 C, Ergun | Unverified benchmark | Pressure-drop validation |
| `4_Process_&_Equipment` / 4.5 | 48 min: 12/6/18/12 | min | Four-bed schedule | Unverified benchmark | Cycle schedule |
| `4_Process_&_Equipment` / 4.7a | 18.5 MWth; 340,000 Nm3/h; 140 to 50 C | MWth | Flue-gas cooler | Unverified benchmark | Cooling duty |
| `4_Process_&_Equipment` / 4.7b | 8.2 MWth | MWth | Product condenser | Unverified benchmark | Cooling duty |
| `4_Process_&_Equipment` / 4.8a | 340,000 Nm3/h; 12 kPa; 1,650 kW | kW | 82% isentropic | Unverified benchmark | Blower |
| `4_Process_&_Equipment` / 4.8b | 80,000 m3/h at 0.2 bar; 2,400 kW | kW | Vacuum blower | Unverified benchmark | Vacuum power |
| `4_Process_&_Equipment` / 4.8c | 111.4 tonne/h; 110 bar; 11,800 kW | tonne/h, bar, kW | 5-stage compressor | Unverified benchmark | Compression |
| `4_Process_&_Equipment` / 4.14 | 48,500,000 USD | USD, 2024 | Purchased equipment cost | Engineering assumption / benchmark | Equipment CAPEX |

### Techno-economic data

| Worksheet/item | Parameter/value | Unit | Source condition | Classification | Consumer |
|---|---|---|---|---|---|
| `5_TEA_&_Financials` / 5.1b | 25 | years | NETL standard lifetime | Engineering assumption | CRF and DCF |
| `5_TEA_&_Financials` / 5.1c | 91.3%; 8,000 h/year | % / h/year | Industrial capacity factor | Engineering assumption | Annual operations |
| `5_TEA_&_Financials` / 5.2 | 52,300,000 | USD | ISBL | Engineering assumption | CAPEX |
| `5_TEA_&_Financials` / 5.3a | 86,200,000 | USD | Civil/EPC | Engineering assumption | Installed CAPEX |
| `5_TEA_&_Financials` / 5.3b | 138,500,000 | USD | Overnight/TASC | Engineering assumption | CRF and LCOC |
| `5_TEA_&_Financials` / 5.4b | 2,350,000; 33.3% make-up | USD/year | 3-year lifetime | Engineering assumption | Sorbent OPEX |
| `5_TEA_&_Financials` / 5.5 | 0.070 USD/kWh; 8,420,000 USD/year | USD/kWh, USD/year | Industrial tariff | Engineering assumption | Electricity cost |
| `5_TEA_&_Financials` / 5.6 | 5.50 USD/GJ; 12,740,000 USD/year | USD/GJ, USD/year | Steam supply | Engineering assumption | Steam cost |
| `5_TEA_&_Financials` / 5.7a-c | 1.4M labor; 3.46M maintenance; 30.42M total | USD/year | Operating basis | Engineering assumption | OPEX |
| `5_TEA_&_Financials` / 5.9 | 8.0% discount; 2.5% inflation; CRF 0.09368 | %, fraction | NETL QGESS stated basis | Engineering assumption | CRF/DCF |
| `5_TEA_&_Financials` / 5.10 | 0.420 kg CO2/kWh | kg CO2/kWh | Grid factor | Engineering assumption | Indirect emissions |
| `5_TEA_&_Financials` / 5.11 | 84.5% | % | Net avoided | Unverified benchmark | Net avoided validation |
| `5_TEA_&_Financials` / 5.12 | 58.20; range 52-66 | USD/t CO2 | Workbook LCOC benchmark | Engineering assumption / benchmark | Cost validation |

### Energy and heat balance

| Worksheet/item | Parameter/value | Unit | Source condition | Classification | Consumer |
|---|---|---|---|---|---|
| `7_Energy_&_Heat_Balance` / 7.1 | 68.4-74.3; mean 74.28 | kJ/mol CO2 | TGA/DSC evidence; DOI 10.1016/j.apenergy.2014.09.057 supplied | Published experimental data | Adsorption/desorption heat |
| `7_Energy_&_Heat_Balance` / 7.2 | 1.35 @60 C; 1.48 @115 C; 1.38 average | kJ/kg K | DSC/pilot report | Published/pilot value retained by source condition | Sensible duty |
| `7_Energy_&_Heat_Balance` / 7.4 | 117,500 kg/bed; 470,000 kg total | kg | Full-scale sizing | Unverified benchmark | Inventory |
| `7_Energy_&_Heat_Balance` / 7.5 | 115 C; 0.20 bar; 18 min | C, bar, min | NCCC operational log | Unverified benchmark | Regeneration |
| `7_Energy_&_Heat_Balance` / 7.6b | 2201 kJ/kg; 0.48 kg/kg; 58,000 kg/h | kJ/kg, kg/kg, kg/h | Steam benchmark | Unverified benchmark | Steam duty |
| `7_Energy_&_Heat_Balance` / 7.7 | 2.60 GJ/t; 80.4 MWth | GJ/t, MWth | Pilot measured / scaled | Published-pilot benchmark context | Regeneration duty |
| `7_Energy_&_Heat_Balance` / 7.8 | 34.5 MWth; 2,960 m3/h cooling water | MWth, m3/h | Cooling benchmark | Unverified benchmark | Cooling duty |
| `7_Energy_&_Heat_Balance` / 7.9 | 5.2 kPa bed; 7.7 kPa train | kPa | Pilot differential pressure | Published-pilot benchmark context | Pressure-drop validation |
| `7_Energy_&_Heat_Balance` / 7.10 | 44 kWh/t auxiliaries; 142 kWh/t total | kWh/t | Pilot/full-scale | Unverified benchmark | Electric-power validation |
| `7_Energy_&_Heat_Balance` / 7.12 | 0.070 USD/kWh; 5.50 USD/GJ | USD/kWh, USD/GJ | 2023/2024 tariff | Engineering assumption | Cost calculations |

## Missing, ambiguous and inconsistent data

- Flue-gas components in the plant sheet sum to 99.5 vol% (18.5 + 67.2 + 4.8 + 9.0), with no explicit 0.5 vol% remainder. CARBONWISE retains 99.5 and warns.
- Workbook `3.6b` reports 514,000 m3/h at 140 C, while ideal conversion from 340,000 Nm3/h is close but depends on exact pressure and compressibility.
- Workbook inventory is 470 tonnes; calculated bed inventory from 226 m3 x 520 kg/m3 x 4 is 470 tonnes.
- The 2.05 mmol/g working capacity and 48-minute/12-minute cycle context do not reconcile with a simple full-capacity inventory calculation; this is not forced.
- Energy sheet reports 135 kWh/t in TEA and 142 kWh/t in the full-scale energy table.
- Steam flow 58,000 kg/h differs from 0.48 kg steam/kg CO2 x 111.38 tonne/h (53,462 kg/h); both remain visible.
- Sensible adsorbent heat 470 tonnes x 1.38 kJ/kg K x 55 K is greater than the worksheet's 10.1 GJ/cycle value; retained as a conflict.
- A steam lifecycle emissions factor is not supplied.
- Detailed financial revenue, carbon credit, inflation cash-flow timing and tax inputs are not supplied.
- Detailed particle diameter is present as 2.5 mm nominal in 1.5a and used only for preliminary Ergun validation.

## Legacy ML worksheet exclusion

Sheet `6_ML_&_Validation_Data` is retained by the workbook loader for traceability only. It is not used in engineering calculations and no AI/ML model, training, prediction or optimization is active in the application. It contains 52-DOI/1,336-row ML benchmark statements and XGBoost/RF validation claims that are outside the conventional engineering calculation scope.

## Excluded data

- Sheet 6 ML features and targets are excluded.
- Properties or values lacking sufficient unit or source context are not inferred.
- The duplicate `data/raw/dataset.xlsx` is not used as a reference source.
