# CARBONWISE AI ML Data Governance

## Current readiness and default policy

**No model training, usable inference, user-specific adaptation, or user-data contribution is approved or implemented.** Phase 3 found 48 DOI groups Unverified and 2 Inaccessible, zero Verified source groups, no record-level primary-source capacity matches, and no approved supervised cohort. The candidate capacity endpoint remains scientifically unresolved. Tasks 4B/4C add private CSV/XLSX upload, structural processing, and material-entry metadata; these checks and user mappings do not establish scientific validation or feature approval. The prediction API returns an explicit unavailable/not-approved response and no training workflow consumes uploaded files.

The default for every user dataset is **private to its project and excluded from all training**. Master Prompt 1 adds project-owned process-input and scenario metadata, not a training cohort or target definition. Matching column names do not establish matching definitions, units, endpoints, populations, or measurement methods. Do not automatically mix, impute, convert, train, or contribute data.

## Task 4C implementation boundary

- The processing service verifies the uploaded original's byte length and SHA-256 before creating a separate private, versioned JSONL copy. It records source lineage, pipeline version, explicit user column mappings, processing-step parameters/output hashes, and a structural validation report.
- Validation reports structural headers, data types, missing values, invalid values against a user-entered expected type, duplicate rows, and spreadsheet formula/cached values. Parsing does not execute spreadsheet formulas or alter source values. It does not impute, normalize, convert units, remove rows, or mark data scientifically verified.
- A mapping is project metadata entered by the user. It does not approve any Phase 3 feature, define a literature target, verify a primary source, or authorize model training.
- Material records distinguish experimental observations, literature values, user input, engineering estimates, assumptions, and unknown values; property units and their source remain explicit and may be unavailable. Dataset-backed imports require a chosen processing version and explicit mapping confirmation.
- The model registry stores version, schema/target, configuration, evaluation, reproducibility, applicability, uncertainty, limitations, and reviewer metadata. A reviewer flag authorizes metadata review but cannot bypass the active Phase 3 blocker. Model approval remains rejected with HTTP 409 while the blocker is active. Prediction requests return HTTP 409 and do not produce values.
- The local database migration `20261125_03` stores these metadata structures. It does not add training jobs, artifact loading, metric calculation, model comparison execution, prediction inference, consent, or global contribution workflows.

## Three separate workflows

### 1. Inference with an approved shared model

Future inference may use only a versioned model whose target definition, eligible cohort, feature contract, validation, limitations, and applicability domain have been scientifically approved. A request must freeze:

- model registry ID/version and artifact checksum;
- exact input snapshot, stated units, schema version, and any explicit user-authorized conversions;
- approved shared research dataset release, if used;
- calculation/inference engine version, configuration, timestamp, output units, warnings, limitations, and reproducibility metadata.

Input validation rejects missing/ambiguous required units or target context rather than silently filling or converting them. A later model release does not mutate prior outputs; it creates a new run. Predicted values must be labeled as model predictions, not measurements or verified capacities.

### 2. Optional user-specific adaptation

No adaptation is implemented. Before any future project-scoped fitting, require an explicit user action and a scientific justification that the data and target are compatible with the approved starting model. Validate project ownership, source provenance, units, endpoint, data quality, duplicates, leakage, material/condition overlap, cohort compatibility, and minimum evidence requirements. Isolate artifacts and evaluation to the user's authorized project; never use another user's private records. Report adaptation method, included record/version IDs, exclusions, uncertainty, limitations, and validation separately. Adaptation does not authorize global contribution.

### 3. Optional contribution to global model development

No global contribution is implemented. Participation must be opt-in, purpose-specific, and default-off. Consent must name the policy version, data categories, intended use, retention, and whether derived artifacts may persist after withdrawal. Consent withdrawal blocks future use and queues eligible data for removal under the published retention policy; already released model artifacts require an explicit pre-consent policy because deletion may not reverse learned parameters.

An opted-in upload remains a **candidate**, not training data, until every gate below passes and an authorized curator approves it. No training job may automatically consume all project uploads.

## Admission gates before a candidate enters any cohort

1. **Authority and consent:** project membership is valid; explicit current consent exists for the exact global purpose (for global learning); the user can see and withdraw consent.
2. **Schema:** versioned schema and feature definitions are reviewed; unknown or renamed columns are not mapped by name alone.
3. **Units and basis:** original unit and reporting basis are present; conversions, if requested and scientifically justified, are explicit, recorded, reversible to original values, and never silent.
4. **Target and source:** measurement endpoint, method, material identity, source/provenance, and exact primary-source evidence are sufficient for the proposed cohort. A label such as "capacity" is not a target definition.
5. **Completeness and quality:** missingness, impossible values, duplicates, repeated measurements, formula-derived values, and source conflicts are reported. Do not impute automatically; any approved transformation is versioned and justified.
6. **Leakage:** inspect target-derived and post-outcome features, repeated samples, shared formulations, publication/source grouping, and train/test dependencies. Preserve exclusions and reviewer decisions.
7. **Compatibility:** evaluate the proposed cohort's target, conditions, material family, measurement basis, and domain. A matching column list is insufficient. Out-of-domain records are rejected or separately labeled; they are not silently pooled.
8. **Lineage and reproducibility:** retain original object hash, source row/sample identifiers, parser/schema version, transformation log, dataset version, reviewer, approval time, and cohort manifest.
9. **Human approval:** an authorized scientific reviewer approves cohort membership and an ML/data steward approves operational lineage before any training run is scheduled.

Rejections and exclusions are retained as auditable decisions; a reviewer may request corrected source evidence, but the original upload is preserved.

## Privacy, ownership, and access

- Project data is visible only to authorized project members. The API derives identity from an authenticated session and authorizes every object request; project IDs are not secrets or access grants.
- Shared research sources and approved shared model artifacts are separate from user contributions. User uploads cannot mutate shared data.
- Data sent to a global cohort must be limited to the approved, consented, validated subset. Avoid exporting direct identifiers; retain a protected lineage map if needed for audit and withdrawal.
- Do not put credentials, access tokens, private source files, or experiment data in frontend local storage. The current browser-local project prototype stores only project metadata and is explicitly not account-secure.
- Access, consent changes, upload validation, cohort decisions, training runs, model releases, and deletion requests must be audit logged.

## Versioning and result provenance

- Preserve original uploaded bytes immutably and record a cryptographic hash.
- Each parsed dataset, validation outcome, cohort manifest, consent policy, model artifact, and training run is separately versioned.
- Training and inference manifests identify exact record/version IDs and transformations. A model release cannot rewrite past manifests or results.
- Every output records model/calculation version, input snapshot hash, dataset release, output units, warnings, limitations, and reproducibility metadata.
- Corrections create successor versions; no silent replacement or retrospective relabeling.

## Review and release lifecycle

```text
Private upload
  -> format/schema/unit checks
  -> source, target, provenance and quality review
  -> leakage and compatibility assessment
  -> explicit consent check (global contribution only)
  -> human cohort approval
  -> frozen cohort manifest
  -> separately approved training protocol
  -> evaluation and scientific review
  -> versioned model release or rejection
```

Each transition records actor, timestamp, evidence, status, and reason. A failure at any stage stops the candidate; it does not trigger an automatic fallback cohort.

## Governance limitations

Consent language, regulatory basis, retention and deletion periods, minimum cohort size, scientific acceptance thresholds, model-release criteria, and the behavior of deployed artifacts after consent withdrawal require institutional/legal/scientific review before production. They are intentionally not invented here. Automated tests use temporary synthetic upload files; no research or user dataset was uploaded. No model training, adaptation, inference, or cross-user data sharing was performed.
