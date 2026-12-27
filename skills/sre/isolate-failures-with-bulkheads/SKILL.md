---
name: isolate-failures-with-bulkheads
description: Partition threads, connections, queues and instances so one slow dependency, tenant or workload cannot starve the rest, and size each partition. Use when one slow endpoint exhausts the shared pool, a batch job blocks interactive users, one customer degrades everyone, or HikariCP reports "Connection is not available, request timed out". Not for stopping calls to a failed service; see implement-circuit-breakers.
license: MIT
metadata:
  subcategory: resilience
  technologies: resilience4j, postgresql, kubernetes, any
  stage: design
  level: senior
  environment: backend service
  tools: load generator, metrics backend
  outputs: partition map, pool sizes, isolation tests
  related: implement-circuit-breakers, implement-load-shedding, design-multi-tenant-isolation, tune-http-client-connection-pools, pool-postgresql-connections-with-pgbouncer
  version: '1.0'
  provenance: original
---

# Isolate failures with bulkheads

End state: saturating any single dependency, tenant or job class leaves the others within their objectives, proven by a test that does precisely that.

## Workflow

1. **Find what is shared.** For each critical path list the pools it draws from: request threads, event loop, database connections, HTTP client pool (many clients share one across hosts), queue, cache cluster, node, availability zone.
2. **Partition by blast radius, coarsest win first**

   | Split | When |
   |---|---|
   | Interactive versus batch | Almost always; the cheapest and most valuable |
   | Per dependency | Several downstreams with different reliability |
   | Per tenant or tier | Uneven customers on shared infrastructure |
   | Per cell (whole stack copies) | Failure of one stack must be limited to a fraction of users |

3. **Size with Little's law**: concurrency = arrival rate x latency. At 50 calls/s and a p99 of 200 ms, 10 slots are busy at p99; add about 50% margin. Cap the *sum* of partitions to what the shared thing below can take, or the wall is imaginary.
4. **Fail immediately when full.** A zero or very short wait returns the caller to its fallback. A long wait moves the queue into the caller's threads, which is what you were isolating.

   ```yaml
   resilience4j:
     bulkhead:
       instances:
         export:
           maxConcurrentCalls: 5
           maxWaitDuration: 0ms
         login:
           maxConcurrentCalls: 40
           maxWaitDuration: 50ms
   ```

5. **Enforce at the database too**, so a misconfigured client cannot break the split. Give each workload its own role:

   ```sql
   ALTER ROLE export_job CONNECTION LIMIT 5;
   ALTER ROLE export_job SET statement_timeout = '5min';
   ```

6. **Use shuffle sharding for many tenants.** With 8 workers and 2 assigned per tenant there are 28 combinations, so a poisonous tenant takes down both workers for only about 1 in 28 others, provided clients retry on the surviving one.
7. **Expose per-partition occupancy and rejections.** One total pool gauge hides a full partition.

## Pitfalls

- **Semaphore isolation cannot interrupt.** resilience4j's default bulkhead limits concurrency on the caller's thread, so a hung call still holds it. Pair it with a timeout, or use the thread-pool variant.
- **Thread-pool isolation loses context**: trace IDs, security context and transactions stay in the original thread unless propagated.
- **Reactive and virtual-thread code has no natural limit.** Removing the thread pool also removed an accidental bulkhead; add an explicit semaphore in front of every scarce resource.
- **Too many partitions strand capacity.** Twenty pools of 5 waste what one of 60 would share. Split only where failure modes differ.
- **Replica multiplication.** 5 connections x 80 pods is 400. Compute limits at the maximum replica count.
- **Common dependency underneath.** Separate pools into one database share its CPU and locks. An export scanning a table can still ruin login; put it on a replica.

## Verify

- Hold one partition at 100% with an injected 10 s delay for five minutes while running normal load elsewhere. Other paths show no change in p99 or error rate.
- Rejected calls return in under a few milliseconds and take the designed fallback.
- With replicas at maximum, `SELECT usename, count(*) FROM pg_stat_activity GROUP BY 1` stays below each role's limit.

## References

- [resilience4j Bulkhead](https://resilience4j.readme.io/docs/bulkhead)
- [AWS Builders' Library: Workload isolation using shuffle sharding](https://aws.amazon.com/builders-library/workload-isolation-using-shuffle-sharding/)
- [PostgreSQL ALTER ROLE](https://www.postgresql.org/docs/current/sql-alterrole.html)
