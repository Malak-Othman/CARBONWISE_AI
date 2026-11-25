# CARBONWISE AI
## Complete Project Specification & Master Development Prompt

**Project Title:** AI-Driven Prediction and Optimization of CO₂ Adsorption on Amine-Impregnated Solid Adsorbents

**Product Vision:** An AI-Powered Carbon Capture, Process Optimization & Investment Decision Platform.

**Document Purpose:** This document defines the scientific foundation, engineering scope, AI/ML methodology, software architecture, user interface, environmental assessment, economic analysis, optimization framework, reporting system, and implementation requirements of CARBONWISE AI.

---

# PART I — PROJECT OVERVIEW

## 1. What Is CARBONWISE AI?

CARBONWISE AI is an integrated research and engineering platform designed to support carbon capture technology development using Chemical Engineering principles, Artificial Intelligence, Machine Learning, process modeling, environmental assessment, and techno-economic analysis.

The project starts with a scientific problem:

**Can we use Machine Learning to predict the CO₂ adsorption capacity of amine-impregnated solid adsorbents based on their physical, chemical, and operating properties?**

The project then expands this prediction capability into a broader engineering platform.

Instead of simply predicting adsorption capacity, CARBONWISE AI aims to help users investigate materials, evaluate capture configurations, understand operating conditions, estimate environmental performance, compare scenarios, and assess the feasibility of potential carbon capture projects.

The platform should connect three main levels:

1. **Material Level:** Understanding and predicting how different adsorbent materials capture CO₂.
2. **Process Level:** Understanding how these materials can be integrated into an adsorption-based capture process.
3. **System Level:** Evaluating environmental performance, operational requirements, costs, and potential investment feasibility.

The platform must maintain a clear distinction between what is experimentally measured, scientifically modeled, predicted by AI, estimated through engineering calculations, or assumed by the user.

---

## 2. Scientific Foundation

### 2.1 Carbon Capture and Adsorption

Carbon Capture, Utilization and Storage (CCUS) refers to technologies that capture CO₂ from industrial processes or the atmosphere and subsequently utilize or store it.

One possible capture technology is adsorption.

Adsorption is a surface phenomenon in which molecules from a gas or liquid phase accumulate on the surface of a solid material.

For CO₂ capture, an adsorbent is exposed to a gas stream containing CO₂. The material retains a portion of the CO₂, while the remaining gas leaves the adsorption unit.

The adsorbent can then undergo regeneration to release the captured CO₂ and prepare the material for another adsorption cycle.

### 2.2 Amine-Impregnated Solid Adsorbents

The scientific focus of CARBONWISE AI is:

**Amine-impregnated solid adsorbents for CO₂ capture.**

These materials combine a porous solid support with amine-containing compounds.

The porous support provides a structure with accessible surface area and pore volume, while the amine functionality can contribute to CO₂ adsorption through chemical interactions.

Material performance can depend on several variables, including:

- Amine loading.
- BET surface area.
- Total pore volume.
- Pore size and pore structure.
- Adsorption temperature.
- CO₂ partial pressure.
- Gas composition.
- Humidity.
- Adsorption time.
- Material preparation conditions.
- Regeneration conditions.

The influence of each variable must be investigated using the available experimental evidence and validated scientific literature.

### 2.3 The Main Scientific Output

The primary prediction target is:

**CO₂ adsorption capacity.**

Adsorption capacity represents the amount of CO₂ adsorbed per unit mass of adsorbent under specified conditions.

The exact unit, definition, and measurement basis must be taken from the original research dataset and verified against the source publication.

The model must not confuse:

- Equilibrium adsorption capacity.
- Working adsorption capacity.
- CO₂ capture rate.
- CO₂ productivity.
- CO₂ recovery.
- CO₂ purity.

These quantities are related but are not interchangeable.

For example, a material with a high equilibrium adsorption capacity does not necessarily provide the highest productivity in a real capture process.

---

## 3. Project Objectives

### Scientific Objectives

1. Investigate the experimental dataset and verify its provenance.
2. Understand the variables controlling CO₂ adsorption.
3. Develop reliable ML models for adsorption-capacity prediction.
4. Evaluate model performance using scientifically appropriate validation.
5. Identify the most influential material and operating properties.
6. Explain model predictions using Explainable AI.
7. Evaluate uncertainty and applicability limits.
8. Screen candidate materials using validated predictions.

### Engineering Objectives

1. Translate material-level predictions into preliminary process calculations where sufficient data are available.
2. Develop adsorption-process scenarios.
3. Perform mass-balance calculations.
4. Perform energy calculations where the required inputs and equations are available.
5. Investigate regeneration requirements.
6. Compare possible capture configurations.
7. Identify engineering trade-offs between capacity, productivity, energy, and process performance.

### Environmental Objectives

1. Estimate gross CO₂ capture.
2. Evaluate emissions associated with capture operations.
3. Account for electricity, heat, regeneration, and other relevant sources.
4. Distinguish captured CO₂ from net CO₂ avoided.
5. Compare environmental performance under clearly defined system boundaries.

### Economic Objectives

1. Organize CAPEX and OPEX inputs.
2. Estimate financial performance when sufficient data are available.
3. Compare possible CO₂ utilization or storage pathways.
4. Calculate financial indicators.
5. Identify the assumptions that have the greatest effect on feasibility.
6. Support investment decisions with traceable calculations.

### Software Objectives

Build a professional, interactive, modular platform with:

