---
name: implement-row-level-multi-tenancy
description: Add a tenant_id to a shared-schema application so that every query, constraint, job, cache key and index stays inside one tenant. Use when a query returned another customer's rows, when retrofitting tenancy onto a single-tenant database, when unique constraints clash between customers, or when background jobs lose tenant context. Not for the database policies themselves; see implement-postgresql-row-level-security.
license: MIT
metadata:
  subcategory: capabilities
  technologies: postgresql, any
  stage: implement
  level: senior
  environment: backend service
  tools: psql
  outputs: tenant-scoped schema, request and job context, leak tests, backfill migration
  related: implement-postgresql-row-level-security, design-multi-tenant-isolation, find-broken-object-level-authorization, design-postgresql-online-schema-migrations
  version: '1.0'
  provenance: original
---

# Implement row-level multi-tenancy

End state: forgetting a tenant filter is caught by a constraint, a default scope or a test before a customer sees it.

## Workflow

1. **Put `tenant_id` on every tenant-owned table**, including join tables and children. Deriving it by joining to a parent makes scoping optional and rules out tenant-leading indexes.
2. **Make cross-tenant references impossible** with composite foreign keys:

   ```sql
   ALTER TABLE projects ADD CONSTRAINT projects_tenant_id_key UNIQUE (tenant_id, id);
   ALTER TABLE tasks ADD CONSTRAINT tasks_project_fk
     FOREIGN KEY (tenant_id, project_id) REFERENCES projects (tenant_id, id);
   ```

   An ordinary key on `project_id` accepts another tenant's project posted in a form, because constraint checks ignore application scoping.
3. **Scope uniqueness**: `(tenant_id, email)` and not `email`, unless identity is global by design.
4. **Derive the tenant from verified membership.** A subdomain, header or path segment is only a *request* for a tenant; check that the signed-in user belongs to it.
5. **Set context once** per request in middleware, and apply it in one data-access layer. Raise an error when it is absent; falling back to "all tenants" is how leaks ship.
6. **Carry it across every boundary**: job payloads, event headers, cache keys, object-storage prefixes, search documents, websocket channels, rate-limit keys and log fields.
7. **Add database policies as the second layer** once scoping works.

## Retrofit order

1. Add `tenant_id` as nullable and write it from the application.
2. Backfill in batches from the owning parent.
3. Add `CHECK (tenant_id IS NOT NULL) NOT VALID`, then `VALIDATE CONSTRAINT`. `SET NOT NULL` afterwards uses the validated check and skips the full scan (PostgreSQL 12+).
4. Build tenant-leading indexes with `CREATE INDEX CONCURRENTLY`, then attach composite keys.
5. Turn on enforcement table by table, with logging before raising.

## Decisions

- **Stay shared or split?** Move a tenant to its own schema or database for contractual isolation, separate encryption keys or restore, or when it dominates load. Schema-per-tenant looks tidy, yet migrations then run once per customer and catalogs grow, which hurts in the thousands.
- **Global tables** (plans, countries) should be on an explicit allowlist, which the schema test reads.

## Pitfalls

- **`ON DELETE SET NULL` on a composite key nulls `tenant_id` as well.** PostgreSQL 15+ accepts `ON DELETE SET NULL (project_id)`.
- **A NULL in any column switches a composite foreign key off** under the default `MATCH SIMPLE`. Keep `tenant_id NOT NULL`.
- **ORM default scopes are bypassed** by raw SQL, `unscoped`, some bulk operations, and admin or reporting paths. List those call sites and review each.
- **Aggregates leak too**: autocomplete, "email already taken" errors, sequential invoice numbers and counts.
- **One giant tenant skews plans.** A generic prepared plan chosen for small tenants can scan badly for the large one. Compare `EXPLAIN` for both.
- **Tenant ID as a metric label** multiplies series count; keep it in logs and traces, or label only the largest customers.
- **Restore is all-or-nothing.** Rehearse exporting and restoring one tenant before a customer deletes their own data.

## Verify

- Seed two tenants with identical data and call every endpoint as tenant A using tenant B's IDs. Generate the cases from the route list, so new routes are covered automatically. Expect 404 each time.
- Fail CI when a table outside the allowlist lacks `tenant_id NOT NULL`:

  ```sql
  SELECT table_name FROM information_schema.tables t
  WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
    AND NOT EXISTS (
      SELECT 1 FROM information_schema.columns c
      WHERE c.table_schema = t.table_schema AND c.table_name = t.table_name
        AND c.column_name = 'tenant_id' AND c.is_nullable = 'NO');
  ```

- Enqueue a job without tenant context and confirm that it raises.
- Search logs and caches for one tenant's marker string while acting as the other.

## References

- [PostgreSQL foreign key constraints](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-FK)
- [PostgreSQL ALTER TABLE notes](https://www.postgresql.org/docs/current/sql-altertable.html)
- [OWASP Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html)
