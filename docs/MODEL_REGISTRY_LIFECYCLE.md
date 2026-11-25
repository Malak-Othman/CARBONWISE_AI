# Model Registry and Lifecycle

## Purpose and current blocker

Task 4C adds typed API schemas and PostgreSQL metadata structures for future approved models. It does not train a model, load or serve an artifact, calculate evaluation metrics, execute model comparisons, perform inference, or generate uncertainty/applicability explanations.

The authoritative Phase 3 decision remains **NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION**. The current candidate records are descriptive only. No Phase 3-unresolved or excluded field becomes approved through the registry, user mappings, or a reviewer flag.

## Stored metadata

Each registry entry can store a unique name/version, framework and artifact format/checksum, feature schema, target definition, training configuration, validation strategy/group key, reproducibility metadata, evaluation metadata, applicability-domain metadata, uncertainty metadata, limitations, creator, review status, reviewer note, and approval timestamps. Local artifact paths are rejected. Evaluation and comparison tables hold metadata, not computed scientific results.

## Lifecycle and controls

- New candidates start as `pending_review`.
- A scientific reviewer can reject a candidate with a note.
- The ordinary review endpoint cannot approve a model while the Phase 3 source/target gate remains blocked; an approval attempt returns HTTP 409.
- Retired/rejected/pending entries are not available for predictions.
- Reviewer status is a database flag with no public self-promotion endpoint. It is not proof of scientific qualification.
- The registry currently has no model-artifact upload/storage API, cohort-manifest builder, training job, evaluation execution, or comparison execution.

## Availability and prediction contract

- `GET /api/ml/availability` returns `available: false`, `status: "unavailable"`, and the active scientific blocker when there is no approved provider.
- `POST /api/ml/predict` returns HTTP 409 with an unavailable/not-approved status and reason. It never substitutes a mock value.
- Prediction outputs, uncertainty intervals, applicability-domain assessments, SHAP values, and accuracy claims are not produced.

An eventual model release requires direct source verification, target definition, a reviewed eligible cohort, leakage checks, group-aware validation, reproducibility metadata, uncertainty/domain checks, and human approval. This document does not approve any of those scientific steps.
