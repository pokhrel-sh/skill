---
name: evolve-dataset-schemas
description: Change columns, types and event schemas without breaking downstream readers, using registry compatibility modes, table-format evolution rules and expand-contract rollouts. Use when a renamed column broke dashboards, when Schema Registry returns 409 incompatible, when a type change fails on a Delta or Iceberg table, or when producers and consumers must be upgraded in the right order.
license: MIT
metadata:
  subcategory: storage
  technologies: avro, iceberg, delta lake, kafka, dbt
  stage: migrate
  level: senior
  environment: data platform
  tools: schema registry api, sql client
  outputs: change classification, rollout order, compatibility check in CI, deprecation notice
  related: choose-data-serialization-formats, evolve-protobuf-schemas-safely, define-data-contracts-between-teams, build-lakehouse-with-iceberg-or-delta, track-data-lineage
  version: '1.0'
  provenance: original
---

# Evolve dataset schemas

End state: every change is classified before it ships, a machine rejects incompatible ones, and removals happen only when nobody reads the old field.

## Workflow

1. **Classify the change:**

   | Change | Treat as |
   |---|---|
   | Add an optional field | Safe |
   | Widen a numeric type | Safe in the table, check readers with fixed types |
   | Rename | Remove plus add. Always breaking |
   | Tighten to NOT NULL | Breaking for writers |
   | Same name, new unit, currency or meaning | Breaking, and no tool detects it. Use a new name |

2. **Find the readers** from lineage and query logs, not from memory.
3. **Expand**: add the new field, write both, and fill history.
4. **Migrate readers** one at a time, with a date for removal.
5. **Contract** after the query log shows no reads for a full business cycle.

## Registry modes decide deployment order

| Mode | Guarantee | Upgrade first |
|---|---|---|
| `BACKWARD` (default) | New schema reads the *previous* version's data | Consumers |
| `FORWARD` | Previous schema reads new data | Producers |
| `FULL` | Both | Any order |

Each mode compares with the last version only. If consumers replay a topic from the start, or records live for years, set the `_TRANSITIVE` variant. Test in CI before registering:

```bash
curl -s -X POST -H "Content-Type: application/vnd.schemaregistry.v1+json" \
  --data @candidate.json \
  "$REGISTRY/compatibility/subjects/orders-value/versions?verbose=true"
```

Then set `auto.register.schemas=false` in production producers. It is on by default, which lets any deployment publish a new schema.

## Table formats

- **Iceberg** tracks columns by ID, so rename, drop and re-add are safe and only change metadata. Allowed promotions include `int` to `long`, `float` to `double` and wider decimal precision. Changing decimal *scale* is not among them. Default values for added columns need format v3.
- **Delta** needs `delta.columnMapping.mode = 'name'` for rename and drop. Turning it on upgrades the protocol, cannot be undone, and excludes older readers. Type changes need `delta.enableTypeWidening`, fully supported from 4.0.
- **Plain Parquet folders** match by name. Dropping a column and later reusing its name brings the old values back.

## Pitfalls

- **Avro union order matters.** A field with `"default": null` must list `"null"` first in the union, otherwise the schema is rejected or the default is invalid.
- **An added enum symbol breaks old readers** unless the reader's enum declares a default.
- **Automatic schema merging makes typos permanent.** `mergeSchema` turns `custmer_id` into a new column that is NULL everywhere else. Allow it in raw, not in published tables.
- **`SELECT *` in views** freezes the column list at creation in many engines, or shifts positions in `INSERT ... SELECT *`. Name the columns.
- **Dual writing without comparison** lets the two fields diverge for months. Add a test that they agree.

## Verify

- Decode a stored sample from every registered version with the new reader schema.
- In staging run the old consumer on new data and the new consumer on old data.
- Row count and checksum of untouched columns are the same before and after a table change.
- Rehearse the way back: a dropped column can be recovered from a snapshot within the retention period.

## References

- [Schema evolution and compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)
- [Iceberg evolution](https://iceberg.apache.org/docs/latest/evolution/)
- [Delta column mapping](https://docs.delta.io/delta-column-mapping/)
- [Delta type widening](https://docs.delta.io/delta-type-widening/)
