---
name: extract-service-from-monolith
description: Take one capability out of a working monolith in reversible steps, covering in-process seam, data split, shadow comparison and cutover of writes. Use when a boundary is already chosen and the code must move, when the new service still reads the monolith's tables, when foreign keys and joins block the split, or when a previous extraction ended in two systems writing the same data. Not for replacing a whole old system; see migrate-with-strangler-fig.
license: MIT
metadata:
  subcategory: evolution
  technologies: postgresql, kafka, debezium
  stage: migrate
  level: senior
  environment: backend service
  tools: sql client, feature flags, change data capture
  outputs: internal interface, data ownership transfer, cutover plan with rollback, cleanup list
  related: identify-service-boundaries-with-bounded-contexts, migrate-with-strangler-fig, structure-modular-monolith, backfill-large-tables-safely, merge-microservices-back
  version: '1.0'
  provenance: original
---

# Extract a service from a monolith

End state: the new service alone writes its data, the monolith calls a published interface, and the old tables and code paths are deleted.

## Discover

- Every reader and writer of the target tables: application code, raw SQL, triggers, reports, admin scripts. In PostgreSQL, `pg_stat_statements` finds queries that code search misses.
- Each transaction that writes target tables together with others. This list is the real size of the project.
- Call frequency per request. A function called 300 times in a loop is free in-process and fatal over a network.

## Workflow

Each step ships alone and can be reverted alone.

1. **Create the interface inside the monolith.** Route all callers through it, still in-process. Make it coarse (`getInvoices(ids[])`), returning plain data without ORM objects.
2. **Cut the data ties in place.** Replace joins by calls through the interface, or by a local copy of the few columns needed. Drop foreign keys across the line, and move the tables to their own schema with their own database role. Permission errors now show every forgotten access while a fix is still a one-line change.
3. **Resolve shared transactions** one by one: move the rule to one side, or accept a delay through an outbox event, or write a saga. Do this in the monolith too, where it can be tested cheaply.
4. **Start the service with a copy.** Snapshot plus change capture keeps its database current. The monolith remains the only writer.
5. **Shadow reads**: call both, return the monolith's answer, log differences. Allow for replication lag, or the comparison drowns in false alarms.
6. **Switch reads**, by percentage, with a flag.
7. **Switch writes, in one step per tenant or globally.** Order matters: pause writes, wait until replication lag is zero, advance sequences past the maximum, reverse the direction of replication, then enable writes in the service. The pause is typically seconds; schedule it and announce it.
8. **Hold with reverse replication running** for one or two business cycles. That is the rollback path.
9. **Remove** the old code, tables, flags and replication. Put the date in the plan at the beginning.

## Pitfalls

- **Service first, data later.** A new service on the monolith's tables adds network failure and removes nothing. Any schema change now needs two deployments.
- **Dual writes from the application** in place of replication. One of two writes fails sooner or later, and no log says which.
- **Error behaviour changes.** A local call could not time out. For each caller, choose: fail the request, show a partial result, or queue.
- **Authorisation left behind.** The monolith checked permissions in a controller; the new endpoint trusts the network. Move the check with the data.
- **Nested deployment order.** The monolith needs the service and the service calls back into the monolith. Break the cycle before cutover, or neither can start alone.
- **Shared library of domain models** between both. Copy the few types; a shared package keeps the release coupling.

## Verify

- `REVOKE` the monolith's rights on the extracted schema in production, and see no errors for a full billing cycle.
- Turn the service off in staging. Unrelated pages work.
- Compare row counts and per-day sums on both sides before and after the switch.
- Deploy each side twice in one week without the other.

## Rollback

Until step 7, turn the flag off. After it, pause writes, wait for the reverse stream to drain, and repoint. After step 9, only forward fixes remain, so require explicit sign-off.

## References

- [How to break a monolith into microservices](https://martinfowler.com/articles/break-monolith-into-microservices.html)
- [Parallel Change](https://martinfowler.com/bliki/ParallelChange.html)
- [PostgreSQL logical replication restrictions](https://www.postgresql.org/docs/current/logical-replication-restrictions.html)
