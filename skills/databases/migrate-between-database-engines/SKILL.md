---
name: migrate-between-database-engines
description: Move a live application from one database engine to another, such as MySQL or Oracle to PostgreSQL, with change capture, comparison and a way back. Use when planning an engine switch with little downtime, when choosing between pgloader, AWS DMS and Debezium, when rows differ after a migration, or when inserts fail with duplicate keys right after cutover.
license: MIT
metadata:
  subcategory: operations
  technologies: mysql, postgresql, oracle, debezium, aws dms
  stage: migrate
  level: staff
  environment: any
  tools: pgloader, aws dms, debezium, sql client
  outputs: semantic difference list, migration pipeline, comparison report, cutover and rollback runbook
  related: choose-database-engine, capture-database-changes-with-debezium, plan-large-scale-migrations, plan-zero-downtime-platform-migration, handle-replication-lag-in-applications
  version: '1.0'
  provenance: original
---

# Migrate between database engines

End state: the application runs on the new engine, every difference in data has been explained, and until an agreed date the old engine could take over again without losing writes.

## Workflow

1. **List semantic differences before moving any row.** These cause more defects than the copy itself:

   | From MySQL to PostgreSQL | Consequence |
   |---|---|
   | Case-insensitive default collations | `WHERE email = 'A@x.com'` stops matching, and unique indexes allow both spellings |
   | `0000-00-00` dates | Rejected; map to NULL deliberately |
   | `TINYINT(1)`, unsigned integers | Choose boolean or smallint per column; `BIGINT UNSIGNED` may need `numeric` |
   | NUL characters in text | Fail with `invalid byte sequence for encoding "UTF8": 0x00` |
   | REPEATABLE READ default | READ COMMITTED on the target; review read-then-write code |
   | Result order without `ORDER BY` | No longer happens to follow the primary key |
   | A failed statement inside a transaction | Aborts the whole transaction until rollback |

   From Oracle, the empty string counts as NULL, `DATE` includes a time, and packages need rewriting.
2. **Make the application run on both engines** in CI, with the complete test suite, while production stays on the old one.
3. **Convert the schema by hand from a generated draft.** Load data first, then create secondary indexes and validate foreign keys.
4. **Start change capture before the snapshot**, load the snapshot, then apply changes until lag is close to zero.
5. **Shadow-read**: run a sample of production queries on both and compare results and latency. Fix plans on the target now, since index needs differ.
6. **Cut over**: stop writes, wait for lag zero, compare, **advance the sequences**, switch, and start reverse replication to the old engine.

   ```sql
   SELECT setval(pg_get_serial_sequence('orders', 'id'),
                 (SELECT max(id) FROM orders));
   ```

7. **Decommission** after a full business cycle including month end.

## Decisions

| Situation | Tool |
|---|---|
| Downtime of hours is acceptable, MySQL source | pgloader, in one pass |
| Minimal downtime on AWS | DMS full load plus CDC, with schema objects created separately |
| Kafka is already in place, or transformation is needed | Debezium with a sink |
| Same data, one service at a time | Dual write behind an interface, table by table |

## Pitfalls

- **AWS DMS creates only the essentials**: tables and primary keys, but not secondary indexes, defaults or foreign keys. In limited LOB mode it truncates values above the configured size with just a warning. Query for the longest value in every LOB column first.
- **Duplicate key errors just after cutover** mean that sequences were not advanced. Replication copies rows and not sequence positions.
- **Matching row counts prove little.** Compare checksums per primary key range, normalising timestamps, decimals and trailing spaces first.
- **Triggers on the target fire during the load** and duplicate audit rows or totals. Disable them for the replication role.
- **Time zones shift** when a `DATETIME` without zone becomes `timestamptz`. State the zone the old values were written in.
- **Dual writes from the application diverge** whenever one side fails. Prefer log-based capture for whole databases.

## Verify

- The comparison job reports zero unexplained differences for two consecutive runs with live traffic.
- Rehearse the cutover on a full copy at least twice, with timings for each step and a go/no-go threshold.
- Rehearse the way back: write on the new engine, and confirm that the row reaches the old one.
- Compare business totals per day between engines for the last closed month.

## Rollback

The fallback stays valid only while reverse replication is healthy, so monitor its lag like production. Once a feature relies on something only the new engine offers, declare the fallback closed explicitly.

## References

- [pgloader: MySQL to PostgreSQL](https://pgloader.readthedocs.io/en/latest/ref/mysql.html)
- [AWS DMS LOB support](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Tasks.LOBSupport.html)
- [Debezium MySQL connector](https://debezium.io/documentation/reference/stable/connectors/mysql.html)
