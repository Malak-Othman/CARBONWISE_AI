# Release Checklist

## Source and configuration

- [ ] `.env` contains no real secret in source control
- [ ] `.env.example` contains placeholders only
- [ ] JWT secret is unique
- [ ] CORS origins are explicit
- [ ] Cookie secure mode matches deployment
- [ ] Dataset storage is persistent and private

## Database

- [ ] Migration head is `20261130_10`
- [ ] Target database is upgraded normally
- [ ] `alembic check` reports no drift
- [ ] Protected dataset hashes match

## Tests

- [ ] Backend suite passes
- [ ] Frontend suite passes
- [ ] Production frontend build passes
- [ ] Python compilation passes
- [ ] API ownership tests pass
- [ ] Report/export tests pass

## Product status

- [ ] Phase 5 model is labeled exploratory
- [ ] Process and equipment outputs are labeled preliminary
- [ ] TEA and carbon missing data remain blocked
- [ ] No credentials appear in exports or reports

## Release recommendation

A software release may proceed only after the applicable test and configuration checklist items are complete. Scientific approval and industrial readiness remain external governance decisions.
