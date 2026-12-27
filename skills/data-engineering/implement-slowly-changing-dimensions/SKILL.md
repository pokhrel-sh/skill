---
name: implement-slowly-changing-dimensions
description: Keep attribute history in dimension tables with type 2 rows, correct validity intervals, delete handling and point-in-time joins. Use when last year's report changes after a customer moves region, when a MERGE fails on duplicate source rows, when facts match two versions or none, or when configuring dbt snapshots. Not for choosing grain and facts; see model-dimensional-warehouse.
license: MIT
metadata:
  subcategory: storage
  technologies: sql, dbt
  stage: implement
  level: mid
  environment: data warehouse
  tools: sql client, dbt
  outputs: change type per attribute, type 2 merge, interval tests
  related: model-dimensional-warehouse, build-incremental-data-loads, capture-database-changes-with-debezium, test-and-document-dbt-models
  version: '1.0'
  provenance: original
---

# Implement slowly changing dimensions

End state: each attribute has an agreed change rule, every key has gapless non-overlapping versions, and a fact joins to exactly one of them.

## Decisions

Decide per attribute, not per table:

| Rule | Use for |
|---|---|
| Type 1, overwrite | Corrections, names, anything nobody reports historically |
| Type 2, new row | Attributes that group historical results: segment, region, owner |
| Type 3, previous-value column | One planned reorganisation compared before and after |
| Separate mini-dimension | Attributes that change weekly or faster, such as score bands. Type 2 on them multiplies the table |

## Workflow

1. **Reduce the batch** to one row per key per change time, and drop rows whose tracked attributes did not change.
2. **Use half-open intervals**: `valid_from <= t AND t < valid_to`, with `valid_to = '9999-12-31'` on the open row. `BETWEEN` matches two versions at the boundary.
3. **Close and insert in one statement.** A plain `MERGE` can update the old row or insert the new one, but not both for a single source row. Feed each changed key twice, the second time with a NULL join key so that it falls through to the insert:

   ```sql
   MERGE INTO dim_customer d
   USING (
     SELECT s.customer_id AS merge_key, s.* FROM changes s
     UNION ALL
     SELECT NULL, s.* FROM changes s
     JOIN dim_customer c
       ON c.customer_id = s.customer_id AND c.is_current
     WHERE c.attr_hash <> s.attr_hash
   ) s
   ON d.customer_id = s.merge_key AND d.is_current
   WHEN MATCHED AND d.attr_hash <> s.attr_hash THEN
     UPDATE SET valid_to = s.changed_at, is_current = false
   WHEN NOT MATCHED THEN
     INSERT (customer_id, segment, attr_hash, valid_from, valid_to, is_current)
     VALUES (s.customer_id, s.segment, s.attr_hash, s.changed_at, '9999-12-31', true);
   ```

4. **Backdate the first version** of each key to a date before all facts. Otherwise `valid_from` is the day you started loading, and older facts match nothing.
5. **Resolve the surrogate key when loading the fact**, using the event time.

## dbt snapshots

- Deletes are ignored by default: a removed source row stays current. Set `hard_deletes: invalidate`, or `new_record` for an explicit deleted row.
- Prefer `strategy: timestamp`. Use `check` when `updated_at` is unreliable, and list the columns. `check_cols: all` creates a version whenever an unrelated column changes.
- A snapshot sees only the state at run time. Two changes between runs become one. If every change matters, use log-based capture.
- The snapshot table is source data that cannot be rebuilt. Back it up and keep it out of any "drop and rebuild" routine.

## Pitfalls

- **Comparing nullable columns with `<>`** misses changes to or from NULL. Hash with explicit NULL markers or use `IS DISTINCT FROM`.
- **Several changes per key in one batch** break the merge above. Order them, compute `valid_to` with `lead(changed_at)`, and rebuild the affected keys.
- **Late corrections** must split an existing interval. Rebuilding all versions for that key from raw changes is safer than editing rows.
- **Filtering on `is_current` in a historical report** quietly turns type 2 into type 1.

## Verify

- One open row per key: `HAVING count(*) FILTER (WHERE is_current) <> 1` returns nothing, apart from deleted keys.
- `valid_to` equals `lead(valid_from)` for each key, which proves there are no gaps or overlaps.
- Joining the fact to the dimension preserves the fact's row count.
- Apply the same batch twice. No versions are added.

## References

- [dbt snapshots](https://docs.getdbt.com/docs/build/snapshots)
- [dbt hard_deletes](https://docs.getdbt.com/reference/resource-configs/hard-deletes)
- [Kimball: slowly changing dimension techniques](https://www.kimballgroup.com/2013/02/design-tip-152-slowly-changing-dimension-types-0-4-5-6-7/)
