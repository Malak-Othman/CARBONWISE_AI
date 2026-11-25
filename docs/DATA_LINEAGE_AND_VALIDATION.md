# Data Lineage and Validation

## Lineage graph

```text
Project-owned original upload
  - exact bytes, generated private filename, SHA-256
  - authenticated project owner
       |
       +--> immutable processing version N
              - source dataset/project IDs and source SHA-256
              - pipeline version and explicit user mappings
              - separate private JSONL derivative and SHA-256
              - row/column counts and processing status
              - ordered processing-step parameters/output hashes
              - one structural validation report
                    |
                    +--> optional material row import
                           - processing version ID and source row number
                           - source filename/hash
                           - copied property values and mapping metadata
                           - revisioned material record
```

The original is never overwritten. Before parsing, the service checks the original file length and SHA-256 against its upload record. The derivative has its own hash. A mismatch stops processing instead of producing a success-shaped output. Processing versions and reports are immutable in this implementation. Dataset deletion is restricted while versions/materials depend on it.

## Validation categories

Structural reports can identify:

- blank/missing values by column;
- duplicate full rows;
- row-width differences and inconsistent structures;
- observed source types and invalid values relative to a user-specified expected type;
- formula-backed spreadsheet cells and cached values;
- missing unit, unit-source, or provenance metadata in user mappings.

Validation does not modify content. Expected-type checks are diagnostic only. Source text, numeric formatting, units, row order, blanks, and formulas are not silently changed. Formula text is preserved and not evaluated; formula-backed cells are rejected as imported material measurements.

## Scientific boundary

A file that parses is only structurally processable. A valid header, numeric-looking value, unit label, DOI, user-selected classification, or mapping confirmation is not direct source evidence and cannot mark an observation scientifically verified. Validation does not establish:

- a primary-source match or literature table/page/figure;
- original measurement units, conditions, method, or endpoint;
- equivalence between equilibrium, finite-time, working capacity, or productivity;
- target comparability, applicability domain, or eligibility for model training.

Missing scientific metadata remains missing/unknown. No unit conversions occur, and CO2 volume fraction is not converted into partial pressure without total pressure.

## Ownership and access

Dataset, processing, report, and material-row routes require authentication and resolve ownership through the project and dataset. Inaccessible IDs return 404. API responses expose generated IDs, filenames and hashes where required for lineage, but do not expose local storage paths or artifact basenames.