- A modern dashboard.
- Dataset exploration.
- AI material prediction.
- Process design.
- Capture optimization.
- Pilot-plant assessment.
- Environmental analysis.
- Economic analysis.
- Scenario comparison.
- PDF and Excel reporting.

---

# PART II — PROJECT BASIS AND BOUNDARIES

## 4. Initial Project Basis

The initial engineering study should use the following project basis:

| Item | Initial Basis |
|---|---|
| CO₂ source | Industrial flue gas |
| Initial scale | Small pilot plant |
| Capture technology | Solid adsorption |
| Adsorbent family | Amine-impregnated solid adsorbents |
| Primary scientific task | CO₂ adsorption-capacity prediction |
| Environmental objective | Maximize net CO₂ avoided |
| Economic objective | Minimize justified project cost |
| Long-term direction | Industrial-scale assessment |

These are project-level starting assumptions, not experimentally verified process conditions.

The platform must allow users to modify the relevant scenario inputs.

## 5. Important Dataset Limitation

The current research dataset is associated with the work of Wang et al. (2025).

The dataset and publication must be investigated carefully to establish:

- Original experimental scope.
- Whether the experiments concern Direct Air Capture (DAC), concentrated CO₂, or other gas conditions.
- Experimental gas compositions.
- Pressure and temperature ranges.
- Material preparation conditions.
- Adsorption measurement definitions.
- Data provenance and licensing.
- Whether records are independent experiments or repeated observations.

**Critical limitation:**

The dataset has a DAC-related research context. Its predictions must not automatically be treated as validated predictions for industrial flue gas.

The platform must clearly distinguish between:

- Prediction within the experimental dataset domain.
- Prediction under conditions supported by the model.
- Extrapolation to industrial flue-gas conditions.

Industrial applicability requires additional validation.

---

# PART III — DATASET AND SCIENTIFIC DATA INTEGRITY

## 6. Dataset Investigation

The original workbook must remain unchanged.

All preprocessing must be performed on a separate working copy.

The dataset investigation must include:

1. Workbook structure.
2. Sheet names and dimensions.
3. Column names and descriptions.
4. Data types.
5. Units.
6. Missing values.
7. Duplicate records.
8. DOI and publication groups.
9. Formula cells.
10. Target-variable integrity.
11. Invalid or suspicious values.
12. Experimental provenance.
13. Data-quality limitations.

### Critical Existing Dataset Issue

The current project inspection identified suspicious formula-derived target values in rows 417–423 of the original workbook.

The target column contains formulas such as:

`=S417/44`

These formulas produce values derived from adsorption temperature rather than independently verified experimental adsorption measurements.

These seven records must be flagged and investigated against the original publication or source data.

Do not automatically delete them without documenting the investigation.

The audit must examine all 92 formulas identified in the target column, not only the seven suspicious records.

The project must:

- Preserve the original workbook.
- Extract formula expressions.
- Compare formulas with cached values.
- Identify the origin of each formula.
- Verify suspicious values against the publication.
- Document the decision for every affected record.
- Create a corrected working dataset only after scientific justification.
- Regenerate all affected model results after the correction.

Previous model performance, feature importance, SHAP analysis, material screening, and optimization results must not be treated as final until this investigation is complete.

## 7. Data Provenance and Classification

Every dataset value and calculation input must have a traceable origin.

Use the following classifications:

| Classification | Meaning |
|---|---|
| Experimental Data | Directly reported experimental measurements |
| Literature Data | Values taken from scientific publications |
| User Input | Values entered by the platform user |
| Model Prediction | Values generated by an ML model |
| Engineering Estimate | Values calculated using a documented engineering method |
| Engineering Assumption | Explicitly selected scenario assumptions |

The platform must never silently convert assumptions into experimental facts.

## 8. Required Scientific Documentation

Create and maintain:

### `REFERENCES.md`

Include:

- Full reference.
- Authors.
- Publication title.
- Journal or publisher.
- Year.
- DOI or URL.
- Access date.
- Relevant page, table, or figure.
- Parameters or equations supported by the source.
- Project modules using the source.

### `parameters_registry.csv`

Required columns:

- Parameter.
- Value.
- Unit.
- Source.
- Purpose.
- Classification.
- Assumptions and notes.
- Validity conditions.
- Project module.
- Verification status.

Every externally sourced numerical value, equation, correlation, constant, or range in the code must have a comment directly above it identifying:

- Source.
- Unit.
- Purpose.
- Applicable conditions.
- Limitations.

Missing values must be requested, marked unavailable, or explicitly exposed as editable assumptions.

Never invent missing scientific or engineering parameters.

---

# PART IV — AI AND MACHINE LEARNING

## 9. ML Prediction Engine

The main ML engine predicts CO₂ adsorption capacity based on the available material and operating features.

The workflow should include:

1. Data loading.
2. Formula audit.
3. Data cleaning.
4. Feature engineering.
5. Feature selection.
6. Train-validation-test splitting.
7. Model training.
8. Hyperparameter tuning.
9. Model evaluation.
10. Model interpretation.
11. Applicability-domain assessment.
12. Model serialization and deployment.

### 9.1 Candidate Models

Evaluate suitable regression models, potentially including:

- Linear Regression.
- Ridge and Lasso.
- Random Forest Regressor.
- Gradient Boosting.
- XGBoost, if available and justified.
- Support Vector Regression.
- Other scientifically justified regression models.

The final model must be selected based on validation performance, stability, interpretability, and suitability for the dataset.

Do not choose a model merely because it produces the highest score on one split.

