---
name: test-database-code-and-migrations
description: Test queries, constraints and schema migrations against the real engine with fast isolation, and rehearse migrations on populated data and beside the old application version. Use when tests share a dirty database, a migration passed on an empty schema but failed or locked in production, rollback-based tests miss commit-time errors, or models and migrations drift apart. Not for designing the online migration itself; see design-postgresql-online-schema-migrations.
license: MIT
metadata:
  subcategory: integration
  technologies: postgresql, alembic, sqlalchemy, sql
  stage: test
  level: mid
  environment: any
  tools: postgresql, pytest-alembic
  outputs: per-test isolation, migration test job, lock-time check
  related: design-postgresql-online-schema-migrations, run-integration-tests-with-testcontainers, test-upgrade-and-rollback-paths, structure-pytest-fixtures, generate-realistic-test-data
  version: '1.0'
  provenance: original
---

# Test database code and migrations

End state: the schema under test is always built by the migrations, each test sees a clean database in milliseconds, and every migration has run on rows before it meets production.

## Isolation

| Method | Use when | Cannot see |
|---|---|---|
| Wrap each test in a transaction and roll back | Most repository tests | Deferred constraints, `on_commit` hooks, other connections, serialization failures |
| `CREATE DATABASE t1 TEMPLATE app_template` | Code commits, or uses several connections | Nothing; costs a file copy per test |
| `TRUNCATE ... RESTART IDENTITY CASCADE` | Neither of the above fits | Slow with many tables |

- If the code under test calls `commit()`, SQLAlchemy 2 keeps it inside your outer transaction with `Session(bind=connection, join_transaction_mode="create_savepoint")`.
- Run `SET CONSTRAINTS ALL IMMEDIATE` before the rollback, or `DEFERRABLE INITIALLY DEFERRED` foreign keys are never checked.
- Cloning a template waits about five seconds and then fails with "is being accessed by other users" if anything is connected to it. Close the pool used to build it.
- Sequences are not rolled back. Never assert on a generated id.

## Workflow

1. **Build the test schema with the migrations**, not `create_all()`. Otherwise tests exercise a schema that no environment has.
2. **Check drift**: `alembic check` exits non-zero when autogenerate would produce changes. It does not detect everything, for example `CHECK` constraints and renames.
3. **Add structural tests.** `pytest --test-alembic` (pytest-alembic) covers a single head, upgrade from base, models matching the DDL, and downgrades.
4. **Test each data-bearing migration on rows.** Migrate to the previous revision, insert awkward rows (nulls, duplicates, longest strings, orphans) with raw SQL, upgrade, assert on content. Do not insert through current ORM models, because they describe the *new* schema.
5. **Rehearse on production-sized data** restored from a masked snapshot. Record the duration, and which locks were held:

   ```sql
   SET lock_timeout = '2s';
   SELECT relation::regclass, mode, granted
   FROM pg_locks WHERE relation IS NOT NULL AND pid <> pg_backend_pid();
   ```

   Query the locks from a second session while the migration transaction is still open. An `ACCESS EXCLUSIVE` lock held during a backfill is the outage you are looking for.
6. **Run the previous release's test suite against the new schema.** During a rolling deploy both versions are live.

## Pitfalls

- **SQLite in place of Postgres** accepts text in integer columns unless tables are `STRICT`, ignores foreign keys unless `PRAGMA foreign_keys=ON`, and has no comparable row locking.
- **Fast lock acquisition in tests** says nothing. In production the `ALTER` queues behind one long query, and every later query queues behind the `ALTER`. Reproduce it with an idle open transaction.
- **`CREATE INDEX CONCURRENTLY`** cannot run inside a transaction block, so it fails under transactional test wrappers. If it fails halfway, it leaves an `INVALID` index; assert `indisvalid`.
- **Squashing or editing an applied migration** passes on fresh databases only. CI must also upgrade from the last released schema.
- **Query plans on ten rows** are always sequential scans, so an `EXPLAIN` assertion at that size is meaningless.

## Verify

- Insert a duplicate that breaks a new unique constraint in the pre-migration step. The test fails before release.
- Run the suite in random order and in parallel with no cross-test rows.
- Change a model without a migration. CI fails.

## References

- [PostgreSQL template databases](https://www.postgresql.org/docs/current/manage-ag-templatedbs.html)
- [Alembic autogenerate: what it detects](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)
- [SQLAlchemy: joining a session into an external transaction](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html#joining-a-session-into-an-external-transaction-such-as-for-test-suites)
