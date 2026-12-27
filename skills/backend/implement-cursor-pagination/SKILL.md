---
name: implement-cursor-pagination
description: Page through large, changing collections with keyset cursors that neither skip nor repeat rows. Use when OFFSET gets slower on deep pages, infinite scroll shows duplicates, rows vanish between pages, a sync job misses records, or you must sort by a non-unique or nullable column. Not for rendering long lists in the browser; see virtualize-long-lists-and-tables.
license: MIT
metadata:
  subcategory: apis
  technologies: postgresql, mysql, http
  stage: implement
  level: mid
  environment: backend service
  tools: sql client, explain
  outputs: cursor format, keyset query, supporting index, pagination tests
  related: design-rest-resource-models, design-postgresql-indexes, read-postgresql-query-plans, design-innodb-indexes-and-clustering, build-incremental-data-loads
  version: '1.0'
  provenance: original
---

# Implement cursor pagination

End state: page N costs the same as page 1, each row present for the whole traversal appears exactly once, and the cursor is opaque enough that you can change the sort implementation later.

## Workflow

1. **Make the order total.** Append a unique column: `ORDER BY created_at DESC, id DESC`. Without the tie-breaker, rows sharing a timestamp straddle the page boundary at random.
2. **Seek by value** and fetch one extra row to learn whether another page exists:

   ```sql
   SELECT id, created_at, title
   FROM posts
   WHERE tenant_id = $1
     AND (created_at, id) < ($2::timestamptz, $3::bigint)
   ORDER BY created_at DESC, id DESC
   LIMIT 51;
   ```

3. **Index equality filters first, then the sort columns**: `(tenant_id, created_at, id)`. PostgreSQL can scan it backwards, so no separate descending index is needed when all sort columns point the same way.
4. **Encode the cursor** as base64url JSON holding the sort values, a format version and a hash of the filters and sort. Reject a cursor replayed with different filters: applying it silently yields a plausible but wrong page.
5. **Return `next_cursor: null` at the end** and tell clients to stop on that, never on a short page. Post-query permission filtering can legitimately shorten one.
6. **Cap `limit`** on the server and drop the total count, or offer an estimate. An exact `COUNT(*)` brings back the cost you just removed.

## Decisions

| Situation | Use |
|---|---|
| Feeds, exports, sync, deep traversal | Keyset cursor |
| Small admin table with page numbers | `OFFSET`, with a maximum depth |
| Mixed sort directions | Expanded predicate: `a < x OR (a = x AND b > y)`. Row comparison only handles one direction |
| Ordering by a changing score | Snapshot the ranked ids for the session. No cursor over live scores is stable |

## Pitfalls

- **Timestamp precision loss.** PostgreSQL stores microseconds and a JavaScript `Date` keeps milliseconds. A truncated cursor makes a descending scan skip rows from the same millisecond, and an ascending one repeat them. Carry the value as text from the database.
- **NULLs disappear.** A row comparison involving NULL evaluates to NULL, so those rows fall out of every page after the first. Sort on a `COALESCE` expression with a matching expression index, or page the NULL group separately.
- **MySQL and row constructors.** `(a, b) < (x, y)` may use only part of the index. Write `a <= x AND (a < x OR b < y)` and check `key_len` in `EXPLAIN`.
- **A cursor is not a change feed.** A transaction that began earlier can commit a row with an older `created_at` after you have passed it. For sync, re-read an overlap window longer than your longest write transaction and upsert, or use CDC.
- **Treating the cursor as authorisation.** It is client input. Reapply tenant and permission filters each time, and never place the tenant id only in the cursor.

## Verify

- Insert 10,000 rows sharing 10 timestamps, then traverse with a limit of 7. The collected ids equal the full set with no repeats.
- Repeat while another session inserts and deletes. Rows that existed throughout appear once.
- `EXPLAIN (ANALYZE, BUFFERS)` for a cursor near the end shows an index scan reading about `limit` rows with no Sort node.
- Alter one filter and reuse the cursor. The API returns 400.

## References

- [PostgreSQL row-wise comparison](https://www.postgresql.org/docs/current/functions-comparisons.html#ROW-WISE-COMPARISON)
- [PostgreSQL LIMIT and OFFSET](https://www.postgresql.org/docs/current/queries-limit.html)
- [GraphQL Cursor Connections specification](https://relay.dev/graphql/connections.htm)