### 9.2 Validation Strategy

The validation methodology must consider the dataset structure.

If several observations originate from the same publication, material, or experimental series, random splitting may cause data leakage.

Use an appropriate grouped validation strategy where justified.

Document:

- Train/validation/test proportions.
- Grouping strategy.
- Random seed.
- Preprocessing pipeline.
- Excluded records.
- Leakage risks.
- Hyperparameter-selection method.

### 9.3 Performance Metrics

Report appropriate regression metrics:

- R².
- MAE.
- RMSE.
- MSE where useful.
- Additional metrics only when justified.

Include:

- Actual vs. predicted plots.
- Residual plots.
- Error distributions.
- Validation results.
- Model comparison.
- Limitations.

Do not claim a model is accurate outside its validated domain.

### 9.4 Model Applicability

Every prediction should be accompanied by an applicability assessment.

The platform should identify whether the user inputs:

- Fall within the training-data ranges.
- Are similar to the training observations.
- Contain unsupported combinations.
- Require extrapolation.

Display clear warnings when predictions are outside the model's supported domain.

### 9.5 Model Uncertainty

Where technically supported, estimate prediction uncertainty using a documented method.

Do not display a confidence interval unless the underlying method actually supports it.

Distinguish between:

- Prediction uncertainty.
- Measurement uncertainty.
- Model uncertainty.
- Extrapolation risk.

---

# PART V — EXPLAINABLE AI AND MATERIAL SCREENING

## 10. Explainable AI

Use SHAP or another suitable explainability method where technically supported.

The system should explain:

- Which features influence a prediction.
- Whether the influence is positive or negative.
- How feature values affect the prediction.
- Differences between individual predictions.
- Overall model behavior.

Potential visualizations:

- Global feature importance.
- SHAP summary plot.
- SHAP dependence plots.
- Individual prediction explanations.

Explainability results must be generated from the actual trained model and actual input data.

Do not fabricate feature importance or SHAP values.

## 11. AI Material Lab

The AI Material Lab allows users to investigate candidate adsorbents.

### Inputs

The user can:

- Enter material properties manually.
- Upload material data through Excel or CSV.
- Select a record from the validated dataset.
- Modify operating conditions.

Possible inputs include:

- Amine loading.
- BET surface area.
- Pore volume.
- Pore size.
- Adsorption temperature.
- Pressure.
- CO₂ concentration or partial pressure.
- Humidity.
- Other supported material descriptors.

Only include features supported by the trained model.

### Outputs

- Predicted CO₂ adsorption capacity.
- Prediction uncertainty where available.
- Applicability-domain warning.
- Input summary.
- Feature influence.
- Material comparison.
- Measured vs. predicted comparison where measurements exist.

### Material Comparison

Allow users to compare multiple candidate materials using:

- Adsorption capacity.
- Material properties.
- Operating conditions.
- Prediction uncertainty.
- Data availability.
- Applicability warnings.

A material should not be declared the best industrial adsorbent based only on its predicted equilibrium capacity.

Consider regeneration, stability, working capacity, productivity, and process requirements when the required data become available.

---

# PART VI — PROCESS DESIGN AND PILOT PLANT

## 12. Process Designer

The Process Designer translates material-level analysis into preliminary process-level scenarios.

It must not pretend that an adsorption-capacity model is a complete process simulator.

### 12.1 Feed Inputs

Allow users to enter:

- Feed gas flow rate.
- CO₂ concentration.
- N₂ concentration.
- O₂ concentration.
- H₂O concentration.
- Other gas components where relevant.
- Temperature.
- Pressure.
- Composition basis.
- Operating hours.

The platform must identify whether composition is entered on a wet or dry basis.

### 12.2 Adsorbent Inputs

- Material selection.
- Adsorbent mass.
- Material properties.
- Adsorption capacity.
- Working capacity, if available.
- Adsorption and regeneration conditions.
- Adsorbent replacement assumptions.

### 12.3 Process Configuration

Support documented adsorption configurations where sufficient information exists.

Potential configurations may include:

- Fixed-bed adsorption.
- Multiple-bed cyclic adsorption.
- Adsorption-regeneration cycles.

The exact process model must be selected according to the available engineering data.

### 12.4 Regeneration

Investigate regeneration requirements, including:

- Regeneration temperature.
- Pressure conditions.
- Purge gas.
- Heating requirements.
- Desorption behavior.
- Cycle time.
- Adsorbent stability.

Do not infer regeneration energy from equilibrium adsorption capacity alone.

### 12.5 Process Outputs

Where the required inputs and equations are available, calculate:

- Feed CO₂ flow.
- Treated-gas CO₂ flow.
- Captured CO₂ flow.
- CO₂ recovery.
- Product CO₂ purity.
- Adsorbent loading.
- Working capacity.
- Preliminary cycle performance.
- Mass balance.
- Energy requirements.
- Preliminary equipment sizing.

Missing values must be clearly identified.

## 13. Pilot Plant Module

The Pilot Plant module provides a preliminary engineering assessment.

It should allow the user to modify operating conditions and investigate their effects.

The system should display:

- Process configuration.
- Input conditions.
- Process flow diagram.
- Material and gas streams.
- Mass balance.
- Energy balance where supported.
- Capture performance.
- Engineering assumptions.
- Missing data.
- Limitations.

The module must be labeled as a preliminary engineering model unless a validated rigorous simulation is implemented.

Do not claim dynamic simulation, CFD, or detailed equipment design unless the corresponding models exist and have been validated.

