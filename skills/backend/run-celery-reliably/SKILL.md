---
name: run-celery-reliably
description: Configure Celery so tasks survive worker crashes, deploys and broker timeouts without silent loss or endless duplicates. Use when tasks vanish after an OOM kill, when an ETA task runs many times on Redis, when long tasks block short ones, when workers grow in memory, or when a task cannot find a row that was just saved. Not for queue design in general; see build-reliable-background-jobs.
license: MIT
metadata:
  subcategory: frameworks
  technologies: celery, python, redis, rabbitmq, django
  stage: operate
  level: senior
  environment: backend service
  tools: celery cli
  outputs: worker configuration, queue layout, crash tests, monitoring
  related: build-reliable-background-jobs, build-idempotent-message-consumers, optimize-django-orm-queries, schedule-distributed-cron-jobs
  version: '1.0'
  provenance: original
---

# Run Celery reliably

End state: a killed worker's task runs again a limited number of times, a deploy loses nothing, and slow work cannot starve fast work.

## Workflow

1. **Record version and broker**: `celery -A "$APP" report`. Semantics differ between Redis and RabbitMQ, and settings below were added between 5.5 and 5.7.
2. **Make tasks idempotent before enabling redelivery.** Every setting in the next step trades loss for duplicates.
3. **Survive crashes.**

   ```python
   task_acks_late = True
   task_reject_on_worker_lost = True      # acks_late alone still acks after an OOM kill
   worker_prefetch_multiplier = 1
   task_soft_time_limit, task_time_limit = 300, 330
   worker_soft_shutdown_timeout = 20      # 5.5+, default 0 means disabled
   ```

   A task that always kills its worker now loops. On 5.7+, use `task_retry_on_worker_lost = True` instead: it applies `max_retries` (3) and `default_retry_delay` (180 s), then marks the task failed.
4. **On Redis, set the visibility timeout above your longest task *and* longest countdown.** It defaults to one hour, and a task unacknowledged for longer is delivered again while the first copy is still running or waiting:

   ```python
   broker_transport_options = {"visibility_timeout": 14400}
   result_backend_transport_options = {"visibility_timeout": 14400}
   visibility_timeout = 14400
   ```

   All three must match, and applications sharing the broker get the *shortest* value. For delays of many hours, store a due time in the database and poll it.
5. **Separate queues by duration and urgency**, with dedicated workers: `-Q fast -c 16` and `-Q slow -c 2`.
6. **Enqueue after commit.** In Django call `task.delay_on_commit(order.pk)`, and pass primary keys rather than objects.
7. **Bound memory** with `worker_max_tasks_per_child` or `worker_max_memory_per_child`. The latter is in *kilobytes*, and is checked only after a task ends.
8. **Retry deliberately**: `autoretry_for=(TransientError,)`, `retry_backoff=True`, and an explicit `max_retries`.

## Decisions

| Broker | Consider |
|---|---|
| Redis | Simple. Use `noeviction` on a dedicated instance, as any `allkeys-*` policy can evict queued tasks |
| RabbitMQ with quorum queues | Stronger durability. From 4.0 the broker drops or dead-letters a message after 20 redeliveries, and the worker logs nothing |

## Pitfalls

- **`--prefetch-multiplier=1` seems to do nothing with ETA tasks.** Workers pull all of them into memory; cap this with `worker_eta_task_limit` (5.6+).
- **With late acks, one task still waits per process.** On Redis, `worker_disable_prefetch` (5.6+) removes that reservation.
- **Calling `result.get()` inside a task** deadlocks once all processes are waiting. Use chains or chords.
- **Two beat instances duplicate every schedule.** Run exactly one, with a `Recreate` deployment strategy.
- **Results fill Redis.** They persist for a day by default. Set `ignore_result=True` unless something reads them.
- **The container's grace period must exceed** the soft shutdown timeout, and SIGTERM must reach the main worker process instead of a shell.
- **Changing a task signature** breaks messages already queued. Add optional arguments first and remove old ones in a later release.

## Verify

- `kill -9` a pool child in the middle of a task, then the entire container. The task runs again both times, and a task that always crashes stops at its limit.
- Set the visibility timeout to 60 s in staging and run a 90 s task. You should see the duplicate, which proves that the setting is applied.
- `celery -A "$APP" inspect reserved` shows no backlog held by busy workers.
- Alert on queue length, oldest message age and task runtime against the time limit.

## References

- [Celery configuration reference](https://docs.celeryq.dev/en/stable/userguide/configuration.html)
- [Using Redis as a broker: caveats](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html)
- [RabbitMQ quorum queue delivery limit](https://www.rabbitmq.com/docs/quorum-queues#poison-message-handling)
