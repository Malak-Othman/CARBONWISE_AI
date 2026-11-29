# MP8 Validation Report

## Automated validation

- Backend suite: 70 passed, 6 deprecation warnings.
- Frontend suite: 19 passed.
- Frontend production build: passed.
- PostgreSQL Alembic revision: `20261127_07 (head)`.
- SQLite migration upgrade/downgrade: passed.
- Protected dataset hashes unchanged.

## Governance validation

The ML status endpoint reports blocked. Adsorbent ranking rejects incompatible units and missing evidence. Optimization rejects missing scientific approval and never returns an optimization result from an absent model. Monte Carlo rejects missing bounds, source, and classification. Decision reports include limitations and do not convert blocked runs into recommendations.

## Visual and browser checks

The frontend production build passed. Browser automation was unavailable, so no browser end-to-end acceptance claim is made.

## Manual acceptance tests

1. Open AI & Optimization and verify every workspace tab loads.
2. Add an adsorbent with matching adsorption/regeneration units and verify a working-capacity result.
3. Add incompatible units and verify score 0 and incompatibility warning.
4. Submit an optimization request without approval and verify blocked status.
5. Submit OAT with no perturbations and verify missing-input blocking.
6. Submit Monte Carlo with missing source and verify blocking.
7. Create a decision report and verify the report lists supporting IDs and limitations.
8. Verify no prediction or recommended model status appears approved.
