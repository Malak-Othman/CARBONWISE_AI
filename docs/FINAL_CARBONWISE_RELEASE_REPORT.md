# Final CARBONWISE AI Release Report

 status

**SOFTWARE READY FOR RELEASE**

The existing platform is integrated and runnable for software use. Scientific model approval, primary-source validation, and industrial engineering certification remain external governance decisions.

## Architecture

- React/TypeScript frontend with Vite.
- FastAPI backend with authenticated cookie sessions and CSRF checks.
- SQLAlchemy 2 and Alembic.
- PostgreSQL production target; SQLite supported for tests and isolated local use.
- Project, scenario, calculation, ML, and report persistence.
- CSV, XLSX, and PDF export services.
- Docker Compose deployment with PostgreSQL, backend, and nginx frontend proxy.

## Release artifact

Release package:

- `CARBONWISE_AI_RELEASE_20261127.zip`
- SHA-256: `2C3613D171508364C245DF1017F2F7156E3E9DB911ABA43FCB4719CAA9D94493`

The archive excludes `.env`, `.git`, frontend dependencies/build output, caches, local databases, and development-only private files.

## Implemented modules

- Authentication and project ownership
- Dataset upload and scientific processing
- Scientific registry and design-basis evidence
- Literature verification and data-gap workflows
- Owner-scoped process and scenario management
- Scenario duplication and editing
- Mass balance and CO2 capture
- Adsorbent working capacity and inventory
- Cycle, energy, equipment, carbon, and TEA calculations
- One-at-a-time sensitivity
- Scenario comparison
- Local constrained optimization
- Phase 5 exploratory ML status and prediction
- Report/export and calculation traceability
- Health and database readiness endpoints

## Scientific and engineering status

| Dimension | Status |
|---|---|
| Software implementation | Complete for implemented workflows |
| Phase 5 ML validation | Exploratory — not scientifically validated |
| Scientific evidence | Partial — primary DOI and target evidence incomplete |
| Engineering calculations | Supported and preliminary where source evidence is missing |
| Industrial readiness | Not certified |

The Phase 5 XGBoost model is never silently promoted to an approved adsorption correlation.

## Security

Remediations and controls:

- Password Argon2 hashing
- Short-lived HttpOnly JWT access cookies
- CSRF cookie/header validation
- Explicit CORS origin allowlist
- Project and scenario owner checks
- Scientific-reviewer authorization
- Safe 401/403/404 access behavior
- Request correlation IDs
- `.env` excluded from source control
- Dataset storage excluded from source control
- Build, cache, database, node_modules, and release outputs excluded
- Tracked source scan found no credential-like values

The local `.env` is ignored and must not be packaged or committed. If it contains a real database password or JWT secret, rotate it when moving to shared or production environments.

## Database

- Migration head: `20261130_10`
- Configured database after release validation: `20261130_10 (head)`
- Alembic check: no new upgrade operations detected.
- No migration history was rewritten or deleted.

## Tests

Executed in this release pass:

- Full backend suite: passing
- Frontend suite: passing
- Production frontend build: passing
- Python compilation: passing
- Migration head/current/check: passing
- Protected dataset SHA-256 checks: passing

- Backend suite: `116 passed`.
- Frontend suite: `20 passed`.

## Deployment

Supported Windows startup and Docker startup commands are documented in:

- `README.md`
- `docs/INSTALLATION.md`
- `docs/DEPLOYMENT.md`

Docker Compose provides PostgreSQL, backend migration/startup, and nginx frontend proxying.

No external cloud deployment was performed.

## Protected data

Protected datasets remain unchanged:

- Raw workbook
- Cleaned dataset
- Modeling dataset

No protected dataset or trained artifact was overwritten during the release pass.

## Known limitations

- Primary-source verification remains incomplete for the supervised ML target.
- Phase 5 predictions are exploratory.
- Equipment sizing is preliminary.
- TEA and carbon factors require external evidence.
- Optimization has no global optimum or industrial validation claim.
- Cloud deployment is external-account dependent.

## Release recommendation

**Software release: recommended after environment-specific secrets and PostgreSQL provisioning are configured.**

**Scientific/model release: not recommended.**

**Industrial engineering release: not recommended.**
