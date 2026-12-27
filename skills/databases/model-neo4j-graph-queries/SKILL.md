---
name: model-neo4j-graph-queries
description: Model nodes and relationships in Neo4j and write Cypher that starts from an indexed anchor and expands few paths. Use when a Cypher query is slow or runs out of memory, when PROFILE shows AllNodesScan, CartesianProduct or Eager, when MERGE creates duplicates, or when one celebrity node makes traversals explode. Not for plain trees in SQL; see model-hierarchies-in-sql.
license: MIT
metadata:
  subcategory: nosql
  technologies: neo4j, cypher
  stage: implement
  level: mid
  environment: any
  tools: cypher-shell
  outputs: graph model, constraints, profiled queries, batch import
  related: model-hierarchies-in-sql, choose-database-engine, read-postgresql-query-plans, build-retrieval-augmented-generation
  version: '1.0'
  provenance: original
---

# Model Neo4j graphs and queries

End state: each query begins at an indexed node, its database hits grow with the result rather than the graph, and uniqueness is guaranteed by constraints.

## Workflow

1. **Model from questions.** Something is a node if queries start at it, or if several things connect to it. It is a property if it is only displayed. Turn an event that involves three parties into a node rather than a relationship with IDs in its properties, since relationships connect exactly two nodes.
2. **Give relationships specific types.** `(:User)-[:PURCHASED]->` is filtered while expanding, whereas `[:RELATED {kind: 'purchased'}]` must be read first and then discarded.
3. **Create constraints before loading any data:**

   ```cypher
   CREATE CONSTRAINT person_id IF NOT EXISTS
   FOR (p:Person) REQUIRE p.id IS UNIQUE;
   ```

   This also creates the index that `MERGE` and lookups need.
4. **Merge nodes and relationships separately.** `MERGE` matches or creates the *entire* pattern:

   ```cypher
   MERGE (a:Person {id: $a})
   MERGE (b:Person {id: $b})
   MERGE (a)-[r:KNOWS]->(b)
     ON CREATE SET r.since = date()
   ```

   Written as one pattern, a missing relationship creates second copies of both people, or a constraint error if one exists.
5. **Profile with production volume.** `EXPLAIN` shows the plan without running it, and `PROFILE` runs it and reports rows and db hits per operator. Read from the leaf up, and find where rows multiply.
6. **Reduce early**: aggregate or `LIMIT` in a `WITH` before expanding further, and carry forward only the variables that you need.
7. **Batch writes** with `CALL (row) { ... } IN TRANSACTIONS OF 10000 ROWS` (the parenthesised variable scope needs Neo4j 5.23+). It needs an auto-commit transaction, so prefix it with `:auto` in Neo4j Browser. In a driver, use `session.run` rather than a managed transaction.

## Reading a profile

| Operator | Meaning | Response |
|---|---|---|
| `AllNodesScan`, `NodeByLabelScan` | No usable index at the anchor | Add an index, or a label |
| `CartesianProduct` | Disconnected patterns | Connect them, or confirm that both sides return one row |
| `Eager` | Buffers all rows to keep reads and writes apart | Split the read and write phases, notably during imports |
| `Expand(All)` with rows rising steeply | Dense node on the path | Start from the other end, or filter by type |

## Pitfalls

- **Dense nodes dominate.** Passing through a country or a celebrity node multiplies rows by its degree. Exclude such nodes, store a direct derived relationship, or split by time (`:FOLLOWS_2026`).
- **Unbounded `[*]` paths** enumerate every distinct path, which is exponential on cyclic graphs. Set an upper bound, or use a shortest-path form when you only need reachability.
- **`MERGE` without a uniqueness constraint** is not safe under concurrency: two transactions can both find nothing and both create.
- **Indexes hold no nulls**, and text indexes need the planner to know that the property is a string. A range index is not used for `CONTAINS` as effectively as a text index.
- **Literals in query text** defeat the plan cache and invite injection. Use parameters. Labels and types cannot be ordinary parameters, so allow-list them.
- **Internal IDs are reused.** `elementId()` is only for use within one transaction; store your own key.
- **Direction costs nothing at run time.** Do not create mirrored relationships for symmetric facts; omit the arrow in the query.

## Verify

- Compare db hits for a typical node and for the highest-degree node. Set the latency target on the second.
- Run the same import twice and assert that node and relationship counts do not change.
- Run concurrent `MERGE` calls for one new key and expect a single node.

## References

- [Cypher MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Using indexes in Cypher](https://neo4j.com/docs/cypher-manual/current/indexes/search-performance-indexes/using-indexes/)
- [CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
