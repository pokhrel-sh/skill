---
name: design-dynamodb-single-table
description: Model DynamoDB keys and indexes from access patterns, decide whether one table is justified, and avoid hot partitions. Use when designing a DynamoDB table, when ProvisionedThroughputExceededException or throttling occurs far below table capacity, when code relies on Scan or FilterExpression, or when a new query does not fit the existing keys.
license: MIT
metadata:
  subcategory: nosql
  technologies: dynamodb, aws
  stage: design
  level: senior
  environment: aws
  tools: aws cli, nosql workbench
  outputs: access pattern matrix, key design, gsi definitions, load test
  related: choose-database-engine, model-cassandra-partitions, implement-idempotency-keys, implement-cursor-pagination
  version: '1.0'
  provenance: original
---

# Design DynamoDB tables from access patterns

End state: each access pattern maps to a single `Query` or `GetItem`, no key exceeds a partition's throughput at peak, and the plan for adding a pattern later is written down.

## Decisions: one table or several

Put entities together when they are **fetched together** in one Query, such as a customer with recent orders. If they are never read together, separate tables are easier to operate: they have their own capacity, streams, backups, TTL settings and export. "Everything in one table" is a means of saving round trips, not a goal in itself.

## Workflow

1. List each pattern with its peak rate, item size and consistency need. Include the writes and the background jobs.
2. Choose a partition key with high cardinality and even traffic, and a sort key that supports the ranges:

   ```text
   PK             SK                       entity
   CUST#42        PROFILE                  customer
   CUST#42        ORDER#2026-05-14#9f3     order    -> Query begins_with "ORDER#", newest first
   ORDER#9f3      LINE#001                 order line
   ```

3. **Check the per-partition ceiling: 3,000 read units and 1,000 write units per second**, whatever the table's capacity or mode. Units are 4 KB per strongly consistent read and 1 KB per write, so a 10 KB item written 100 times a second already fills a partition.
4. For a hotter key, add a suffix `#0..N-1` and fan out the reads, or cache.
5. Add global secondary indexes for the remaining patterns. Since late 2025, a GSI key may combine up to four attributes for the partition and four for the sort part, which removes most concatenated index keys. All partition attributes need equality, and sort attributes are matched left to right. Base tables still need a single attribute each.
6. Project only what the query returns. Use sparse indexes: items that lack the key attribute are not indexed.
7. Enforce invariants with `ConditionExpression`. `TransactWriteItems` handles up to 100 items at twice the write cost.

## Pitfalls

- **An under-provisioned GSI throttles writes to the base table.** Replication back-pressure is the usual reason for write throttling on a table with spare capacity. A GSI on `status` funnels all writes to a few partitions.
- **`FilterExpression` runs after the read.** You are billed for everything scanned, and a page may contain zero items with a `LastEvaluatedKey`. Loop until the key is absent, not until a page is empty.
- **GSIs are always eventually consistent**, even with `ConsistentRead`, which returns an error.
- **`BatchWriteItem` succeeds partially.** Retry `UnprocessedItems` with backoff.
- **TTL deletion is lazy** and can take days. Filter out expired items in queries.
- **A local secondary index caps an item collection at 10 GB** and cannot be removed later. Prefer a GSI.
- **Unique constraints on non-key attributes** need a second marker item, such as `EMAIL#a@b.c`, written in the same transaction.
- **Monotonic partition keys** such as today's date send all current writes to one partition.
- **400 KB is the item limit**, attribute names included. Appending to a list inside an item hits it eventually.

## Verify

- Fill in the matrix: pattern, table or index, key condition, items read, units consumed. No row says Scan.
- Load test with the real skew, and enable CloudWatch Contributor Insights to see the most accessed and throttled keys.
- Request `ReturnConsumedCapacity=INDEXES` in integration tests and assert upper bounds.

## Rollback

Adding or dropping a GSI is online. Changing the base keys means a new table: export or stream-copy into it, dual write, compare, and switch reads behind a flag.

## References

- [Partition key design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html)
- [Multi-attribute keys in GSIs](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.DesignPattern.MultiAttributeKeys.html)
- [Data modeling foundations](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/data-modeling-foundations.html)
