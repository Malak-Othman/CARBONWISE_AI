# Scientific AI Completion Report

## Executive status

The real scientific ML workflow is implemented as infrastructure, but no protected-cohort model is trained or approved.

Status:

**NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION**

## Dataset facts

The protected modeling dataset is `data/processed/modeling_dataset.csv`.

- Dimensions: 1,241 rows × 25 columns.
- Target: `CO2 Capacity (mmol/g)`.
- DOI/publication groups: 50.
- Zero-capacity controls: 10.
- Duplicate rows: 0.
- Target range: 0 to 6.93 mmol/g.
- Dataset SHA-256: `373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b`.

## Implemented

- COMPLETE: protected-dataset validation and hash verification.
- COMPLETE: explicit dataset approval request/review workflow.
- COMPLETE: core feature manifest and leakage-exclusion manifest.
- COMPLETE: median/most-frequent imputation and scaling/one-hot pipelines inside sklearn Pipelines.
- COMPLETE: DOI-based GroupKFold evaluation.
- COMPLETE: Dummy, Ridge, Random Forest, SVR, MLP and XGBoost candidate support.
- COMPLETE: R², MAE, RMSE, fold, mean, standard deviation, and baseline comparison structures.
- COMPLETE: permutation-importance explainability.
- COMPLETE: numeric-range and observed-category applicability-domain assessment.
- COMPLETE: project-owned approval and training-run persistence.
- COMPLETE: frontend model-center status, dataset evidence, approval request, and blocked training controls.

## Partial

- PARTIAL: nested hyperparameter tuning. A grouped outer split is implemented; configurable inner tuning can be added after target approval.
- PARTIAL: SHAP. SHAP availability is reported, but unsupported direct pipeline explanations are not presented as scientifically reliable.
- PARTIAL: local prediction explanation. Applicability-domain row assessment is implemented; local SHAP/pipeline-specific explanation remains unavailable until an approved model exists.

## Blocked

- BLOCKED BY MISSING VERIFIED EVIDENCE: training the protected cohort.
- BLOCKED BY MISSING VERIFIED EVIDENCE: model approval and deployment.
- BLOCKED BY MISSING VERIFIED EVIDENCE: primary-source target endpoint and source-specific conditions.

No protected-cohort performance metric is reported because no scientific run was permitted.
