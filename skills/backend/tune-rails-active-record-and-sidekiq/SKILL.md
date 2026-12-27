---
name: tune-rails-active-record-and-sidekiq
description: Remove N+1 queries and memory spikes in Active Record, and run Sidekiq with matching pools, safe retries and after-commit enqueueing. Use when Rails logs repeat the same SELECT, when "could not obtain a connection from the pool" appears in Sidekiq, when jobs raise RecordNotFound for new records, or when workers bloat to gigabytes. Not for heap analysis; see profile-ruby-memory-and-allocations.
license: MIT
metadata:
  subcategory: frameworks
  technologies: rails, ruby, sidekiq, redis, postgresql
  stage: optimize
  level: mid
  environment: backend service
  tools: rails console, sidekiq web ui
  outputs: query fixes, strict loading rollout, sidekiq configuration, regression tests
  related: profile-ruby-memory-and-allocations, build-reliable-background-jobs, design-postgresql-indexes, read-postgresql-query-plans
  version: '1.0'
  provenance: original
---

# Tune Rails Active Record and Sidekiq

End state: page queries stay constant as data grows, every job sees committed data, and connection counts are the result of arithmetic and not of luck.

## Workflow

### Active Record

1. **Attribute the queries.** Set `config.active_record.query_log_tags_enabled = true` so each statement carries its controller or job, then rank them in `pg_stat_statements`.
2. **Eager load with intent.** `preload` runs separate queries, `eager_load` one LEFT JOIN, and `includes` picks between them, switching to a join when you reference the table in conditions. Two `has_many` in one join multiply rows, so preload those.
3. **Turn on strict loading where it pays.** `Order.strict_loading` raises on any lazy load. App-wide, begin with `strict_loading_mode = :n_plus_one_only` and `action_on_strict_loading_violation = :log`, clear the log, then raise in test.
4. **Batch.** `find_each` loads 1,000 at a time and *ignores your `order`* with a warning. Rails 8 accepts `cursor:` for other columns. For updates, use `in_batches(of: 1000).update_all(...)`.
5. **Know the three counters**: `count` always queries, `length` loads everything, `size` uses what is loaded or a counter cache.

### Sidekiq

1. **Enqueue after commit.** Sidekiq is quick enough to run before your transaction ends. With Active Job, set `self.enqueue_after_transaction_commit = true` in `ApplicationJob`; Rails 8.1 defaults it to `false`. With native jobs, call `Sidekiq.transactional_push!` in the initializer.
2. **Match the pool to concurrency.** Sidekiq runs 5 threads by default. `database.yml` must offer at least that many connections (`max_connections` from Rails 8.1, `pool` earlier). Total = processes x threads, for web and workers together.
3. **Set retries per job.** The default of 25 spans about three weeks, so a permanent error keeps returning long after the fix. Use `retry: 5` or `retry_for:` but not both, since 8.1 rejects the combination.
4. **Keep jobs under the shutdown window.** On SIGTERM Sidekiq waits 25 seconds, then pushes unfinished jobs back to Redis, where they start from the beginning. Split long work or use `Sidekiq::IterableJob`, which resumes at a cursor.

## Decisions

- **Can you tolerate losing a job when a process is killed outright?** Open-source Sidekiq removes a job from Redis when it is fetched, so an OOM kill or `kill -9` loses it. If that is unacceptable, use Sidekiq Pro's `super_fetch`, a database-backed queue such as Solid Queue, or a reconciliation sweep.
- **Counter cache or live count?** Use a cache for lists that show counts. It drifts under `delete_all` and raw SQL, so schedule `reset_counters`.

## Pitfalls

- **`insert_all` and `update_all` skip callbacks and validations**, including the ones that expire caches.
- **`pluck` on a loaded association queries again**; use `map` there.
- **Default scopes with an `order`** defeat indexes in places that never asked for sorting.
- **Memory that climbs and then plateaus** is usually allocator fragmentation and not a leak. Try jemalloc or `MALLOC_ARENA_MAX=2`, and lower concurrency, before hunting objects.
- **Large arguments in jobs** inflate Redis, and old copies run with stale data. Pass IDs.
- **`config.redis` set too late** raises since 8.1.8, and was silently ignored before.
- **Redis with an eviction policy** can drop jobs. Sidekiq needs `noeviction`.

## Verify

- Assert query counts in request specs with 2 and with 10 records by subscribing to `sql.active_record`; the numbers must match.
- Raise after the enqueue inside a transaction, and confirm that no job appears.
- Send SIGTERM during a long job and check that it finishes or resumes, exactly once in effect.
- Watch queue *latency* (age of the oldest job) more than queue size.

## References

- [Active Record query interface](https://guides.rubyonrails.org/active_record_querying.html)
- [Active Job transactional integrity](https://guides.rubyonrails.org/active_job_basics.html)
- [Sidekiq changelog](https://github.com/sidekiq/sidekiq/blob/main/Changes.md)
- [Sidekiq reliability](https://github.com/sidekiq/sidekiq/wiki/Reliability)
