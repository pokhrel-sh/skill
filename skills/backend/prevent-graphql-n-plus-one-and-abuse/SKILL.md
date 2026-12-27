---
name: prevent-graphql-n-plus-one-and-abuse
description: Batch GraphQL resolver loads and bound the cost of any operation with allowlists, cost limits and token limits. Use when one query fires hundreds of SQL statements, DataLoader is installed but does not batch, a nested or heavily aliased query takes the server down, or login is brute-forced through aliases. Not for changing the schema shape; see design-graphql-schema-evolution.
license: MIT
metadata:
  subcategory: apis
  technologies: graphql, dataloader, nodejs
  stage: optimize
  level: senior
  environment: backend service
  tools: sql query log, tracing
  outputs: batched loaders, operation limits, abuse tests
  related: design-graphql-schema-evolution, implement-distributed-rate-limiting, optimize-django-orm-queries, batch-and-coalesce-remote-calls, find-broken-object-level-authorization
  version: '1.0'
  provenance: original
---

# Stop GraphQL N+1 loads and expensive operations

End state: SQL statements per operation stay constant as list sizes grow, and no single request can cost more than a budget fixed before execution begins.

## Discover

- Log the statement count per operation name, not per HTTP route: all operations share one route, so route-level latency hides the bad one.
- Establish whether clients are only yours. If they are, an operation allowlist replaces most of the limits below.

## Workflow

1. **Create loaders per request**, in the context factory. A module-level loader caches across users and serves one person's rows to another.
2. **Honour the batch contract.** The function must return an array of the same length and order as the keys, with `null` or an `Error` for misses. `WHERE id IN (...)` returns neither missing rows nor key order, so re-map by id.

   ```js
   const byId = (db) => new DataLoader(async (ids) => {
     const rows = await db.users.findMany({ where: { id: { in: [...ids] } } });
     const map = new Map(rows.map((r) => [r.id, r]));
     return ids.map((id) => map.get(id) ?? null);
   }, { maxBatchSize: 500 });
   ```

3. **Batch paginated children differently.** `IN` with one `LIMIT` caps the total, not each parent. Use a `LATERAL` join or `ROW_NUMBER() OVER (PARTITION BY parent_id ...)`, and make the arguments part of the loader key.
4. **Bound before executing**, cheapest check first: request bytes, parser tokens (`maxTokens` in graphql-js `parse`), depth, then a cost estimate where a list multiplies its children by the requested `first`.
5. **Require `first` or `last`** on every connection and cap it. A cost model cannot price an unbounded list.
6. **Charge the rate limiter in cost units per caller**, not requests.
7. **Allowlist** operations registered at build time when you own the clients.

## Pitfalls

- **Depth limits miss the cheap attack.** A query two levels deep with 1,000 aliases of `login(...)` is one HTTP request and 1,000 guesses. Count root fields and aliases, and throttle credentials by account inside the resolver.
- **Automatic persisted queries are not an allowlist.** Any client may register any hash at runtime. They save bandwidth only.
- **Array batching multiplies limits.** Disable it, or apply the budget to the sum of the batch.
- **DataLoader appears not to batch** when keys are queued in different ticks: an `await` in one parent resolver before `load()` splits the batch. Trace the key count per batch rather than assuming.
- **Object keys never hit the loader cache**, since they compare by identity. Supply `cacheKeyFn`.
- **Turning off introspection hides little.** "Did you mean" suggestions in validation errors reveal field names one guess at a time.
- **A timeout that returns 503 leaves resolvers running.** Pass an abort signal to the database driver, or the load continues after the client has gone.
- **Authorising only the root field** lets `node(id:)` or a back-reference reach the same object unguarded. Check at the object loader.

## Verify

- Run the same operation with `first: 5` and `first: 50`. The statement count is identical.
- Send an alias bomb, a 50-level nested query, a 5 MB document and a batch of 100. Each is refused before any resolver span appears in the trace.
- Two users request the same object id concurrently in a test. Neither sees fields only the other may read.
- The most expensive legitimate operation sits below the limit with headroom you can state.

## References

- [DataLoader: batching and caching contract](https://github.com/graphql/dataloader#batching)
- [GraphQL security guidance](https://graphql.org/learn/security/)
- [OWASP GraphQL cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html)
