---
name: write-advanced-sql-window-queries
description: Write correct and fast window-function SQL for running totals, top-N per group, sessions, gaps and islands, deduplication and period comparison. Use when a running total jumps on tied dates, last_value returns the current row, a self-join over time is slow, or "window functions are not allowed in WHERE" appears. Not for reading query plans in general.
license: MIT
metadata:
  subcategory: scripting
  technologies: sql, postgresql, sqlite, duckdb, snowflake, bigquery
  stage: implement
  level: mid
  environment: any
  tools: psql, sqlite3, duckdb
  outputs: window query, supporting index, edge-case test data
  related: read-postgresql-query-plans, design-postgresql-indexes, model-hierarchies-in-sql, structure-dbt-projects
  version: '1.0'
  provenance: original
---

# Write advanced SQL window queries

End state: the frame is stated explicitly, ties and missing days have defined results, and the plan reads the data once.

## Decisions

The default frame causes most wrong answers. With `ORDER BY` and no frame clause, the standard uses `RANGE UNBOUNDED PRECEDING`, which includes all **peers** of the current row. For dates 1, 2, 2, 3 with values 10, 20, 30, 40:

| Expression | Result per row |
|---|---|
| `SUM(v) OVER (ORDER BY d)` | 10, 60, 60, 100 |
| `SUM(v) OVER (ORDER BY d ROWS UNBOUNDED PRECEDING)` | 10, 30, 60, 100 |
| `LAST_VALUE(v) OVER (ORDER BY d)` | 10, 30, 30, 40 |

- `ROWS` counts rows, `RANGE` measures the ordering value, `GROUPS` counts distinct ordering values.
- For "last 7 days" use `RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW`. `ROWS 6 PRECEDING` is wrong as soon as one day has no row.
- `ROW_NUMBER` picks exactly one row, `RANK` keeps ties. Top-N with ties needs the second.

## Workflow

1. **Aggregate to the final grain first**, then apply windows. Window functions run after `WHERE`, `GROUP BY` and `HAVING`, and before `DISTINCT`, `ORDER BY` and `LIMIT`. To filter on one, wrap the query, or use `QUALIFY` where it exists (Snowflake, BigQuery, DuckDB; not PostgreSQL, MySQL or SQLite).
2. **Make the order total.** Add a unique column as the last sort key. Without it, `ROW_NUMBER` may keep a different duplicate on every run.
3. **Sessions**: flag each start, then take a running sum of the flags.

   ```sql
   WITH marked AS (
     SELECT user_id, ts,
            CASE WHEN ts - LAG(ts) OVER w <= INTERVAL '30 minutes' THEN 0 ELSE 1 END AS is_start
     FROM events
     WINDOW w AS (PARTITION BY user_id ORDER BY ts, event_id)
   ), numbered AS (
     SELECT *, SUM(is_start) OVER (PARTITION BY user_id ORDER BY ts
                                   ROWS UNBOUNDED PRECEDING) AS session_no
     FROM marked
   )
   SELECT user_id, session_no, MIN(ts) AS started, MAX(ts) AS ended, COUNT(*) AS events
   FROM numbered
   GROUP BY user_id, session_no;
   ```

   The first row of each user has a `NULL` lag. The `CASE` is written so that `NULL` falls to `ELSE 1`; the reversed condition `> 30 minutes THEN 1 ELSE 0` breaks there.
4. **Islands of consecutive days**: `d - ROW_NUMBER() OVER (PARTITION BY id ORDER BY d) * INTERVAL '1 day'` is constant within a run. Deduplicate the days first, or use `DENSE_RANK`.
5. **Running distinct count**: most engines reject `COUNT(DISTINCT x) OVER (ORDER BY …)`. Mark the first appearance with `ROW_NUMBER() OVER (PARTITION BY x ORDER BY ts) = 1` and sum the marks.
6. **Fill gaps** with `LAST_VALUE(v) IGNORE NULLS OVER (…)`. PostgreSQL supports `IGNORE NULLS` only from version 19. Earlier, use `COUNT(v) OVER (ORDER BY ts)` as a group number and take `MAX(v)` within it.
7. **Index for the sort.** An index on `(partition columns, order columns)` lets the planner skip it. Several windows sharing one definition share one sort, so name them with `WINDOW`.

## Pitfalls

- **Filtering before `LAG`** changes the neighbour. `WHERE month = '2026-03'` in the same query makes the first March row's previous value `NULL`. Compute over a wider range and filter outside.
- **Filters outside a subquery are pushed inside only for `PARTITION BY` columns.** `WHERE customer_id = 5` around a window partitioned by region still computes every region.
- **`ORDER BY … DESC` puts `NULL` first** in PostgreSQL, so "latest row" can be the one without a date. Write `DESC NULLS LAST`.
- **Top-N per group with few groups and many rows** is faster as a `LATERAL` join with `LIMIT n` on that same index. PostgreSQL 15 and later stop early for `ROW_NUMBER() <= n`, but still visit each partition's start through the whole index.
- **Percentiles** are ordered-set aggregates in PostgreSQL, not window functions. Compute them per group and join back.

## Verify

- Test on hand-made rows that include a tie on the order key, a single-row partition, a `NULL` order value and a missing day. Write the expected result by hand.
- The final running total of each partition equals a plain `GROUP BY` sum.
- Run the query twice after `VACUUM FULL` on a copy, or with a shuffled load order. Different output means the ordering is not total.
- In the plan, count the `Sort` nodes above large inputs, and look for external merges to disk.

## References

- [PostgreSQL window function calls](https://www.postgresql.org/docs/current/sql-expressions.html#SYNTAX-WINDOW-FUNCTIONS)
- [PostgreSQL window functions](https://www.postgresql.org/docs/current/functions-window.html)
- [SQLite window functions](https://www.sqlite.org/windowfunctions.html)
- [DuckDB QUALIFY](https://duckdb.org/docs/stable/sql/query_syntax/qualify)
