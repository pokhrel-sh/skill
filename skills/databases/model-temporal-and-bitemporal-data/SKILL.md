---
name: model-temporal-and-bitemporal-data
description: Model valid time and system time in SQL so past states can be queried and corrections keep their history. Use when asked what a price or contract was on a date, what the system believed when a report ran, when overlapping effective dates slip in, or when "range lower bound must be less than or equal to range upper bound" appears. Not for event logs as the source of truth; see implement-event-sourcing.
license: MIT
metadata:
  subcategory: modeling
  technologies: postgresql, sql
  stage: design
  level: senior
  environment: any
  tools: psql
  outputs: temporal schema, as-of queries, correction procedure
  related: implement-event-sourcing, handle-time-zones-and-calendars-correctly, model-hierarchies-in-sql, design-data-retention-and-archival
  version: '1.0'
  provenance: original
---

# Model temporal and bitemporal data

End state: overlapping periods are impossible by constraint, a correction never destroys what was previously believed, and an as-of query takes two parameters: when it was true, and when we knew.

## Decisions

- **Valid time only** (`valid_at`): when the fact holds in the world. Enough for price lists and assignments with no audit question about corrections.
- **System time only** (`recorded_at`): when the database held the row. Enough for undo and audit. SQL Server and MariaDB provide system-versioned tables natively; PostgreSQL does not.
- **Bitemporal**: both. Choose it only when someone must reproduce a past report after data was corrected, as in finance, insurance and payroll. Every write becomes a close-and-insert, so do not apply it to every table.

Use half-open ranges `[start, end)` everywhere. Closed ranges leave gaps or double-count at midnight.

## Workflow

1. **Declare the constraint.** PostgreSQL 18+ supports it directly; scalar columns in the key still need `btree_gist`:

   ```sql
   CREATE EXTENSION IF NOT EXISTS btree_gist;
   CREATE TABLE rates (
     contract_id bigint    NOT NULL,
     rate        numeric   NOT NULL,
     valid_at    daterange NOT NULL,
     recorded_at tstzrange NOT NULL DEFAULT tstzrange(clock_timestamp(), NULL),
     EXCLUDE USING gist (contract_id WITH =, valid_at WITH &&, recorded_at WITH &&)
   );
   ```

   For valid time alone on version 18, `PRIMARY KEY (contract_id, valid_at WITHOUT OVERLAPS)` is shorter and can be referenced by a `FOREIGN KEY (contract_id, PERIOD valid_at)`. On 17 and earlier the exclusion constraint is the only option.

2. **Correct by closing, never by updating the fact.** In one transaction: lock the contract row, capture one timestamp, use it as the upper bound of `recorded_at` on the current belief, and insert the corrected facts with the same value as their lower bound. Two separate clock reads leave an instant when nothing was believed. Splitting a period may need up to three inserts: before, corrected, after.
3. **Query as-of both axes.**

   ```sql
   SELECT rate FROM rates
   WHERE contract_id = $1
     AND valid_at    @> DATE '2026-03-15'
     AND recorded_at @> TIMESTAMPTZ '2026-04-01 00:00+00';
   ```

4. **Give applications a current view** filtered on `upper_inf(recorded_at)`, so ordinary code cannot forget the filter. Back it with a partial index on the same predicate.
5. **Store civil dates for business validity.** A contract effective 1 March begins at local midnight; converting it to `timestamptz` shifts the boundary for other zones.

## Pitfalls

- **`now()` is the transaction start time.** A long transaction that commits after a shorter one carries an earlier stamp, so closing a row recorded "later" raises the range-bound error above. Lock the entity first, then take `clock_timestamp()` after acquiring the lock.
- **Neither clock gives commit order.** A report running at T can miss a row stamped before T that commits just after. Reproducible reports should read as of T minus a safety lag, or store the snapshot's inputs.
- **An empty range contains nothing and overlaps nothing**, so it slips past the exclusion constraint. Add `CHECK (NOT isempty(valid_at))`.
- **Range types canonicalise dates**: `[2026-01-01,2026-01-31]` is displayed as `[2026-01-01,2026-02-01)`. Do not subtract a day in code to compensate.
- **Temporal foreign keys** in version 18 accept only `NO ACTION`; cascades must be written by hand.
- **Erasure requests reach history rows too.** Decide on redaction before you promise immutability.

## Verify

- Property test: apply random inserts and corrections from concurrent sessions, then assert that for any pair of dates the as-of query returns at most one row.
- Save a report's output, apply a correction, and rerun it with the original system time. The output matches byte for byte.
- Insert overlapping periods with equal end and start dates. Adjacent periods succeed, and a one-day overlap fails with SQLSTATE 23P01.

## References

- [PostgreSQL temporal constraints in CREATE TABLE](https://www.postgresql.org/docs/current/sql-createtable.html)
- [PostgreSQL range types and exclusion constraints](https://www.postgresql.org/docs/current/rangetypes.html)
- [SQL Server temporal tables](https://learn.microsoft.com/en-us/sql/relational-databases/tables/temporal-tables)
