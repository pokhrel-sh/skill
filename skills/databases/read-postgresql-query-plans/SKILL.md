---
name: read-postgresql-query-plans
description: Interpret EXPLAIN ANALYZE output in PostgreSQL and find the node that actually causes the time. Use when a query is slow and you have a plan, when estimated and actual rows differ widely, when a nested loop runs thousands of times, when a prepared statement is slow only in the application, or when a sort spills to disk. Not for finding which query to look at; see diagnose-slow-database-in-production.
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql
  stage: debug
  level: mid
  environment: any
  tools: psql, auto_explain
  outputs: annotated plan, root cause, fix with before and after timings
  related: design-postgresql-indexes, diagnose-slow-database-in-production, tune-postgresql-autovacuum-and-bloat, optimize-django-orm-queries
  version: '1.0'
  provenance: original
---

# Read PostgreSQL query plans

End state: one node identified as the cause, an explanation of why the planner chose it, and a changed plan with timings from the same parameters.

## Workflow

1. **Collect the right plan.** Use the slow parameter values, not convenient ones. `EXPLAIN ANALYZE` executes the statement, so wrap writes in a transaction that you roll back.

   ```sql
   SET track_io_timing = on;
   EXPLAIN (ANALYZE, BUFFERS, SETTINGS) SELECT ...;
   ```

   PostgreSQL 18 turns `BUFFERS` on by default with `ANALYZE`; earlier versions need it spelled out.
2. **Compute each node's own time.** `actual time` and `rows` are averages per loop, so multiply by `loops`, then subtract the children. A node showing `0.02 ms` with `loops=250000` costs five seconds. Before version 18, fractional row averages were rounded, so `rows=0` can mean many rows in total.
3. **Find the lowest node where estimated and actual rows diverge by 10x or more.** Everything above it was planned on bad input. Fix the estimate before touching the join method.
4. **Match the symptom to a cause:**

   | In the plan | Usual cause | Next step |
   |---|---|---|
   | Large `Rows Removed by Filter` | Index misses a predicate | Extend the index; the figure is also per loop |
   | `Sort Method: external merge Disk` | `work_mem` too small, or sorting too many rows | Index that supplies the order, then a per-session `work_mem` |
   | `Heap Fetches` near the row count on an index-only scan | Stale visibility map | Vacuum the table |
   | `Batches` above 1 on a Hash node | Hash spilled | Better estimate, then memory |
   | Estimate of 1 on correlated columns | Independence assumption | `CREATE STATISTICS ... (dependencies, mcv)`, then `ANALYZE` |
   | High `shared read`, low CPU | Cold data | Run twice and compare before blaming the plan |

5. **Change one thing** and re-run with identical parameters and a warm cache.

## Fast in psql, slow in the application

- A named prepared statement may switch to a **generic plan** after five executions if its estimated cost looks no worse. Reproduce it with `SET plan_cache_mode = force_generic_plan` followed by `PREPARE` and `EXECUTE`, or `EXPLAIN (GENERIC_PLAN)` on version 16+. For skewed columns, set `plan_cache_mode = force_custom_plan` on that role.
- Capture the plan where it happens: load `auto_explain` with `log_min_duration`, `log_analyze` and `log_buffers`. Set `auto_explain.sample_rate` below 1 on busy systems, since instrumentation adds overhead to every sampled statement.
- Compare settings. A different `search_path`, `work_mem` or role-level row security policy changes the plan.

## Pitfalls

- **A LIMIT makes estimates look wrong.** The node below stopped early, so a low actual count is expected. The real risk is the reverse: the planner walks an ordered index hoping to find matches soon, and they sit at the far end.
- **`cost` is not time**, and the most expensive-looking node often is not the slowest.
- **Parallel nodes count workers as loops**, so per-loop time is close to wall time there. Do not multiply it as you would for a nested loop.
- **`enable_nestloop = off` is a diagnostic, not a fix.** Use it to learn what the alternative costs.
- **`work_mem` applies per sort or hash node, per worker**, and hash nodes may use double by default (`hash_mem_multiplier` is 2 since version 15). A global increase can exhaust memory under concurrency.
- **JIT time appears at the bottom.** It can dominate short queries with inflated costs. JIT is off by default from version 19.

## Verify

- Before and after plans use the same literals, row counts and cache state, and the total improves by more than run-to-run noise.
- Test the fix with a common value and a rare one from `pg_stats.most_common_vals`.
- `mean_exec_time` in `pg_stat_statements` falls after deployment.

## References

- [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
- [Extended statistics](https://www.postgresql.org/docs/current/planner-stats.html#PLANNER-STATS-EXTENDED)
- [auto_explain](https://www.postgresql.org/docs/current/auto-explain.html)
