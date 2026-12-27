---
name: design-mongodb-documents-and-indexes
description: Decide what to embed or reference in MongoDB, order compound indexes, and confirm the plan with explain. Use when documents grow toward 16 MB, when explain shows COLLSCAN or an in-memory SORT, when "cannot index parallel arrays" appears, when $lookup is slow, or when a collection needs schema rules after the fact.
license: MIT
metadata:
  subcategory: nosql
  technologies: mongodb
  stage: design
  level: mid
  environment: any
  tools: mongosh
  outputs: document shapes, index list, validator, explain evidence
  related: choose-database-engine, query-and-index-postgresql-jsonb, normalize-relational-schemas, implement-cursor-pagination
  version: '1.0'
  provenance: original
---

# Design MongoDB documents and indexes

End state: no document grows without limit, the main queries examine about as many documents as they return, and invalid shapes are refused at write time.

## Decisions

| Relationship | Model |
|---|---|
| Few children, always read with the parent | Embed |
| Children without a natural upper bound (events, comments, followers) | Own collection with a parent ID |
| Many children, only the newest shown | Subset: embed the last 10, keep the rest separately |
| Small, high-rate readings | Time series collection |
| Many-to-many | Array of IDs on the side with fewer |

Embedding also defines the atomicity boundary: a single-document update is atomic, whereas spanning documents needs a transaction on a replica set or sharded cluster.

## Workflow

1. **Measure document growth**: `$bsonSize` in an aggregation gives average and maximum. An array over a few hundred entries is a warning well before the 16 MB limit, because each update rewrites the document in the storage engine and the whole of it occupies cache.
2. **Order compound index keys Equality, Sort, Range.** For `{status, createdAt range}` sorted by `priority`: `{status: 1, priority: 1, createdAt: 1}`. With range before sort, MongoDB has to sort in memory (100 MB per stage, then it spills to disk).
3. **Read the plan:**

   ```javascript
   db.orders.find({ status: "open", createdAt: { $gt: since } })
     .sort({ priority: 1 }).limit(50)
     .explain("executionStats")
   ```

   Compare `totalKeysExamined` and `totalDocsExamined` with `nReturned`. Ratios near 1 are good. A `SORT` stage means that the index did not supply the order.
4. **Find unused indexes** with `db.orders.aggregate([{ $indexStats: {} }])` on every member, since counters are per node and reset at restart. Hide one with `db.orders.hideIndex(name)` before dropping it.
5. **Add a validator** in `warn` mode, fix the reported writers, then change to `error`:

   ```javascript
   db.runCommand({
     collMod: "orders",
     validator: { $jsonSchema: { required: ["status", "createdAt"],
       properties: { createdAt: { bsonType: "date" } } } },
     validationLevel: "moderate", validationAction: "warn"
   })
   ```

6. **Version the shape** with a `schemaVersion` field so that readers can upgrade old documents lazily.

## Pitfalls

- **A compound index allows only one array field per document**: "cannot index parallel arrays". Remodel as an array of subdocuments.
- **Conditions on array elements match separately.** `{"items.sku": "a", "items.qty": 5}` matches documents where different elements satisfy each condition. Use `$elemMatch`, which also tightens the index bounds.
- **Partial indexes are used only if the query includes the filter condition.** A partial index on `{archived: false}` is ignored unless the query states it.
- **Collation must match.** A case-insensitive index does nothing for a query without the same collation.
- **`$lookup` runs once per input document.** Index the foreign field, and put `$match` and `$limit` ahead of it.
- **Stale secondaries**: reading with `secondaryPreferred` after a write can miss it, unless the session is causally consistent with majority read and write concern.
- **TTL indexes delete in the background** roughly every 60 seconds and can lag under load; they also ignore fields that are not dates.
- **Skip-based pagination** walks all skipped index keys. Continue from the last seen sort key plus `_id`.

## Verify

- Record `executionStats` for each main query on production-size data, and assert the examined-to-returned ratio in a test.
- Check that the index working set fits: compare `totalIndexSize` with the WiredTiger cache, which defaults to half of RAM minus 1 GB.
- Insert a malformed document through the application and confirm that it is refused.
- Watch opcounters and replication lag while building an index on a copy.

## References

- [The ESR guideline](https://www.mongodb.com/docs/manual/tutorial/equality-sort-range-guideline/)
- [Data modeling](https://www.mongodb.com/docs/manual/data-modeling/)
- [Schema validation](https://www.mongodb.com/docs/manual/core/schema-validation/)