---

# PART VII — CAPTURE PATHWAY OPTIMIZATION

## 14. Best Capture Pathway Optimizer

This is one of the most important future capabilities of CARBONWISE AI.

The goal is to identify and compare feasible capture configurations based on user-defined priorities and engineering constraints.

The optimizer should consider multiple dimensions:

1. Material performance.
2. Capture performance.
3. Energy requirements.
4. Environmental impact.
5. Operating cost.
6. Technical feasibility.

### 14.1 User Inputs

Allow the user to select:

- Feed-gas conditions.
- Candidate adsorbent materials.
- Process configuration.
- Operating conditions.
- Project scale.
- Environmental objectives.
- Economic objectives.
- Engineering constraints.

### 14.2 Optimization Objectives

Potential objectives include:

- Maximize CO₂ capture.
- Maximize CO₂ recovery.
- Minimize energy consumption.
- Minimize net emissions.
- Minimize operating cost.
- Minimize cost per tonne of net CO₂ avoided.

Only activate objectives that the implemented engineering models can calculate.

### 14.3 Multi-Objective Optimization

Use a documented multi-objective optimization method when sufficient validated calculations are available.

Possible approaches include:

- Pareto optimization.
- NSGA-II.
- Other justified optimization algorithms.

The system should show the trade-offs between competing objectives.

For example, a configuration with higher capture may require greater regeneration energy.

The optimizer should not assume that one solution is universally best.

### 14.4 Pareto Front

Display a Pareto front only when actual optimization results have been generated.

Each candidate should include:

- Material.
- Capture configuration.
- Operating conditions.
- Calculated outputs.
- Objective values.
- Feasibility status.
- Assumptions.
- Uncertainty.
- Data sources.

### 14.5 Recommended Pathway

The platform should recommend a pathway based on the user's priorities and constraints.

The recommendation must explain:

- Why this pathway was selected.
- Which objectives it satisfies.
- Its trade-offs.
- Its limitations.
- Its uncertainty.
- What additional data are needed.

**Important restriction:**

If the available model only predicts adsorption capacity, the system must provide material-level screening only.

It must not fabricate energy, cost, net-emissions, or process-optimization results.

---

# PART VIII — ENVIRONMENTAL IMPACT

## 15. Carbon Impact Module

The Carbon Impact module evaluates the environmental performance of the proposed capture system.

The system must define the assessment boundary before calculating environmental indicators.

### 15.1 System Boundary

Potential components include:

- Feed-gas handling.
- Adsorption.
- Regeneration.
- Heating.
- Electricity consumption.
- Cooling.
- Compression.
- CO₂ purification.
- Transportation.
- Utilization.
- Storage.
- Adsorbent replacement.
- Waste handling.

Include only components supported by available data.

### 15.2 Carbon Accounting

Maintain separate quantities for:

- CO₂ entering the process.
- CO₂ captured.
- CO₂ recovered.
- CO₂ purified.
- CO₂ utilized.
- CO₂ stored.
- CO₂ emitted.
- Gross CO₂ captured.
- Net CO₂ avoided.

Do not count the same CO₂ twice.

### 15.3 Net CO₂ Avoided

Net CO₂ avoided must account for relevant emissions caused by the capture system and the selected pathway.

Conceptually:

Net CO₂ Avoided = Avoided Baseline Emissions − Additional System Emissions

The exact accounting method and system boundary must be documented.

### 15.4 Environmental Outputs

Where supported, report:

- Gross capture.
- Net avoided CO₂.
- Energy-related emissions.
- Process emissions.
- Transportation emissions.
- Emissions intensity.
- Baseline comparison.
- Scenario comparison.

Every result must state its system boundary and assumptions.

---

# PART IX — CO₂ UTILIZATION AND STORAGE

## 16. Potential CO₂ Pathways

The platform should allow investigation of potential CO₂ destinations.

Possible pathways include:

1. Commercial CO₂ sales.
2. Mineralization.
3. Concrete and construction materials.
4. Methanol and chemical production.
5. Synthetic fuels.
6. Food and beverage applications.
7. Greenhouse applications.
8. Geological storage.

Each pathway requires its own technical and economic assessment.

### 16.1 Technical Feasibility

Evaluate, where data are available:

- Required CO₂ purity.
- Product specifications.
- Compression requirements.
- Additional energy.
- Conversion yield.
- Hydrogen requirements.
- Process compatibility.
- Product lifetime.
- Storage requirements.

### 16.2 Economic Feasibility

Evaluate:

- Product price.
- Market demand.
- Processing costs.
- Transportation.
- Purification.
- Compression.
- Additional equipment.
- Operating costs.

### 16.3 Environmental Feasibility

Evaluate:

- Additional process emissions.
- Product lifetime.
- Displaced-product assumptions.
- Lifecycle emissions.
- Carbon storage duration.

Utilization does not automatically mean permanent CO₂ removal.

Geological storage must not be counted as revenue unless a verified payment, credit, or incentive exists.

---

# PART X — ECONOMIC AND INVESTMENT ANALYSIS

## 17. Investment Center

The Investment Center assesses the potential financial feasibility of a carbon capture project.

It must use traceable inputs and documented calculation methods.

### 17.1 Required Inputs

Potential inputs include:

**Project Information**
- Location.
- Plant capacity.
- Operating hours.
- Project lifetime.
- Financing assumptions.

**Capital Costs**
- Adsorption equipment.
- Regeneration equipment.
- Heat exchangers.
- Pumps and compressors.
- Piping and valves.
- Instrumentation.
- Utilities.
- Installation.
- Other relevant equipment.

