---
name: choose-database-engine
description: Select a database from access patterns, consistency needs, scale and operating cost, and test the shortlist with a falsifiable spike. Use when starting a service, when debating PostgreSQL versus MongoDB, DynamoDB, Cassandra or ClickHouse, when someone wants to add a second datastore, or when an engine choice needs an architecture decision record.
license: MIT
metadata:
  subcategory: modeling
  technologies: postgresql, mysql, dynamodb, mongodb, cassandra, clickhouse, redis
  stage: design
  level: senior
  environment: any
  tools: load generator, sql client
  outputs: access pattern table, shortlist, spike results, decision record
  related: compare-technical-approaches-with-decision-matrix, migrate-between-database-engines, shard-relational-databases, design-dynamodb-single-table, design-clickhouse-tables-and-ingestion
  version: '1.0'
  provenance: original
---

# Choose a database engine

End state: a written list of queries with rates and latency targets, one chosen engine, and the specific condition under which the decision should be reopened.

## Discover

Fill in one row per operation before naming any product:

```text
operation | reads/s | writes/s | p99 target | rows touched | must see own write? | must be atomic with?
```

The last column decides more than throughput does. Two entities that must change together should live in one engine that offers transactions across them.

Also record what the team already runs, who is on call, the backup tooling, and where the data must reside.

## Decisions

Start from a relational database, and leave only for a stated reason:

| Observed need | Candidate | What you give up |
|---|---|---|
| Ad hoc queries, constraints, under a few TB of hot data | PostgreSQL or MySQL | Write scaling beyond one primary without sharding |
| Known key lookups at any scale, near-zero operations | DynamoDB | New query shapes need new indexes and backfills |
| Aggregates read and written whole, evolving fields | MongoDB, or `jsonb` in PostgreSQL first | Cheap joins and declarative foreign keys |
| Sustained writes beyond one machine, multi-region active-active | Cassandra or ScyllaDB | Reads outside the partition key; read-modify-write |
| Scans and aggregates over billions of rows | ClickHouse or a warehouse | Row updates and point lookups |
| Relevance ranking, fuzzy text | Elasticsearch or OpenSearch, as a derived copy | Being the source of truth |
| One process, one host, embedded | SQLite | Several writer hosts |

## Workflow

1. Eliminate candidates on hard constraints first: residency, licence terms, managed availability in your cloud, required isolation level.
2. Estimate size for three years: rows, bytes per row **with indexes**, and growth. Compare against a single large managed instance before assuming that you need distribution.
3. Count the engines. Each additional store adds a backup regime, an upgrade cycle, a sync pipeline and a failure mode. Require a measured shortfall in the existing engine before adding one.
4. Spike the two riskiest rows of the table, not the easiest. Use production-shaped skew, a data set larger than memory, and background writes.
5. During the spike, kill a node, restore a backup, and add an index to a large table. These differ between engines far more than median latency does.
6. Write the decision record with the exit criterion, such as "revisit when sustained writes pass 60 percent of what the largest instance handled in the spike".

## Pitfalls

- **Consistency labels are not comparable between vendors.** "Serializable" is snapshot isolation in Oracle, DynamoDB reads are eventually consistent unless requested otherwise, and defaults differ per driver. Compare anomalies, not names.
- **Benchmarks on uniform keys** hide the hot-partition limit that decides DynamoDB and Cassandra designs.
- **Wire-compatible is not behaviour-compatible.** Services advertising the PostgreSQL or MongoDB protocol omit features. Run your real migrations and test suite against them.
- **"Schemaless" moves the schema into every reader.** Budget for versioned documents and validation.
- **Licences change.** Several popular engines have moved between open-source and source-available terms. Check the licence of the exact version you deploy.

## Verify

- Each row of the pattern table maps to a named key or index in the chosen engine, with none left as "scan".
- Spike p99 meets target at twice the forecast peak, with a replica down.
- Someone outside the team can reproduce the spike from the record.

## References

- [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html)
- [Appropriate uses for SQLite](https://www.sqlite.org/whentouse.html)
- [Jepsen consistency models](https://jepsen.io/consistency)
