---
name: schedule-distributed-cron-jobs
description: Run scheduled tasks across several hosts exactly when intended, handling overlap, missed runs, daylight saving and silent failure. Use when a nightly job ran twice or not at all, every replica fires the same timer, a Kubernetes CronJob overlaps itself or reports "too many missed start times", or a 02:30 task breaks when clocks change. Not for ad hoc queued work; see build-reliable-background-jobs.
license: MIT
metadata:
  subcategory: async
  technologies: kubernetes, cron, postgresql
  stage: operate
  level: mid
  environment: backend service, kubernetes
  tools: kubectl
  outputs: schedule definitions, run ledger, missed-run alert
  related: build-reliable-background-jobs, design-leader-election-and-leases, handle-time-zones-and-calendars-correctly, design-idempotent-batch-pipelines, author-reliable-airflow-dags
  version: '1.0'
  provenance: original
---

# Schedule distributed cron jobs

End state: each logical run (say, "billing for 2026-03-29") completes once whichever host triggers it, a missed run is caught up or skipped on purpose, and silence raises an alert.

## Workflow

1. **Separate the trigger from the work.** The scheduler only records that a run is due. A worker executes it with the retries of an ordinary job.
2. **Key each run by its scheduled time**, not the clock at execution. A unique constraint makes duplicate triggers harmless, whatever the scheduler does.

   ```sql
   INSERT INTO scheduled_runs (job_name, scheduled_for, state)
   VALUES ('billing', $1, 'pending')
   ON CONFLICT (job_name, scheduled_for) DO NOTHING;
   ```

3. **Compute the data window from that key.** A job that queries "yesterday" by `now()` processes the wrong day when it runs late. In Kubernetes 1.32 and later, the Job annotation `batch.kubernetes.io/cronjob-scheduled-timestamp` carries the intended time.
4. **Choose a missed-run policy per job**: run once for the latest, replay each missed period, or skip. Statements need every period; a cache refresh needs only the latest.
5. **Configure the Kubernetes CronJob explicitly**:

   ```yaml
   apiVersion: batch/v1
   kind: CronJob
   metadata:
     name: billing
   spec:
     schedule: "17 1 * * *"
     timeZone: "Etc/UTC"
     concurrencyPolicy: Forbid
     startingDeadlineSeconds: 3600
     jobTemplate:
       spec:
         backoffLimit: 2
         activeDeadlineSeconds: 7200
         template:
           spec:
             restartPolicy: Never
             containers:
               - name: billing
                 image: registry.example.com/billing:1.4.2
   ```

   `concurrencyPolicy` defaults to `Allow`, and without `activeDeadlineSeconds` a hung run under `Forbid` blocks all later ones.

6. **Spread the start.** Avoid minute 0. Dozens of jobs at midnight create their own nightly incident.
7. **Alert on absence** with a dead man's switch: each success pings a monitor that fires when the ping is late.

## Decisions

| Situation | Trigger |
|---|---|
| Already on Kubernetes, minute precision is enough | CronJob |
| Few hosts and a shared database | In-process timer on all of them plus the unique row above |
| Per-customer schedules by the thousand | Table with `next_run_at`, polled with `SKIP LOCKED` |
| Dependencies between tasks | An orchestrator such as Airflow |

## Pitfalls

- **Daylight saving.** A local-time schedule inside the skipped hour may never fire, and one in the repeated hour may fire twice, depending on the scheduler. EventBridge Scheduler skips the first and runs the second once. Use UTC, or keep local jobs out of roughly 01:00 to 03:00.
- **Unsuspending fires at once.** Suspended periods count as missed. With no starting deadline, setting `suspend: false` launches the latest missed run immediately.
- **A starting deadline under 10 seconds** can prevent scheduling entirely, because the controller checks every 10 seconds.
- **Leader election alone does not give exactly-once.** Leadership can change between trigger and completion. The unique key does the real work.
- **Managed schedulers deliver at least once**, so the target must deduplicate too.
- **The timer lives in the web process** and dies with a scale-to-zero or a long deploy.

## Verify

- Start three replicas with the schedule due in one minute. The ledger has one row and the effect occurred once.
- Stop the scheduler across two due times and restart. The outcome matches the written policy.
- Evaluate the next 400 fire times in the configured zone and inspect both clock changes.
- Break the job on purpose. The absence alert arrives before a person would have noticed.

## References

- [Kubernetes CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)
- [EventBridge Scheduler: schedule types and daylight saving](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html)
- [Google SRE Book: distributed periodic scheduling with cron](https://sre.google/sre-book/distributed-periodic-scheduling/)
