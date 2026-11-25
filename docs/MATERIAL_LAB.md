# Material Lab

## Current functionality

The authenticated Material Lab is project-scoped and supports:

- manual material record creation and revisioned editing;
- property values with explicit labels, quantitative flag, classification, optional unit and unit source, and provenance;
- importing a row from a processed dataset only when the user selects a processing version, supplies a source row number, and confirms the mappings;
- source filename/hash/row lineage for dataset-backed records;
- deletion with confirmation and version history for changes;
- side-by-side comparison of up to four selected records.

Each property can be classified as experimental observation, literature-derived value, user input, engineering estimate, assumption, or unknown. Values are retained as entered. Blank values, quantitative properties without stated units, units without a unit source, and source-like classifications without provenance are reported as warnings.

## Comparison behavior

Properties are aligned by exact user-entered label. The interface displays each value and stated unit as recorded. If unit labels differ or one is unavailable, the interface warns and does not convert values. It does not imply that different records share compatible measurement methods, endpoint definitions, source quality, or conditions.

## Prediction state

The page displays model availability and the Phase 3 blocker. While no approved model is available, there is no prediction form or fabricated prediction chart/value/accuracy/explanation. The backend prediction endpoint independently returns an explicit unavailable/not-approved response.

Dataset-backed material mapping is operational acknowledgement only. It is not source verification or approval of a Phase 3 feature.

## API and ownership

Materials are created/listed under `/api/projects/{project_id}/materials`; individual records support read, patch, delete, and revision history under `/api/materials/{material_id}`. Dataset-row imports use `/api/processed-datasets/{processed_id}/materials`. All project records are restricted to the authenticated owner; cross-user IDs return 404.
