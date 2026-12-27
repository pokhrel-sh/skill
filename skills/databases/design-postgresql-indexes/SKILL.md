---
name: design-postgresql-indexes
description: Design the smallest set of PostgreSQL indexes that serves a workload, including multicolumn order, partial, covering, expression, GIN and BRIN choices. Use when a query does a sequential scan, when an index exists but is not used, when writes slow down from too many indexes, when an INVALID index is left behind, or when "index row size exceeds btree version 4 maximum 2704" appears.
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql
  stage: optimize
  level: mid
  environment: any
  tools: psql, pg_stat_statements
  outputs: index ddl, removal list, before and after plans
  related: read-postgresql-query-plans, query-and-index-postgresql-jsonb, tune-postgresql-autovacuum-and-bloat, tune-pgvector-indexes, design-postgresql-online-schema-migrations
  version: '1.0'
  provenance: original
---

# Design PostgreSQL indexes

End state: each index names the query it serves, unused ones are gone, and write cost has been measured rather than assumed.

## Discover

- Rank statements by total time in `pg_stat_statements`. Index for the top of that list, not for the query someone complained about last.
- List index usage from `pg_stat_user_indexes`: `idx_scan`, size and, from version 16, `last_idx_scan`. **Check every replica**: usage counters are per server, so an index unused on the primary may carry the reporting replica.

## Workflow

1. **Order the columns**: equality predicates first, then the sort column, then range predicates. For `WHERE tenant_id = ? AND status = ? ORDER BY created_at DESC LIMIT 20`, use `(tenant_id, status, created_at)`. A btree scans backward, so `DESC` only matters for mixed directions.
2. **Shrink it with a predicate** when queries always filter on a constant:

   ```sql
   CREATE INDEX CONCURRENTLY jobs_ready_idx
     ON jobs (run_at) INCLUDE (queue)
     WHERE state = 'ready';
   ```

   The query must contain a condition that provably implies the predicate. A bind parameter `state = $1` does not, under a generic plan.
3. **Match the expression exactly.** `lower(email) = ?` needs an index on `lower(email)`. A cast introduced by the driver, such as a `numeric` parameter against a `bigint` column, disables the index without any warning.
4. **Pick the access method**: btree by default; GIN for `jsonb`, arrays, full text and `pg_trgm` substring search; GiST for ranges and nearest-neighbour; BRIN for very large append-only tables where `pg_stats.correlation` is close to 1 or -1.
5. **Build online** with `CONCURRENTLY`, outside a transaction. It waits for every older transaction that could see the table, so one idle-in-transaction session stalls it indefinitely.
6. **Remove**: exact duplicates, prefixes of a longer index, then indexes with no scans across a full business cycle. Never remove one that enforces uniqueness or supports a foreign key's parent delete.

## Decisions

- **One composite or two single-column indexes?** Composite for a hot query. Separate ones combined by a BitmapAnd suit ad hoc filters, but cannot supply sort order.
- **Do I need the leading column?** PostgreSQL 18 can skip-scan a btree when it is missing from the query, which pays off only when that column has few distinct values. Earlier versions scan the whole index.
- **INCLUDE or key column?** INCLUDE when the column is only returned. It cannot help filtering or ordering, and it turns off btree deduplication for that index.

## Pitfalls

- **Indexing a frequently updated column disables HOT updates** for those writes, so every index on the table gets a new entry. This is the hidden cost of an index on `updated_at`. BRIN indexes are exempt from version 16.
- **A failed concurrent build leaves an `INVALID` index** that queries ignore and writes still maintain. Find it with `SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid`, drop it, and retry. `IF NOT EXISTS` would report success because the name exists.
- **`LIKE 'abc%'` needs `text_pattern_ops`** unless the column uses the C collation.
- **Long text values overflow btree.** Index a hash of the value for equality lookups, and recheck the original.
- **Referencing columns are not indexed automatically.** Deleting a parent then scans the child table once per deleted row.
- **A sequential scan is right** when a large share of rows match. Test with realistic volume, not 200 development rows.

## Verify

- The target plan shows the new index with few rows removed by filter, using production-like statistics.
- Compare the HOT ratio (`n_tup_hot_upd / n_tup_upd`) and write latency one week either side of the change.
- Test a removal on a restored copy first. Keep the `CREATE INDEX CONCURRENTLY` statement ready, since the rebuild is the rollback.

## References

- [Multicolumn indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html)
- [Building indexes concurrently](https://www.postgresql.org/docs/current/sql-createindex.html#SQL-CREATEINDEX-CONCURRENTLY)
- [Heap-only tuples](https://www.postgresql.org/docs/current/storage-hot.html)
