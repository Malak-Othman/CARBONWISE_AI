# ML Applicability-Domain Plan

## Purpose and status

An eventual model must warn when an input is outside the material, operating, or publication domain represented in its approved training data. This plan is prospective; no domain detector, prediction, threshold, or model was produced.

## Checks for future predictions

1. **Unseen categorical values:** compare support, amine, and additive categories with the categories present in the training folds. Distinguish an unseen label from a known category with sparse evidence. Do not silently map an unfamiliar chemical/material to a familiar one or treat an encoded category as physical similarity.
2. **Sparse material families:** report training and validation counts by support, amine, and their combinations. Flag families with insufficient publication and observation coverage; group counts matter, not just row counts.
3. **Numerical range checks:** compare each input with the training-fold observed domain for loading, textural properties, temperature, humidity, CO₂ fraction, and protocol values. Warn for univariate extrapolation and assess multivariate novelty using a documented, fold-fitted method. Do not invent a universal cutoff; calibrate and validate warning levels with grouped folds and scientific review.
4. **Condition/domain checks:** distinguish DAC-range, flue-like concentration, concentrated feed, and sparse intermediate conditions. CO₂ volume fraction is not partial pressure because total pressure is absent. Real flue gas also includes impurities not represented in this dataset.
5. **Missing and ambiguous inputs:** report missing measurements separately from unresolved basis/definition. Never accept `amine_ratio_raw` until the coercion issue is resolved; warn or block use of MW/Mn, additive-ratio, and OH:N features until definitions are documented.
6. **Publication transfer:** evaluate each held-out DOI fold for unseen materials, categories, measurement conventions, and concentration ranges. DOI grouping reduces same-paper leakage but does not eliminate shared formulations or cross-publication dependence.
7. **User-facing outcome:** return an explicit applicability status and the reasons for any warning. If an input lies outside the validated domain, communicate that the prediction is extrapolative and avoid presenting unsupported precision. A warning must not be bypassed by substituting arbitrary values.

Any numerical limits or multivariate-distance thresholds must be derived from an approved training-only procedure and checked against DOI-held-out data. Do not treat a statistical novelty score as proof that a material is physically invalid.

## Limits of the predicted quantity

A material-level capacity prediction cannot independently predict:

- Full-scale capture rate or productivity.
- Working capacity without adsorption/desorption cycle information.
- Regeneration energy.
- CO₂ product purity or recovery.
- Industrial plant performance.
- Net CO₂ avoided.
- CAPEX or OPEX.

These require process, cycle, feed, energy, cost, and equipment data and separate validated engineering models. A high predicted adsorption capacity alone must not be presented as an industrial recommendation.