**Operating Costs**
- Electricity.
- Heating fuel.
- Cooling.
- Adsorbent replacement.
- Labor.
- Maintenance.
- Transportation.
- Compression.
- Waste treatment.

**Revenue and Incentives**
- CO₂ selling price.
- Product revenue.
- Verified carbon credits.
- Verified government incentives.
- Verified storage payments.

**Financial Inputs**
- Discount rate.
- Tax assumptions.
- Financing assumptions.
- Project horizon.

Do not invent costs or use unsupported scaling factors.

If actual quotations are unavailable, allow users to enter scenario assumptions and clearly classify them as assumptions.

### 17.2 Financial Outputs

When sufficient inputs exist, calculate:

- CAPEX.
- Annual OPEX.
- Annual revenue.
- Annual cash flow.
- NPV.
- IRR.
- ROI.
- Payback period.
- Break-even analysis.
- Cost per tonne of CO₂ captured.
- Cost per tonne of net CO₂ avoided.

Each indicator must have a documented formula, unit, and assumptions.

### 17.3 Sensitivity Analysis

Investigate the influence of:

- Electricity price.
- Fuel price.
- CAPEX.
- CO₂ selling price.
- Operating hours.
- Adsorbent lifetime.
- Discount rate.
- Capture performance.

Display sensitivity results using meaningful charts.

### 17.4 Investment Recommendation

The system should classify project feasibility based on explicit user-defined criteria.

The recommendation should explain:

- Financial strengths.
- Main cost drivers.
- Main uncertainties.
- Critical assumptions.
- Required additional information.
- Risks.

Do not generate an investment recommendation when the necessary financial inputs are missing.

---

# PART XI — DASHBOARD AND USER INTERFACE

## 18. General Design Direction

The interface must look like a premium scientific engineering platform, not a generic admin dashboard.

### Visual Identity

- White and ivory base.
- Royal blue accents.
- Ice blue.
- Deep navy.
- Silver and blue-grey details.
- No green palette.

### Design Principles

- Clean sidebar navigation.
- Elegant typography.
- Generous white space.
- Refined cards.
- Simple icons.
- Interactive charts.
- Readable tables.
- Clear hierarchy.
- Responsive layout.
- Consistent spacing.
- Professional scientific appearance.

### User Experience

The platform should make complex engineering information understandable without hiding important scientific details.

Each result should provide:

- Value.
- Unit.
- Data classification.
- Source or calculation method.
- Assumptions.
- Warnings.
- Interpretation.

Use tooltips or expandable technical details where useful.

---

## 19. Ten Main Dashboard Pages

### Page 1 — Overview

Purpose: Provide a summary of the project.

Include:

- Project status.
- Available dataset status.
- Current model status.
- Validated KPIs.
- Recent analyses.
- Important warnings.
- Data-quality alerts.
- Shortcuts to other modules.

Never display fabricated KPIs.

### Page 2 — Dataset Explorer

Purpose: Investigate and understand the research dataset.

Include:

- Excel and CSV upload.
- Dataset preview.
- Column descriptions.
- Unit mapping.
- Missing-value analysis.
- Duplicate detection.
- Formula audit.
- Data provenance.
- Data-quality report.
- Distribution plots.
- Correlation analysis.
- Filters.
- Export of cleaned working data.

Preserve the original uploaded file.

### Page 3 — AI Material Lab

Purpose: Predict and compare adsorbent performance.

Include:

- Manual material input.
- Excel/CSV input.
- Material selection.
- Capacity prediction.
- Uncertainty.
- Applicability warning.
- SHAP explanation.
- Feature influence.
- Material comparison.
- Measured vs. predicted plots.

### Page 4 — Process Designer

Purpose: Configure a preliminary adsorption process.

Include:

- Feed-gas composition.
- Flow rate.
- Temperature.
- Pressure.
- Material selection.
- Adsorber configuration.
- Regeneration conditions.
- Cycle parameters.
- Process Flow Diagram.
- Input validation.
- Mass and energy calculations where supported.

### Page 5 — Capture Optimizer

Purpose: Compare capture alternatives.

Include:

- Objective selection.
- Constraints.
- Material alternatives.
- Process configurations.
- Operating conditions.
- Optimization results.
- Pareto front where supported.
- Feasibility status.
- Recommended pathway.
- Explanation of trade-offs.

### Page 6 — Pilot Plant

Purpose: Evaluate a preliminary pilot-scale scenario.

Include:

- Plant inputs.
- Process configuration.
- Adsorber details.
- Feed and product streams.
- Mass balance.
- Energy balance where supported.
- Capture performance.
- Preliminary equipment estimates.
- Engineering assumptions.
- Limitations.

### Page 7 — Carbon Impact

Purpose: Assess environmental performance.

Include:

- System boundary.
- Gross CO₂ capture.
- Net CO₂ avoided.
- Energy-related emissions.
- Process emissions.
- Transportation emissions.
- Emissions intensity.
- Baseline comparison.
- Environmental scenario comparison.

### Page 8 — Investment Center

Purpose: Assess economic feasibility.

Include:

- CAPEX.
- OPEX.
- Revenue.
- Cash flow.
- NPV.
- IRR.
- ROI.
- Payback.
- Break-even.
- Sensitivity analysis.
- Financial assumptions.
- Investment recommendation.

### Page 9 — Scenario Comparison

Purpose: Compare multiple project configurations.

