---
name: model-hierarchies-in-sql
description: Store and query trees in SQL using adjacency lists with recursive CTEs, ltree paths or closure tables, including safe subtree moves. Use when modelling categories, org charts, folders or threaded comments, when a recursive query loops or hits cte_max_recursion_depth, or when loading a tree issues one query per level. Not for general graphs with many edge types; see model-neo4j-graph-queries.
license: MIT
metadata:
  subcategory: modeling
  technologies: postgresql, mysql, sql
  stage: design
  level: mid
  environment: any
  tools: sql client
  outputs: tree schema, subtree and ancestor queries, move procedure
  related: model-neo4j-graph-queries, normalize-relational-schemas, design-postgresql-indexes, write-advanced-sql-window-queries
  version: '1.0'
  provenance: original
---

# Model hierarchies in SQL

End state: ancestor, subtree and move operations each have one tested query, and no sequence of concurrent moves can create a cycle.

## Decisions

| Dominant operation | Model | Cost you accept |
|---|---|---|
| Mixed reads, frequent moves, depth under about 20 | Adjacency list (`parent_id`) with a recursive CTE | One index probe per node visited |
| Many subtree reads, rare moves, PostgreSQL | Adjacency list plus an `ltree` path | A move rewrites every descendant's path |
| Ancestor permission checks, any engine | Closure table (ancestor, descendant, depth) | Rows grow with nodes times average depth |
| Static taxonomy loaded in bulk | Nested sets | An insert renumbers a large share of the table |

Start with the adjacency list and keep `parent_id` as the source of truth even when you add a derived path or closure. A corrupted derivative can then be rebuilt.

## Workflow

1. Create `parent_id` with a self-referencing foreign key **and index it**. Neither PostgreSQL's foreign key nor the recursive step creates that index, and without it every level is a sequential scan.
2. Enforce sibling uniqueness. `UNIQUE (parent_id, name)` permits duplicate roots because NULLs are distinct. Use `NULLS NOT DISTINCT` (PostgreSQL 15+) or a partial unique index for `parent_id IS NULL`.
3. Write the subtree query with cycle protection (PostgreSQL 14+):

   ```sql
   WITH RECURSIVE t AS (
     SELECT id, parent_id, 0 AS depth FROM folders WHERE id = $1
     UNION ALL
     SELECT f.id, f.parent_id, t.depth + 1
     FROM folders f JOIN t ON f.parent_id = t.id
   ) CYCLE id SET is_cycle USING path
   SELECT id, parent_id, depth FROM t WHERE NOT is_cycle;
   ```

4. Implement moves in one transaction: lock, check, update. Take a per-tree lock first (`SELECT ... FOR UPDATE` on the root row, or a transaction-level advisory lock), then confirm that the new parent is not inside the moved subtree.
5. With `ltree`, move a node by rewriting the prefix, where `$1` is the node's current path and `$2` the new parent's path:

   ```sql
   UPDATE folders
   SET path = $2::ltree || subpath(path, nlevel($1::ltree) - 1)
   WHERE path <@ $1::ltree;
   ```

6. Build paths from immutable IDs, not names, so that a rename touches one row.

## Pitfalls

- **Two valid moves can combine into a cycle.** One session moves A under B while another moves B under A. Each check passes against its own snapshot. The tree lock in step 4 is what prevents this; the foreign key does not.
- **`UNION` instead of `UNION ALL` does not stop cycles** once the query carries a depth or path column, since every pass yields a new row.
- **MySQL aborts at 1,000 iterations** (`cte_max_recursion_depth`), returning an error rather than a partial result. Hitting it on a business hierarchy nearly always means a cycle, so do not simply raise it.
- **The planner guesses the size of a recursive result.** Joining it to a large table can pick a poor plan; materialise the IDs into a temporary table if estimates are far off.
- **ltree labels before PostgreSQL 16** accept only letters, digits and underscores. UUIDs need their hyphens replaced.
- **`ON DELETE CASCADE` on the self-reference** removes a whole subtree from one mistaken delete. Prefer `RESTRICT` with an explicit subtree delete.

## Verify

- Seed a chain of depth 1,000 and a node with 10,000 children. Check plans and timing for both shapes, since each hurts a different model.
- Run two opposing moves from two sessions paused before commit. Exactly one succeeds.
- Rebuild the path or closure from `parent_id` in a scratch table and compare with the live one. Zero differences.

## References

- [PostgreSQL recursive queries and CYCLE](https://www.postgresql.org/docs/current/queries-with.html#QUERIES-WITH-RECURSIVE)
- [PostgreSQL ltree](https://www.postgresql.org/docs/current/ltree.html)
- [MySQL recursive common table expressions](https://dev.mysql.com/doc/refman/8.4/en/with.html)
