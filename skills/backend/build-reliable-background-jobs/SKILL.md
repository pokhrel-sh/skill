---
name: build-reliable-background-jobs
description: Design a job queue and workers that survive crashes, deploys, poison payloads and one noisy tenant, using leases, transactional enqueue and backoff. Use when jobs vanish on deploy, run twice, block behind slow ones, run before the row they need is committed, or stay in "processing" forever. Not for recurring schedules (schedule-distributed-cron-jobs) or Celery settings (run-celery-reliably).
license: MIT
metadata:
  subcategory: async
  technologies: postgresql, redis, sqs
  stage: implement
  level: mid
  environment: backend service
  tools: sql client
  outputs: job table or queue design, worker loop, alerts, crash tests
  related: schedule-distributed-cron-jobs, handle-dead-letter-queues-and-replay, run-celery-reliably, choose-message-broker, coordinate-graceful-shutdown
  version: '1.0'
  provenance: original
---

# Build reliable background jobs

End state: a job accepted is a job that eventually succeeds or lands in a visible failed state, whatever process dies at whatever moment.

## Decisions

- **Queue in your SQL database** when jobs accompany database writes and volume is modest. You gain atomic enqueue and SQL inspection. Move off when claim queries or table churn show in database load, not before.
- **Managed broker** when producers and consumers are separate services or throughput is high. Then close the enqueue gap with an outbox: `implement-transactional-outbox-with-kafka`.
- **Workflow engine** when a job is several steps with waits between them; see `orchestrate-workflows-with-temporal`.

## Workflow

1. **Enqueue in the business transaction.** Enqueuing before commit lets a fast worker look for a row that is not visible yet ("record not found" that succeeds on retry). Enqueuing after commit loses the job if the process dies in between.
2. **Claim with a lease** in one short statement:

   ```sql
   UPDATE jobs
   SET state = 'running', attempts = attempts + 1,
       lease_until = now() + interval '60 seconds', worker = $1
   WHERE id = (
     SELECT id FROM jobs
     WHERE queue = $2 AND run_at <= now()
       AND (state = 'ready' OR (state = 'running' AND lease_until < now()))
     ORDER BY run_at
     FOR UPDATE SKIP LOCKED
     LIMIT 1
   )
   RETURNING *;
   ```

   Commit immediately. Holding the transaction during the job pins a connection and stops vacuum from cleaning the table.

3. **Heartbeat** to extend the lease at about a third of its length. Finish with `WHERE id = $1 AND worker = $2 AND attempts = $3`, so a worker that lost its lease cannot overwrite its successor.
4. **Count the attempt at claim time**, as above. A payload that kills the process never reaches your error handler, and would otherwise loop forever.
5. **Classify failures**: retry transient ones with exponential backoff and jitter, and fail permanent ones at once. After the cap, move to `failed` and alert.
6. **Make effects idempotent** with a key derived from the job id, passed to the email or payment provider. Leases give at-least-once and nothing stronger.
7. **Name queues by promised latency** (`within_10s`, `within_1h`) rather than by feature. Each gets its own workers and an alert that follows from its name.

## Pitfalls

- **Visibility timeout below the longest run.** The message reappears while the first worker is still going, which looks like a duplicate-enqueue bug. SQS starts at 30 seconds and permits 12 hours in total.
- **Payloads holding whole objects** are stale on execution and break on rename. Pass ids plus a version, and keep decoding old arguments for one deploy after a signature change, since queued jobs outlive the release.
- **SIGTERM ignored.** Stop claiming, finish within the grace period, and release what remains by setting the lease to now, so it does not wait for expiry.
- **One tenant's import starves everyone.** Limit concurrency per tenant, or claim round-robin over tenants.
- **Queue length as the alert.** Ten thousand fast jobs are fine and ten stuck ones are not. Alert on the age of the oldest runnable job.

## Verify

- `kill -9` a worker in mid-job. Another completes it within one lease period, and the external effect happens once.
- Suspend a worker past its lease, then resume it. Its completion write affects zero rows.
- Enqueue a payload that crashes the process. It reaches `failed` after the cap while other jobs continue.
- Deploy during a steady load and reconcile: enqueued equals succeeded plus failed plus waiting.

## References

- [PostgreSQL SELECT: SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE)
- [Amazon SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html)
- [AWS Builders' Library: timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