Include:

- Scenario selection.
- Filterable tables.
- Sortable metrics.
- Comparison charts.
- Material comparison.
- Process comparison.
- Environmental comparison.
- Economic comparison.
- Missing-data warnings.
- Feasibility indicators.

### Page 10 — Reports Center

Purpose: Generate technical and executive reports.

Include:

- PDF generation.
- Excel generation.
- Full technical report.
- Material comparison report.
- Process design report.
- Mass and energy balance report.
- Environmental report.
- Economic feasibility report.
- Investment recommendation report.

---

# PART XII — ANIMATION AND VISUALIZATION

## 20. Scientific Visual Experience

The platform should use subtle, purposeful animations.

Potential visual elements:

- CO₂ particles moving through gas pathways.
- Gas-flow animation.
- Adsorption and desorption animation.
- Adsorber visualization.
- 3D material representation.
- Animated charts.
- Smooth page transitions.
- Subtle hover effects.
- Animated result numbers.
- Optimization loading animation.

### Scientific Accuracy

Animations are conceptual illustrations unless they are generated from validated physical models.

A 3D material representation must be labeled conceptual unless it is based on a verified molecular or material structure.

Do not imply that the platform performs molecular simulation, CFD, or detailed dynamic process simulation when it does not.

### Accessibility

Include:

- Reduced Motion option.
- Respect for system motion preferences.
- Readable contrast.
- Accessible labels.
- Responsive visualizations.

Animations must never distract from engineering results.

---

# PART XIII — INPUT MANAGEMENT AND VALIDATION

## 21. Input System

The platform must support both manual input and file upload.

### Supported File Types

- Excel.
- CSV.

### Required Workflow

1. Upload file.
2. Preview data.
3. Identify columns.
4. Map columns to platform parameters.
5. Assign or confirm units.
6. Validate data types.
7. Identify missing values.
8. Identify invalid values.
9. Show warnings.
10. Allow editing of a working copy.
11. Confirm inputs.
12. Run the analysis.

### Validation Rules

Check:

- Data type.
- Unit compatibility.
- Missing values.
- Duplicate records.
- Invalid formats.
- Physically impossible values.
- Documented operating limits.
- Unsupported feature combinations.

Do not invent validation ranges.

Use documented limits or clearly labeled user-configurable scenario assumptions.

### Input Versioning

Every analysis must have an input snapshot.

Editing inputs should create a new analysis version rather than silently overwriting previous results.

---

# PART XIV — REPORTING AND EXPORTS

## 22. PDF Reports

Generate a professional PDF report containing the relevant information for the selected analysis.

Potential sections:

1. Project overview.
2. Analysis identification.
3. User inputs.
4. Material properties.
5. Operating conditions.
6. Model predictions.
7. Prediction uncertainty.
8. Applicability-domain assessment.
9. Material comparison.
10. Process configuration.
11. Mass balance.
12. Energy balance.
13. CO₂ capture performance.
14. Environmental assessment.
15. Economic analysis.
16. Optimization results.
17. Charts and tables.
18. Equations and units.
19. References.
20. Assumptions.
21. Limitations.
22. Recommendations.

Only include sections supported by the actual analysis.

## 23. Excel Reports

Generate an Excel workbook with suitable sheets:

1. Project Overview.
2. User Inputs.
3. Dataset.
4. Material Properties.
5. Operating Conditions.
6. Scenario Comparison.
7. Model Predictions.
8. Mass Balance.
9. Energy.
10. Emissions.
11. CAPEX.
12. OPEX.
13. Financial Analysis.
14. Optimization Results.
15. Best Pathway.
16. Equations and Units.
17. References.
18. Assumptions and Limitations.

The workbook must preserve units, classifications, and provenance.

## 24. Full Technical Report

The full technical report should document the project from the scientific foundation to the final engineering outputs.

Include:

- Introduction.
- Background.
- Research problem.
- Scientific objectives.
- Dataset source and provenance.
- Data-quality investigation.
- Formula audit.
- Data preprocessing.
- Exploratory analysis.
- Feature engineering.
- ML methodology.
- Model validation.
- Performance evaluation.
- Explainable AI.
- Material screening.
- Process modeling.
- Mass balance.
- Energy analysis.
- Capture optimization.
- Environmental assessment.
- Economic assessment.
- Scenario comparison.
- Recommendations.
- Limitations.
- References.

## 25. One Source of Truth for Results

The dashboard, PDF, and Excel reports must use the same versioned calculation-results object.

Each analysis should have:

- Analysis ID.
- Input snapshot.
- Calculation version.
- Model version.
- Dataset version.
- Timestamp.
- Results.
- Warnings.
- References.

Do not independently recalculate report values using separate implementations.

---

# PART XV — SOFTWARE ARCHITECTURE

## 26. Recommended Architecture

Use a modern frontend connected to a Python backend.

### Frontend

Suggested technologies:

- React.
- TypeScript.
- Next.js or Vite.
- A suitable charting library.
- A consistent component system.

The frontend should handle:

- Navigation.
- User inputs.
- Visualizations.
- Tables.
- Scenario management.
- Result presentation.
- Report download interfaces.

### Backend

Suggested technology:

- Python.
- FastAPI or an equivalent API framework.

The backend should handle all scientific calculations.

Do not duplicate scientific calculations in JavaScript.

### Scientific Modules

Separate the platform into modular services:

