---
name: implement-cqrs-read-models
description: Build separate query-side projections from a write model, with rebuilds, lag tracking and read-your-writes handling. Use when list and search screens need heavy joins across aggregates, when write-side indexes exist only for reports, when users save something and "it isn't there yet", or when a projection must be rebuilt. Not for storing events as the source of truth; see implement-event-sourcing.
license: MIT
metadata:
  subcategory: styles
  technologies: postgresql, kafka, elasticsearch, redis
  stage: implement
  level: senior
  environment: backend service
  tools: sql client, message broker
  outputs: projection code, rebuild procedure, lag metric, consistency behaviour per screen
  related: implement-event-sourcing, denormalize-for-read-performance, implement-transactional-outbox-with-kafka, handle-replication-lag-in-applications, choose-consistency-models
  version: '1.0'
  provenance: original
---

# Implement CQRS read models

End state: each expensive screen reads one purpose-built table that can be dropped and rebuilt at any time, and users never see their own change disappear.

## Decisions

Take the first row that solves the measured problem.

| Option | Choose when | Cost |
|---|---|---|
| Better index or query | The plan shows a fixable scan | None of the below |
| Read replica | Load is the issue, shape is fine | Replica lag |
| Materialized view | Minutes of staleness are fine and the source is one database | `REFRESH ... CONCURRENTLY` still recomputes everything and needs a unique index |
| Projection updated in the same transaction | One database, modest fan-out, users need it immediately | Slower writes, and lock contention on aggregated rows |
| Asynchronous projection | Different store, several sources, or costly fan-out | Everything in this skill |

## Workflow

1. **Design from the screen.** One table per query shape, keyed for that query. Resist one general read table; it becomes a second domain model.
2. **Feed it from a reliable stream**: outbox events or change data capture. Publishing straight after commit loses updates, and a projection never recovers from a lost event by itself.
3. **Store the source version on each row and apply only newer ones.**

   ```sql
   INSERT INTO order_list (order_id, status, total_minor, source_version)
   VALUES ($1, $2, $3, $4)
   ON CONFLICT (order_id) DO UPDATE
     SET status = EXCLUDED.status, total_minor = EXCLUDED.total_minor,
         source_version = EXCLUDED.source_version
     WHERE order_list.source_version < EXCLUDED.source_version;
   ```

   This makes duplicates and reordering harmless for state. Counters need a separate processed-event table, because `count + 1` has no version to compare.
4. **Commit the row and the stream position together** when the store supports it. Otherwise write first, then advance the position.
5. **Pick a consistency behaviour per screen** (below) and write it into the ticket for that screen.
6. **Build the rebuild path before launch**: create `order_list_v2`, replay from the beginning while v1 serves, wait until lag matches v1, compare, then switch the name.

## Handling a user's own write

- Return the resulting `source_version` from the command. The read API accepts a minimum version and waits briefly, falling back to the write model after a deadline of, say, 500 ms.
- Or navigate to a detail page served from the write side, and leave only lists eventually consistent.
- Showing the change optimistically in the UI is fine for edits. It is dangerous for anything the server may reject.

## Pitfalls

- **Deletes.** Upsert handlers ignore them, so rows accumulate forever. Keep a tombstone with its version; physically deleting the row lets a late, older event resurrect it.
- **Rebuilds with side effects.** A projector that also sends email resends years of it on replay. Side effects belong in a different consumer.
- **Validating commands against the read model.** Uniqueness or balance checks there race with lag. Enforce them on the write side.
- **Retention shorter than history.** Kafka's default topic retention is 7 days. Replaying "from the beginning" then yields only recent orders, with no error. Use compaction, or snapshot from the source first.
- **A renamed event field** breaks the rebuild months later, when old events meet the new projector.

## Verify

- Chart projection lag as seconds between source commit and row commit, not consumer offset lag; ten messages may be ten seconds or an hour.
- Reconcile nightly: counts and a checksum per day bucket between write side and read model.
- Replay the same day's events twice and shuffled across keys. The table must be byte-identical.
- Time a full rebuild on production volume and put the figure in the runbook.

## References

- [CQRS, Martin Fowler](https://martinfowler.com/bliki/CQRS.html)
- [Azure Architecture Center: CQRS pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs)
- [PostgreSQL REFRESH MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-refreshmaterializedview.html)
