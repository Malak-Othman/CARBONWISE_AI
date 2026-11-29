# ML Governance Report

## Active approval gate

**NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION**

## Enforcement

- Dataset approval requests remain project-owned and require a matching protected-dataset SHA-256.
- Approval requires scientific-reviewer status.
- Approval rejects unresolved source or target evidence.
- Training requires a matching approved dataset record.
- Protected-data requests produce persisted blocked runs.
- Model review approval is still blocked by the existing model-review gate.
- Prediction remains unavailable.

## Registry integration

The existing `model_registry`, `model_evaluations`, and `model_comparisons` tables remain reused. New additive tables persist project-owned dataset approvals and training runs.

A completed evaluation does not imply deployment eligibility.
