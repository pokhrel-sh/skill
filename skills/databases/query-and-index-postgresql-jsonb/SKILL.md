---
name: query-and-index-postgresql-jsonb
description: Query, index and update jsonb columns in PostgreSQL, and decide which keys should become real columns. Use when JSON filters scan the whole table, when a GIN index is ignored for ->> comparisons, when updating one key of a large document is slow, when a jsonb_set call wiped a document to NULL, or when row estimates on JSON conditions are badly wrong.
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql
  stage: implement
  level: mid
  environment: any
  tools: psql
  outputs: indexed queries, promoted columns, safe update statements
  related: design-postgresql-indexes, read-postgresql-query-plans, normalize-relational-schemas, design-mongodb-documents-and-indexes
  version: '1.0'
  provenance: original
---

# Query and index PostgreSQL jsonb

End state: each JSON predicate matches an index that supports its operator, frequently used keys are typed columns, and updates cannot erase a document.

## Decisions

| Query | Index |
|---|---|
| `data @> '{"plan":"pro"}'`, keys not known in advance | `GIN (data jsonb_path_ops)`: smaller, supports `@>`, `@?`, `@@` |
| Key existence `data ? 'plan'` | `GIN (data)` with the default operator class |
| One known key, equality or range | Btree on the expression: `((data->>'plan'))` |
| Numeric or date range inside JSON | Btree on an immutable cast: `(((data->>'amount')::numeric))` |
| Key used in joins, sorts or constraints | Promote it to a column |

**A GIN index on the column does nothing for `data->>'plan' = 'pro'`.** The `->>` operator returns text, which GIN on the document does not cover. Rewrite the query as containment, or create the expression index.

## Workflow

1. List the JSON predicates from `pg_stat_statements` and match each with the table above. ORMs differ: some emit `->>`, some `@>`, some `#>>`.
2. Create the index, then run `ANALYZE`. Expression indexes gather statistics on the expression, which fixes estimates as well as access.
3. **Promote stable keys.** Use a stored generated column when readers need to index it:

   ```sql
   ALTER TABLE accounts
     ADD COLUMN plan text GENERATED ALWAYS AS (data->>'plan') STORED;
   ```

   This rewrites the table. On a large one, add a plain column and backfill it instead. Version 18 makes generated columns `VIRTUAL` unless you say otherwise, and virtual ones cannot be indexed there.
4. **Constrain what remains**: `CHECK (jsonb_typeof(data) = 'object')`, and checks on required keys.
5. **Update without erasing**: `data || jsonb_build_object('plan', $1)` for a top-level key, `jsonb_set` for nested paths, `data - 'key'` for removal.

## Pitfalls

- **`jsonb_set` returns NULL when any argument is NULL.** `jsonb_set(data, '{plan}', to_jsonb($1::text))` with a NULL parameter replaces the entire document with NULL. Use `jsonb_set_lax`, or `coalesce(to_jsonb($1::text), 'null')`.
- **Every update rewrites the whole value.** Once a document passes about 2 KB it lives in TOAST, and flipping one boolean writes a complete new copy to the heap and WAL. Move counters and status flags out of the document.
- **Concurrent edits**: a single-statement `||` is safe, because the row is rechecked after the lock wait. Read, modify in the application, then write back loses the other session's keys.
- **Estimates for `@>` are close to constant** (a small fixed fraction of rows) without helpful statistics, which leads to nested loops over far more rows than expected.
- **JSON null is not SQL NULL.** `data->'x'` returns the JSON value `null`, so `IS NULL` is false, whereas `data->>'x'` gives SQL NULL. A missing key gives SQL NULL both ways.
- **`||` is shallow.** Merging `{"a":{"b":1}}` replaces the whole of `a`.
- **`jsonb` drops key order and duplicate keys**, and rejects `\u0000`. Keep signed payloads in `text` or `bytea` or the signature will not verify.
- **GIN writes are deferred** to a pending list (`gin_pending_list_limit`, 4 MB), so an unlucky insert or select pays for the flush. Set `fastupdate = off` on latency-sensitive tables.
- **JDBC treats `?` as a parameter.** Escape it as `??`, or use `jsonb_exists`, which cannot use the index.

## Verify

- `EXPLAIN (ANALYZE, BUFFERS)` shows a bitmap scan on the intended index, with few rows removed by the recheck.
- Run the update path with a NULL parameter, a missing key and a nested object, and assert that unrelated keys survive.
- Compare WAL generated per update before and after moving a hot key out, using `EXPLAIN (ANALYZE, WAL)`.

## References

- [jsonb indexing](https://www.postgresql.org/docs/current/datatype-json.html#JSON-INDEXING)
- [JSON functions and operators](https://www.postgresql.org/docs/current/functions-json.html)
- [GIN fast update](https://www.postgresql.org/docs/current/gin.html)
