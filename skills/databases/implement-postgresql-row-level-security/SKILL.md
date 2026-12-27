---
name: implement-postgresql-row-level-security
description: 'Enforce per-tenant or per-user row access in PostgreSQL with RLS policies that hold under connection pooling and stay fast. Use when tenants share tables, when policies seem to have no effect, when ''invalid input syntax for type uuid: ""'' appears, when "new row violates row-level security policy" is raised, or when queries slow down after enabling RLS. Not for choosing the tenancy model; see implement-row-level-multi-tenancy.'
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql
  stage: implement
  level: senior
  environment: any
  tools: psql
  outputs: roles, policies, isolation tests, plan comparison
  related: implement-row-level-multi-tenancy, design-multi-tenant-isolation, pool-postgresql-connections-with-pgbouncer, encrypt-and-audit-database-access
  version: '1.0'
  provenance: original
---

# Implement PostgreSQL row-level security

End state: a query that forgets its tenant filter returns nothing, a missing tenant context fails closed, and plans still use tenant-leading indexes.

## Workflow

1. **Separate the roles first.** Superusers, roles with `BYPASSRLS` and the **table owner** ignore policies. Most applications connect as the owner, which is why enabling RLS appears to do nothing. Create a login role that owns no tables, and also set `FORCE ROW LEVEL SECURITY` as a second barrier.

   ```sql
   ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
   ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

   CREATE POLICY tenant_isolation ON invoices
     USING (tenant_id = (SELECT nullif(current_setting('app.tenant_id', true), '')::uuid));
   ```

   With no `WITH CHECK`, the `USING` expression also governs inserted and updated rows.
2. **Set context per transaction**: `SELECT set_config('app.tenant_id', $1, true)` directly after `BEGIN`. The third argument makes it local, which is required behind a transaction pooler. Wire it into the one place where transactions are opened.
3. **Keep the subselect.** `(SELECT current_setting(...))` is evaluated once as an InitPlan. Without it, a non-inlinable or expensive function may run for each row.
4. **Lead indexes with `tenant_id`** on every protected table.
5. **Cover the whole surface**: list tables that lack RLS from `pg_class.relrowsecurity`, and make CI fail when a new table with a `tenant_id` column has no policy.
6. **Give jobs and support tools their own roles** with explicit policies, rather than granting them `BYPASSRLS`.

## Decisions

- **Permissive or restrictive?** Several permissive policies are combined with OR, so adding one *widens* access. Use `AS RESTRICTIVE` for rules that must always hold, such as tenancy, alongside permissive ones for roles. At least one permissive policy must exist, or nothing is visible.
- **Session variable or role per tenant?** Variables suit pooled applications. However, anyone who can run arbitrary SQL can change the variable, so this design guards against application bugs and not against SQL injection.

## Pitfalls

- **The empty-string trap.** After a transaction-local setting ends, a custom parameter reads as `''` rather than NULL for the rest of that session. The cast then fails only on *reused* connections. `nullif` in the policy above handles it.
- **Views run with their owner's rights**, bypassing the caller's policies. Set `security_invoker = true` (version 15+). Materialized views store unfiltered rows and cannot have policies.
- **`SECURITY DEFINER` functions** owned by a privileged role bypass policies too.
- **Leaky operators prevent index use.** A user-supplied condition that is not marked `LEAKPROOF` is evaluated after the policy, so an index on `lower(email)` or a trigram index may go unused until the policy itself narrows the rows.
- **Constraints see all rows.** A unique violation or foreign key error reveals that another tenant's value exists. Include `tenant_id` in unique constraints.
- **`TRUNCATE` is not subject to RLS**; revoke it.
- **`pg_dump` as a restricted role** stops with "query would be affected by row-level security policy". Back up with a role that bypasses RLS, or the dump would be silently partial.

## Verify

- As the application role with no context set, every table returns zero rows and inserts fail.
- With tenant A set, attempt to select, update, delete and insert rows for B, and to move an A row to B by updating `tenant_id`. All have no effect or raise an error.
- Run two tenants alternately through one pooled connection and check for bleed.
- Compare plans with and without RLS as the application role, not as a superuser, for whom policies are skipped.

## References

- [Row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [CREATE POLICY](https://www.postgresql.org/docs/current/sql-createpolicy.html)
- [CREATE VIEW security_invoker](https://www.postgresql.org/docs/current/sql-createview.html)