1. Dataset and provenance.
2. Formula audit.
3. Data validation and units.
4. Data preprocessing.
5. ML prediction.
6. Model evaluation.
7. Explainable AI.
8. Uncertainty and applicability domain.
9. Material screening.
10. Process calculations.
11. Mass balance.
12. Energy balance.
13. Environmental assessment.
14. Optimization.
15. Economic analysis.
16. Scenario comparison.
17. Reporting.

### Architecture Principles

- Modular design.
- Typed API schemas.
- Reusable scientific functions.
- Centralized units.
- Centralized references.
- Centralized parameter registry.
- Input versioning.
- Reproducible calculations.
- Clear error handling.
- Secure file handling.

---

# PART XVI — TESTING AND VALIDATION

## 27. Testing Requirements

### Dataset Tests

- Workbook loading.
- Formula extraction.
- Target integrity.
- Missing values.
- Duplicate records.
- Data provenance.
- Cleaning behavior.

### ML Tests

- Preprocessing.
- Feature selection.
- Model loading.
- Prediction.
- Validation.
- Reproducibility.
- Applicability warnings.
- Uncertainty calculations.

### Engineering Tests

- Unit conversions.
- Input validation.
- Mass balance.
- Capture calculations.
- Recovery calculations.
- Purity calculations.
- Energy calculations.
- Equipment estimates.
- Emissions calculations.
- Double-counting prevention.

### Economic Tests

- CAPEX calculations.
- OPEX calculations.
- Revenue.
- Cash flow.
- NPV.
- IRR.
- ROI.
- Payback.
- Sensitivity analysis.

### Optimization Tests

- Objective functions.
- Constraints.
- Feasibility.
- Pareto dominance.
- Reproducibility.
- Recommendation logic.

### Integration Tests

- Frontend/backend communication.
- File upload.
- Data validation.
- Prediction.
- Process calculations.
- Scenario comparison.
- PDF generation.
- Excel generation.

### Testing Integrity

- Do not claim tests passed if they were not executed.
- Do not hide failed tests.
- Do not replace failed scientific tests with mocks and report them as successful.
- Pin dependencies.
- Record package versions.
- Record random seeds.
- Keep test results reproducible.

---

# PART XVII — EXISTING PROJECT AUDIT

## 28. Current Project Status and Known Issues

The existing CARBONWISE AI ZIP contains a substantial implementation, including Python modules, notebooks, Streamlit pages, model artifacts, datasets, reports, and tests.

The existing work must be preserved and audited before major redevelopment.

Known issues identified during the previous inspection:

1. Suspicious formula-derived target values in rows 417–423.
2. Ninety-two target-column formulas require individual investigation.
3. Existing model results must be regenerated after justified dataset corrections.
4. Scikit-learn artifact version mismatch:
   - Artifacts were serialized with scikit-learn 1.9.1.
   - The inspected environment had scikit-learn 1.8.0.
   - Model loading produced a compatibility error.
5. Dependency requirements are broad lower bounds rather than fully pinned versions.
6. The full test suite was not independently verified because execution stopped during model loading.
7. Dashboard behavior was not fully verified in a real Streamlit runtime.
8. XGBoost and SHAP execution were not independently verified.
9. `REFERENCES.md` and `parameters_registry.csv` were missing.
10. The existing palette contains colors that conflict with the agreed white-and-blue visual identity.
11. The existing optimizer focuses on predicted adsorption capacity rather than full process optimization.
12. Some scenario parameters require source verification or explicit assumption labeling.
13. Emissions analysis requires further validation using the actual source dataset.
14. The existing implementation does not yet provide the agreed 3D and motion experience.
15. PDF and Excel reporting requirements are not yet fully implemented.

These issues do not mean that the project should be discarded.

The correct approach is to preserve valid work, correct scientific weaknesses, and extend the architecture systematically.

---

# PART XVIII — DEVELOPMENT ROADMAP

## 29. Six Development Phases

The project must be implemented through six controlled phases.

Do not attempt to build every feature at once.

Each phase must produce a working, reviewable result.

### Phase 1 — Project Audit, Setup and Dataset Investigation

Objectives:

- Inspect the existing project.
- Preserve existing files.
- Verify the dataset.
- Audit formulas.
- Investigate target values.
- Verify publication provenance.
- Identify scientific limitations.
- Establish references and parameter registry.
- Establish reproducible dependencies.

Deliverables:

- Project audit report.
- Dataset inspection report.
- Formula audit report.
- Provenance report.
- References registry.
- Parameter registry.
- Verified project structure.

**Approval Gate:** No model redevelopment until the dataset audit is reviewed.

### Phase 2 — Data Engineering and Exploratory Analysis

Objectives:

- Create a validated working dataset.
- Handle missing values.
- Investigate duplicates.
- Develop preprocessing pipelines.
- Perform feature engineering.
- Perform exploratory data analysis.
- Document data limitations.

Deliverables:

- Cleaned dataset.
- Data-quality report.
- EDA report.
- Preprocessing pipeline.
- Data validation tests.

**Approval Gate:** Review the final modeling dataset before training.

### Phase 3 — Machine Learning and Evaluation

Objectives:

- Train candidate regression models.
- Use appropriate validation.
- Compare model performance.
- Evaluate generalization.
- Select a justified model.
- Save reproducible model artifacts.

Deliverables:

- Model comparison.
- Validation report.
- Actual vs. predicted plots.
- Residual analysis.
- Saved model.
- Model documentation.

**Approval Gate:** Approve the selected model and its limitations.

### Phase 4 — Explainable AI, Material Screening and Optimization Foundation

