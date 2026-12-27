---
name: plan-scaling-from-hundreds-to-millions
description: Turn a growth target into load figures, find which component breaks first, and stage the work so each step is triggered by a metric instead of a guess. Use when asked "will this handle a million users", when planning for a launch or a tenfold increase, when a design starts with sharding and Kafka for a small product, or when the database is near its limit. Not for forecasting an existing service's fleet; see forecast-service-capacity.
license: MIT
metadata:
  subcategory: scale
  technologies: any, postgresql, redis
  stage: design
  level: senior
  environment: web backend
  tools: load generator, database statistics
  outputs: load model, ranked bottlenecks, staged plan with triggers
  related: model-capacity-with-queueing-theory, forecast-service-capacity, shard-relational-databases, find-breaking-point-with-stress-tests, design-hot-key-and-celebrity-mitigation
  version: '1.0'
  provenance: original
---

# Plan scaling from hundreds to millions

End state: a one-page load model, a ranked list of what breaks at 10x and 100x, and for each remedy the metric value that starts the work early enough to finish.

## Workflow

1. **Convert users to load.** Registered users are irrelevant; use daily actives and actions.

   ```text
   1,000,000 daily actives x 50 requests    = 50 M requests/day
   50 M / 86,400 s                          = 580 rps average
   x 4 peak-to-average (measure yours)      = 2,300 rps peak
   x 0.05 s mean time in the app            = 115 requests in flight
   ```

   That is a handful of application servers. The exercise usually shows that the database, a third party or one hot record is the problem, not web capacity.
2. **Do the same for writes, storage and egress.** 1 KB per write at 200 writes per second is about 6.3 TB a year before indexes and replicas. Backup and restore time grows with it and often forces a change before throughput does.
3. **Measure cost per request today**: queries per request, rows read per row returned, CPU milliseconds. Multiply by the target. An endpoint making 40 queries needs 92,000 queries per second at that peak.
4. **Stress a production-sized copy until it breaks**, with target data volume. Plans that are fine with 10,000 rows change at 100 million.
5. **Rank limits by the multiple at which they fail**, and design for the next factor of ten. Beyond that, only avoid decisions that are costly to reverse.
6. **Set a trigger and lead time per remedy.** If resharding takes four months and load doubles every six, start when the primary's peak is at about 60% of its measured limit, not at 90%.

## Order of remedies

Each buys time at much lower cost than the next.

| Step | Trigger |
|---|---|
| Fix N+1 queries, missing indexes, oversized payloads | Always first |
| Move sessions and files out of the process, add app instances | More than one instance needed |
| Connection pooler | Connections near the limit while CPU is idle |
| CDN and response cache | Same content served to many users |
| Queue for slow or bursty work | Request time dominated by work the user need not wait for |
| Larger database machine | Working set no longer fits in memory. One order and no redesign |
| Read replicas | Reads dominate and staleness is acceptable |
| Move one heavy table or tenant group elsewhere | One table causes most writes or size |
| Shard | Write throughput or maintenance time exceeds the largest practical machine |

## Decisions to make early, because reversing them is expensive

- Primary keys that can be generated outside one database.
- A tenant or owner column on every table, which is the future shard key.
- Client APIs with pagination and a version signal, since old mobile apps cannot be fixed later.
- No business logic that depends on a single process's memory or local disk.

## Pitfalls

- **Adding app servers to a saturated database** makes it worse: more connections, more lock waiting, lower throughput.
- **A cache introduced to hide a slow query** becomes a hard dependency. After a flush, full load reaches a database that has not served it for a year.
- **Averages.** Launch traffic, notifications and top-of-hour jobs arrive within seconds. Model the push notification that brings 5% of users in one minute.
- **Third-party quotas** for email, maps or payments fail before your own code. List them with their limits.

## Verify

- Load test at 2x the next target for an hour with realistic data distribution, including the largest customer.
- Flush the cache during the test and observe whether the system recovers.
- Every row in the plan has a metric visible on a dashboard, and someone receives an alert at the trigger.

## References

- [Google SRE book: addressing cascading failures](https://sre.google/sre-book/addressing-cascading-failures/)
- [PostgreSQL: monitoring statistics](https://www.postgresql.org/docs/current/monitoring-stats.html)
- [Scaling Memcache at Facebook](https://www.usenix.org/system/files/conference/nsdi13/nsdi13-final170_update.pdf)
