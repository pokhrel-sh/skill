---
name: design-multi-tenant-isolation
description: Choose silo, pool or mixed tenancy per layer, then contain noisy neighbours, data leaks and tenant-specific failures. Use when designing a SaaS platform, when one customer's import slows everyone, when an enterprise prospect demands a dedicated database, when schema-per-tenant migrations take hours, or when a cache returned another customer's data. Not for row filters inside one database; see implement-row-level-multi-tenancy.
license: MIT
metadata:
  subcategory: scale
  technologies: postgresql, kubernetes, redis
  stage: design
  level: staff
  environment: saas platform
  tools: sql client, load generator
  outputs: tenancy model per layer, quota design, tenant move procedure, isolation tests
  related: implement-row-level-multi-tenancy, implement-postgresql-row-level-security, implement-distributed-rate-limiting, isolate-failures-with-bulkheads, shard-relational-databases
  version: '1.0'
  provenance: original
---

# Design multi-tenant isolation

End state: each layer has a stated tenancy model, no tenant can consume more than a known share of anything, and moving a tenant to another placement is a routine operation.

## Decisions

Decide separately for compute, data, keys and network. "We are multi-tenant" is not one choice.

| Data model | Fits when | What hurts later |
|---|---|---|
| Shared tables with `tenant_id` | Many small tenants, self-service signup | One missing filter leaks; restoring one tenant from backup is manual work |
| Schema per tenant | Tens to low hundreds, moderate customisation | Migrations run once per schema; thousands of schemas bloat the catalog and slow `pg_dump` and planning |
| Database per tenant | Contractual isolation, own encryption key, own restore point | A connection pool per database; fleet tooling becomes a product |

The usual answer is mixed: a shared pool, plus a few dedicated placements running **the same code and schema version**. A dedicated tenant with its own fork is a second product.

## Workflow

1. **Put a tenant directory in front**: tenant ID to placement (cell, database, region). Even if everyone is in cell 1 today, this lookup makes moving a tenant possible later.
2. **Establish the tenant once**, from the verified credential, never from a header or path that the client controls. Carry it in a typed context through jobs, events and logs.
3. **Enforce below the application.** Row-level security, separate credentials, or per-tenant keys catch the query that someone wrote without a filter. In PostgreSQL, table owners bypass row policies unless `FORCE ROW LEVEL SECURITY` is set.
4. **List every shared resource and set a per-tenant cap**: requests, concurrent queries, queue workers, storage, exports, search queries, AI tokens. Limit *concurrency* as well as rate, since ten slow reports do more harm than a thousand quick reads.
5. **Schedule fairly.** A single FIFO queue lets one import of a million rows block all others. Use a queue per tenant with round-robin, or cap jobs in flight per tenant.
6. **Limit blast radius with cells or shuffle sharding.** Giving each tenant 2 of 8 workers yields 28 combinations, so a request that crashes workers fully affects only the tenants with the same pair.
7. **Write the move procedure**: copy, catch up by replication filtered on tenant, short write pause for that tenant, switch the directory entry, verify counts, keep the source read-only for some days.

## Pitfalls

- **Cache and search keys without a tenant.** `user:42` collides between tenants. Build keys through one function that requires the tenant argument.
- **Background jobs and admin tools** run with privileged access and no tenant context; most leaks happen there.
- **`SET` on a pooled connection** survives into the next tenant's request under transaction pooling. Use `SET LOCAL` inside a transaction.
- **Skewed statistics.** A plan made for a tenant with 10 rows is used for one with 50 million. Composite indexes should start with `tenant_id`; check generic plans for the largest tenant.
- **Per-tenant metric labels** for all tenants blow up cardinality. Label the top 20 and group the rest, with details in logs.
- **Unique constraints without `tenant_id`** reveal that another customer already uses a value.

## Verify

- An automated test calls every endpoint as tenant A with tenant B's identifiers. New routes are included by enumeration, not by hand.
- Run one tenant at ten times its quota. The p99 of other tenants changes by less than your stated tolerance.
- Restore a single tenant to yesterday's state in staging and time it.
- Move a synthetic tenant between placements every month.

## References

- [SaaS tenant isolation strategies, AWS](https://docs.aws.amazon.com/whitepapers/latest/saas-tenant-isolation-strategies/saas-tenant-isolation-strategies.html)
- [Azure Architecture Center: tenancy models](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/tenancy-models)
- [Workload isolation using shuffle sharding](https://aws.amazon.com/builders-library/workload-isolation-using-shuffle-sharding/)
- [PostgreSQL row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