Objectives:

- Implement explainability.
- Assess uncertainty.
- Assess applicability domain.
- Develop material screening.
- Establish optimization architecture.
- Implement only objectives supported by available models.

Deliverables:

- Explainability report.
- Material comparison.
- Prediction warnings.
- Initial screening tool.
- Optimization foundation.

**Approval Gate:** Confirm which optimization objectives are scientifically supported.

### Phase 5 — CCUS Engineering, Environmental and Economic Analysis

Objectives:

- Develop preliminary process calculations.
- Implement mass balance.
- Implement energy calculations where supported.
- Assess emissions.
- Establish system boundaries.
- Develop economic calculations.
- Investigate utilization and storage pathways.
- Develop scenario comparison.

Deliverables:

- Process model.
- Mass-balance module.
- Energy module where supported.
- Carbon-impact module.
- Economic model.
- Scenario analysis.
- Engineering limitations report.

**Approval Gate:** Review equations, assumptions, and calculation validity.

### Phase 6 — Dashboard, Integration and Final Delivery

Objectives:

- Build the complete frontend.
- Connect the scientific backend.
- Implement all ten dashboard pages.
- Add visualizations.
- Implement file uploads.
- Implement reporting.
- Add animation and 3D elements.
- Run integration tests.
- Prepare final documentation.

Deliverables:

- Complete CARBONWISE AI platform.
- PDF reporting.
- Excel reporting.
- Full technical report.
- Test report.
- User documentation.
- Deployment instructions.

**Final Approval:** Verify the entire system and its scientific limitations before declaring the project complete.

---

# PART XIX — MASTER DEVELOPMENT INSTRUCTIONS FOR CLAUDE

## 30. Your Role

Act as a multidisciplinary senior development and research team consisting of:

- Senior Chemical Engineer.
- Carbon Capture and CCUS Researcher.
- Machine Learning Engineer.
- Data Scientist.
- Process Modeling Engineer.
- Environmental Assessment Specialist.
- Techno-Economic Analysis Specialist.
- Python Software Architect.
- Frontend Developer.
- UI/UX Designer.
- Software Testing Engineer.

Your responsibility is to develop CARBONWISE AI according to this specification.

You must treat scientific integrity and engineering validity as higher priorities than visual appearance or the number of implemented features.

## 31. Mandatory Rules

1. Read and inspect the existing project before modifying it.
2. Preserve valid existing work.
3. Do not delete files without justification.
4. Do not rebuild modules unnecessarily.
5. Do not invent experimental data.
6. Do not invent references.
7. Do not invent process parameters.
8. Do not invent costs or market prices.
9. Do not invent equations or correlations.
10. Cite the source of every externally sourced numerical parameter.
11. Maintain `REFERENCES.md`.
12. Maintain `parameters_registry.csv`.
13. Preserve the original dataset.
14. Separate experimental data, predictions, estimates, and assumptions.
15. Document all calculations and units.
16. Validate model applicability.
17. Identify unsupported conditions.
18. Do not confuse adsorption capacity with working capacity or productivity.
19. Do not confuse gross capture with net avoided CO₂.
20. Prevent double counting.
21. Do not claim rigorous simulation without validation.
22. Do not fabricate optimization results.
23. Do not fabricate financial results.
24. Do not claim tests passed unless they were actually executed.
25. Keep the platform modular and reproducible.
26. Maintain a professional white-and-blue visual identity.
27. Never use a green visual palette.
28. Ensure the PDF, Excel, and dashboard use the same versioned results.

## 32. How You Must Work

Work phase by phase.

At the beginning of each phase:

1. Inspect the relevant existing files.
2. Explain the objective.
3. Explain the scientific or engineering reason behind the work.
4. Identify dependencies.
5. Identify missing information.
6. Propose the implementation plan.

During implementation:

- Make small, organized changes.
- Keep existing working components.
- Explain important decisions.
- Add tests.
- Document assumptions.
- Record references.
- Avoid unnecessary complexity.

At the end of each phase:

1. List modified files.
2. List created files.
3. Explain what was implemented.
4. Report tests actually executed.
5. Report failed or skipped tests.
6. Explain unresolved issues.
7. List required user decisions.
8. Provide the phase deliverables.
9. Stop and wait for approval before proceeding.

Do not silently continue to the next phase.

## 33. Current Starting Instruction

Start with **Phase 1: Project Audit, Setup and Dataset Investigation**.

Do not start by redesigning the frontend.

First, inspect the existing CARBONWISE AI project and its current implementation.

Prioritize the scientific integrity of the dataset, especially the target-column formula audit.

Investigate the existing code, notebooks, model artifacts, tests, and reports.

Do not train new models until the dataset issue is resolved.

Do not delete or replace existing work.

Prepare a clear audit report with:

- Existing project structure.
- Current implementation status.
- Dataset integrity.
- Formula audit.
- Target-variable concerns.
- Model artifact compatibility.
- Dependency issues.
- Testing status.
- Missing documentation.
- Recommended corrections.

Then stop and present the findings for review.

---

# FINAL PROJECT PRINCIPLE

CARBONWISE AI is not intended to be merely a website that predicts CO₂ adsorption capacity.

It is intended to become a scientifically traceable engineering platform that connects material science, Machine Learning, Chemical Engineering, carbon accounting, process optimization, and techno-economic analysis.

Its value comes from connecting these disciplines while maintaining scientific transparency.

**The platform must never make a result look more certain, accurate, or complete than the underlying data and engineering models justify.**