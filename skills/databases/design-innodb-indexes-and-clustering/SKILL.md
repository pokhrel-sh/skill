---
name: design-innodb-indexes-and-clustering
description: Choose clustered keys and secondary indexes for MySQL InnoDB tables based on how rows are physically stored. Use when inserts on a UUID key degrade, when EXPLAIN shows "Using filesort", "Using temporary" or a full scan despite an index, when secondary indexes are huge, or when a join on two varchar columns ignores its index.
license: MIT
metadata:
  subcategory: relational
  technologies: mysql, innodb
  stage: optimize
  level: mid
  environment: any
  tools: mysql client, sys schema
  outputs: key and index ddl, redundant index list, plan comparison
  related: choose-primary-keys-and-identifiers, run-mysql-online-schema-changes, diagnose-database-deadlocks, design-postgresql-indexes
  version: '1.0'
  provenance: original
---

# Design InnoDB indexes and clustering

End state: rows are clustered in the order the main range query reads them, each secondary index covers a named query, and redundant ones are removed after an invisible trial.

## Two facts that drive everything

- **The table is the primary key's B-tree.** Rows are stored in key order, so a primary key range scan is sequential and a random key scatters inserts across 16 KB pages.
- **Every secondary index entry contains the whole primary key.** A `CHAR(36)` UUID key in utf8mb4 adds 36 bytes to each entry of every index, and a secondary lookup is two tree descents unless the index covers the query.

## Workflow

1. **Choose the clustering key.** Default to `BIGINT UNSIGNED AUTO_INCREMENT`. For data always read by owner, `PRIMARY KEY (user_id, id)` with a separate `KEY (id)` stores each user's rows together, and a "latest N for this user" query reads a few adjacent pages. Accept more page splits in return.
2. **Never omit the key.** Without a primary key or a NOT NULL unique key, InnoDB uses a hidden 6-byte row ID that you cannot query, and row-based replication may scan the table for each changed row. Set `sql_require_primary_key = ON`.
3. **Design secondary indexes** as equality columns, then the sort column. Do not append the primary key for covering purposes; it is already there.
4. **Read the plan** with `EXPLAIN ANALYZE` (8.0.18+). `Using index` means covering, `Using index condition` means filtering in the engine before the row fetch, and `Using filesort` with `LIMIT` on many rows deserves an index in that order.
5. **Trial removals.** List candidates from `sys.schema_redundant_indexes` and `sys.schema_unused_indexes`, whose counters reset at restart. Then hide an index before dropping it:

   ```sql
   ALTER TABLE orders ALTER INDEX idx_status INVISIBLE;
   ```

   Reverting is instant, unlike rebuilding a dropped index.

## Decisions

| Situation | Choice |
|---|---|
| Low-cardinality flag, queue-style polling | Composite `(status, id)`, not the flag alone |
| Long URLs or text looked up by equality | Generated hash column with an index; compare the full value too |
| `WHERE` on an expression | Functional index (8.0.13+): `KEY ((LOWER(email)))`, and the query must use the identical expression |
| Mixed `ASC` and `DESC` ordering | Descending index columns, honoured from 8.0 |

## Pitfalls

- **Collation or charset mismatch kills join indexes.** Joining a `utf8mb3` column to a `utf8mb4` one, or two different collations, converts one side per row. Run `SHOW WARNINGS` after `EXPLAIN` and look for `convert(` in the rewritten query.
- **String column compared to a number**: `WHERE phone = 5551234` casts every row and ignores the index. The reverse direction is fine.
- **A range predicate ends index use for later columns.** In `(a, b, c)` with `a = 1 AND b > 5 AND c = 2`, `c` is only a pushed-down filter.
- **Prefix indexes such as `KEY (title(50))`** cannot cover or provide ordering.
- **MySQL has no partial indexes.** A functional index over a CASE that yields NULL still stores an entry for every row.
- **Locking follows the index.** An `UPDATE` with no usable index locks every row it scans under REPEATABLE READ, so a missing index becomes a concurrency problem.
- **Estimates come from 20 sampled pages.** On skewed tables, raise `STATS_SAMPLE_PAGES` for that table or create a histogram with `ANALYZE TABLE ... UPDATE HISTOGRAM`.
- **MySQL 8.4 changed defaults**: the adaptive hash index and change buffering are off, so secondary index write cost can differ from 8.0 after an upgrade.

## Verify

- Compare `rows` examined with rows returned in `sys.statement_analysis` before and after.
- Check index sizes in `mysql.innodb_index_stats` (`stat_name = 'size'`, in pages).
- Run the workload for a full weekly cycle with the index invisible before dropping it.

## References

- [Clustered and secondary indexes](https://dev.mysql.com/doc/refman/8.4/en/innodb-index-types.html)
- [Invisible indexes](https://dev.mysql.com/doc/refman/8.4/en/invisible-indexes.html)
- [EXPLAIN output format](https://dev.mysql.com/doc/refman/8.4/en/explain-output.html)
