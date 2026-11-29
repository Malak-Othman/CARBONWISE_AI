# Final Demonstration Workflow

This demonstration uses only source-inspected laboratory/literature inputs. It does not imply industrial, pilot, or predictive validation.

## 1. Sign in and select a project

Create or select an owner-scoped project. Do not reuse protected research datasets.

## 2. Open the Dataset or Process Designer page

Use the existing application navigation:

- Dataset Explorer for project-owned CSV/XLSX files.
- Process Designer for sources, gas streams, literature cases, configurations, materials, and scenarios.

## 3. Demonstrate the Gibson 2015 literature case

Use the exact source:

- Gibson et al. 2015
- DOI `10.1016/j.micromeso.2015.01.044`
- Tables 1 and 5, Figure 10, and manuscript sections.

Show:
- meso-AC-TETA(30): 274 m2/g, 0.46 cc/g.
- 75 C.
- 0.1 bar CO2.
- 0.9 bar He.
- 1.15 mmol/g after 5 h for TETA30.
- 1.67 mmol/g after 5 h for TETA50; retain 1.33 mmol/g second-run data separately.
- meso-AC-PEI600(100): 1.22 mmol/g cyclic TGA uptake.

Label all values as literature/laboratory experimental data. Do not label He as N2 or convert the TGA partial pressure into an industrial composition.

## 4. Create a descriptive scenario

Select the existing technology label and a literature case. Leave missing industrial flow, humidity, pressure, equipment, regeneration duty, adsorbent inventory, and scale fields empty.

The scenario may be saved as incomplete. Do not claim process readiness.

## 5. Demonstrate blocked calculations

Run:
- Energy balance: blocked.
- Equipment sizing: blocked.
- Capture optimization: blocked.
- Economics: blocked without complete user-sourced monetary inputs.
- Energy and process prediction: unavailable.

## 6. Demonstrate process calculation only when supported

The Master Prompt 2 mass-balance method may be demonstrated only with an explicit mass-fraction composition and positive supported mass-flow unit. The result is a component mass account, not plant performance.

A CO2 capture-fraction calculation may be demonstrated only with an explicit user-supplied capture fraction. It is not literature working capacity.

## 7. Demonstrate carbon and report states

Show missing emission factors and blocked carbon-accounting outputs when the baseline, storage/recovery allocation, or indirect-emissions factor is unavailable.

Generate CSV/XLSX/PDF reports. Reports must show:
- Scenario ID/name.
- Calculation run ID/version.
- Input snapshot hash.
- Missing inputs and warnings.
- No recalculated frontend values.

## 8. Demonstrate scenario comparison

Compare only scenarios with persisted results. Display missing runs and version mismatches. Do not rank or call a scenario optimal.

## 9. Demonstrate governance

State that the ML decision remains:

**NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION**
