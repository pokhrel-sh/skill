---
name: implement-event-sourcing
description: Store state as an append-only event stream with optimistic concurrency, snapshots, upcasting and erasure handled. Use when history is itself a requirement (ledgers, audit, "what did we know on that date"), when designing an event store on PostgreSQL, or when debugging skipped events, version conflicts or slow aggregate loads. Not for publishing integration events from an ordinary table; see implement-transactional-outbox-with-kafka.
license: MIT
metadata:
  subcategory: styles
  technologies: postgresql
  stage: implement
  level: staff
  environment: backend service
  tools: sql client
  outputs: event store schema, aggregate loader, projection checkpointing, event versioning policy
  related: implement-cqrs-read-models, model-temporal-and-bitemporal-data, design-event-driven-architecture, design-tamper-evident-audit-trails, implement-data-subject-requests
  version: '1.0'
  provenance: original
---

# Implement event sourcing

End state: events are the only thing written for the chosen aggregates, concurrent writers cannot corrupt a stream, projections never skip an event, and old events remain readable after years of schema change.

## Decisions

- Use it for the few aggregates whose history is the product: ledgers, bookings, case files. For the rest of the system, ordinary tables plus an audit table are cheaper. Event sourcing an entire application is the most common regret.
- If the need is only "who changed what", an audit trigger or bitemporal table answers it with normal queries.
- Streams should stay short. If one aggregate would collect tens of thousands of events, give it a natural closing point (an accounting period, a shift) and start a new stream with an opening balance event.

## Workflow

1. **Name events as business facts in the past tense**, with the reason included: `AddressCorrected` and `CustomerMoved`, not `CustomerUpdated`. A CRUD-shaped event throws away what you are paying for.
2. **Create the store.** The primary key is the concurrency control.

   ```sql
   CREATE TABLE events (
     stream_id  uuid        NOT NULL,
     version    int         NOT NULL,
     position   bigint      GENERATED ALWAYS AS IDENTITY,
     xid        xid8        NOT NULL DEFAULT pg_current_xact_id(),
     type       text        NOT NULL,
     schema_v   int         NOT NULL,
     data       jsonb       NOT NULL,
     meta       jsonb       NOT NULL,
     at         timestamptz NOT NULL DEFAULT now(),
     PRIMARY KEY (stream_id, version)
   );
   CREATE INDEX ON events (xid, position);
   ```

3. **Load, decide, append.** Fold the stream to version N, run the decision, insert N+1. A unique violation means someone else appended: reload and re-decide. Retrying the same insert with a bumped version skips the business check.
4. **Checkpoint projections on `(xid, position)`** and read only finished transactions:

   ```sql
   SELECT * FROM events
   WHERE (xid, position) > ($1::xid8, $2)
     AND xid < pg_snapshot_xmin(pg_current_snapshot())
   ORDER BY xid, position LIMIT 500;
   ```

   Polling `position > last` alone skips events, since identity values are handed out before commit. The cost of the guard is that a long-running write transaction anywhere in the cluster stalls projections. Make the event insert the transaction's first write: the ID is assigned at the first write, so an earlier one can sort version 8 before version 7.
5. **Add snapshots only after measuring load time.** Store them outside the stream, tagged with the version of the fold code, and discard on mismatch.
6. **Version events by upcasting on read**, one pure function per step (v1 to v2 to v3). Never update stored rows; add a new event type when the meaning changes, not only the shape.
7. **Plan erasure on day one.** Keep personal data in a side table referenced by the event, or encrypt it with a per-person key that can be destroyed. Whether key destruction satisfies GDPR erasure is a question for counsel.

## Pitfalls

- **Events used as the public contract.** Other teams then depend on your internals. Publish separate, coarser integration events.
- **Calling a service while folding.** Exchange rates and prices must be recorded in the event; a replay next year would otherwise give a different balance.
- **Uniqueness across streams**, such as one account per email, is not covered by stream versions. Use a reservation table with a unique constraint in the same transaction.
- **Fixing bad data with UPDATE.** Append a correcting event. Otherwise projections, snapshots and exports disagree with no trace.

## Verify

- Two clients append to the same stream at once: exactly one succeeds, the other re-decides.
- Hold a transaction open after its insert while another commits a later position. The projection must wait, then deliver both.
- Rebuild every projection from zero in staging and diff it against the live one.
- Load every distinct `(type, schema_v)` pair found in production through the current upcasters in CI.

## References

- [Event Sourcing, Martin Fowler](https://martinfowler.com/eaaDev/EventSourcing.html)
- [Azure Architecture Center: Event Sourcing pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing)
- [PostgreSQL transaction ID and snapshot functions](https://www.postgresql.org/docs/current/functions-info.html#FUNCTIONS-INFO-SNAPSHOT)
