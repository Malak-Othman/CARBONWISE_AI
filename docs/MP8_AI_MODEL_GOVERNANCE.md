# MP8 AI Model Governance

## Approval gate

Current state:

**NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION**

This state is enforced by the existing ML availability endpoint and the MP8 status endpoint. A model may be registered as pending review, but approval and prediction remain blocked.

## Required workflow

1. Freeze a versioned, source-verifiable dataset.
2. Validate row provenance, units, conditions, missingness, leakage fields, target comparability, and DOI completeness.
3. Define an explicit target and applicability domain.
4. Freeze preprocessing and feature engineering; ensure no target or future DOI leakage.
5. Split with DOI-based `GroupKFold` by default.
6. Evaluate DummyRegressor, Ridge, Random Forest, XGBoost, SVR, and MLP against R², MAE, and RMSE.
7. Track each experiment, configuration, cohort hash, metrics, limitations, and artifact digest.
8. Register model versions and obtain reviewer approval.
9. Require a serving provider and applicability checks before publishing predictions.

## Provenance

Every scientific input must be classified as experimental measurement, literature-derived value, industrial measurement, pilot measurement, engineering assumption, calculated value, or missing/unverified value. DOI, document identity, location, units, conditions, uncertainty, and reviewer state must be preserved.

## Leakage and uncertainty controls

The workflow must prevent target-derived features and DOI overlap between training and validation groups. Applicability-domain checks and uncertainty warnings are required for a published model. Model performance is not an engineering recommendation until the scientific approval gate is satisfied.
