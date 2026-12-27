---
name: model-state-machines-explicitly
description: Replace scattered status flags with an explicit transition table enforced in code and in the database, including concurrent and duplicate events. Use when records reach impossible states such as shipped but unpaid, when several booleans describe one lifecycle, when status is updated from many places, or when retries repeat side effects. Not for encoding data shapes in types; see make-illegal-states-unrepresentable.
license: MIT
metadata:
  subcategory: design
  technologies: any, sql
  stage: design
  level: mid
  environment: any
  tools: sql client
  outputs: transition table, guarded update, transition history, transition tests
  related: make-illegal-states-unrepresentable, test-with-model-based-state-machines, orchestrate-workflows-with-temporal, design-idempotent-distributed-operations, recover-corrupted-application-state
  version: '1.0'
  provenance: original
---

# Model state machines explicitly

End state: one table lists every allowed transition, one function performs them atomically, and an event arriving in the wrong state has a defined result.

## Discover

- Query the combinations that really exist: `SELECT is_paid, is_shipped, is_cancelled, count(*) FROM orders GROUP BY 1, 2, 3`. Rows with "impossible" combinations are either bugs to repair or states nobody wrote down.
- Find every writer: `git grep -nE "status[[:space:]]*=|SET status"`, plus admin scripts, migrations and other services sharing the table.

## Workflow

1. **List states as nouns that say what is being waited for**, such as `awaiting_payment`. Then list events. Fill the full grid, state by event: transition, ignore, or reject. Blank cells are where the bugs are.
2. **Separate orthogonal lifecycles.** Payment and fulfilment progress independently; one enum for both creates every product state. Use two columns and state the rules between them.
3. **Write the table as data**, so code, tests and diagrams share it:

   ```python
   TRANSITIONS = {
       ("awaiting_payment", "payment_captured"): "paid",
       ("awaiting_payment", "cancel"): "cancelled",
       ("paid", "ship"): "shipped",
       ("paid", "cancel"): "refund_pending",
       ("refund_pending", "refund_settled"): "cancelled",
   }
   ```

4. **Guard the write with the expected state.** This is atomic under the default isolation level and needs no explicit lock:

   ```sql
   UPDATE orders SET status = 'shipped', shipped_at = now()
   WHERE id = 42 AND status = 'paid';
   ```

   Zero affected rows means another transition won. Reread, then treat it as already done or as a conflict. Never retry blindly.
5. **Record history in the same transaction**: from, to, event id, actor, time. A unique key on the event id makes redelivery harmless.
6. **Run side effects after commit, from the recorded transition**, through an outbox or job. Sending the email before commit sends it for transitions that roll back.
7. **Backfill** old flags to the new column, compare for one release, then drop the flags.

## Decisions

- Two to five states in one service: a table and a guarded update suffice.
- Nested or parallel states, mostly in a UI: a statechart library earns its weight.
- Timers, days-long waits and calls to several services: use a workflow engine; keep the entity status as a projection.
- External system owns the truth (payment provider): store its raw status beside yours and map it, with an explicit bucket for unknown values.

## Pitfalls

- **Out-of-order webhooks.** `refunded` can arrive before `captured`. Compare provider timestamps or sequence, or fetch the current object, instead of rejecting.
- **In-flight states without a timeout.** `processing` is entered by a worker that then dies. Every transient state needs a deadline and a sweeper with a defined exit.
- **Read, check in memory, then save.** Two requests both see `paid`; both ship. The check must be in the `WHERE` clause or under a version column.
- **PostgreSQL enum values cannot be removed** without recreating the type. Text plus a `CHECK` constraint is easier to evolve.
- **A generic `error` state** loses where to resume. Store the failed step and keep the last good state.

## Verify

- Generate tests from the grid: every pair absent from the table must be refused and leave the row unchanged.
- Fire the same transition from 20 concurrent clients; exactly one row is affected and one history entry exists.
- In production, alert on rows sitting in a transient state past the deadline.
- Rebuilding current state from the history equals the stored column for a sample of rows.

## References

- [PostgreSQL: Read Committed and UPDATE rechecks](https://www.postgresql.org/docs/current/transaction-iso.html#XACT-READ-COMMITTED)
- [W3C SCXML statechart specification](https://www.w3.org/TR/scxml/)
- [PostgreSQL enumerated types](https://www.postgresql.org/docs/current/datatype-enum.html)
