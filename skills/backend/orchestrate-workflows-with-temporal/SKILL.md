---
name: orchestrate-workflows-with-temporal
description: Build durable multi-step processes on Temporal with correct activity timeouts, deterministic workflow code, bounded history and safe versioning. Use when a workflow hangs in Running, when "non-determinism error" appears after a deploy, when history approaches 51,200 events, or when choosing retries, signals and Continue-As-New. Not for single fire-and-forget jobs; see build-reliable-background-jobs.
license: MIT
metadata:
  subcategory: async
  technologies: temporal, python
  stage: implement
  level: senior
  environment: backend service
  tools: temporal cli
  outputs: workflow and activity code, replay test, deployment procedure
  related: design-saga-compensations, build-reliable-background-jobs, design-idempotent-distributed-operations, model-state-machines-explicitly
  version: '1.0'
  provenance: original
---

# Orchestrate workflows with Temporal

End state: a process survives worker crashes and deploys, every external effect is an idempotent activity with an explicit time limit, and old executions replay cleanly against new code.

## Workflow

1. **Choose the workflow ID from the business key** (`refund-ORDER_ID`). The server then rejects a second concurrent start. Protection against a *closed* duplicate depends on the reuse policy and lasts only for the namespace retention period.
2. **Set `start_to_close_timeout` on every activity**, longer than its slowest legitimate attempt. The server cannot see that a worker died; this timer is what triggers the retry. For anything running over about a minute, also heartbeat with a `heartbeat_timeout`, or a crash is noticed only when the long timer ends. Cancellation also reaches an activity through its heartbeat.
3. **Bound retries on purpose.** The default policy retries forever, backing off to 100 seconds. Mark validation and declined-payment errors non-retryable, and cap the rest with `schedule_to_close_timeout`.

   ```python
   await workflow.execute_activity(
       charge_card,
       ChargeInput(order_id=order_id, idempotency_key=f"{workflow.info().workflow_id}:charge"),
       start_to_close_timeout=timedelta(seconds=30),
       schedule_to_close_timeout=timedelta(hours=1),
       retry_policy=RetryPolicy(non_retryable_error_types=["CardDeclined"]),
   )
   ```

4. **Pass references, not documents.** One payload is limited to 2 MB, and each input and result is stored in history.
5. **Continue-As-New** in loops and long-lived entities when `workflow.info().is_continue_as_new_suggested()` is true. Drain received signals first, since unhandled ones do not move to the new run.
6. **Add a replay test to CI** using histories exported from production:

   ```bash
   temporal workflow show --workflow-id "$WORKFLOW_ID" --output json > tests/histories/refund.json
   ```

   Feed them to the SDK's `Replayer`. This catches incompatible edits that ordinary unit tests pass.
7. **Deploy with Worker Versioning** (self-hosted server 1.29.1 or later):

   ```bash
   temporal worker deployment set-ramping-version \
     --deployment-name "$DEPLOYMENT" --build-id "$BUILD_ID" --percentage 10
   ```

   Keep old workers running until their version reports as drained.

## Decisions

| Execution lifetime | Versioning behaviour |
|---|---|
| Finishes before the next deploy | Pinned; no patches needed |
| Spans several deploys | Auto-upgrade, with `workflow.patched()` around changed steps |
| Weeks to years, uses Continue-As-New | Pinned, upgrading at the Continue-As-New boundary |

## Pitfalls

- **A bug in workflow code does not fail the workflow.** In Python, an ordinary exception such as `KeyError` fails the workflow *task*, which is retried indefinitely, so the execution shows Running with no progress. Look for repeated `WorkflowTaskFailed` events. Raise `ApplicationError` to end it.
- **At 51,200 events or 50 MB the server terminates the execution.** Compensation code does not run. Warnings begin at 10,240 events.
- **More than 2,000 pending activities** or child workflows is refused. Fan out in batches or through child workflows.
- **Signals are capped at 10,000 per execution on Temporal Cloud**, so an event-per-signal entity needs batching.
- **Clocks, randomness, environment variables and network calls** in workflow code break replay. Use `workflow.now()` and activities.
- **Reordering two activities is a breaking change**, even when both still exist.

## Verify

- Kill the worker in the middle of an activity; it retries after the timeout and the provider records one effect.
- Run the time-skipping test environment across a 30-day timer.
- Replay a set of recent production histories against the release candidate, with zero non-determinism errors.
- Alert on workflow task failures and on `temporal_activity_schedule_to_start_latency`, which rises when workers fall behind.

## References

- [Detecting activity failures](https://docs.temporal.io/encyclopedia/detecting-activity-failures)
- [Worker Versioning](https://docs.temporal.io/production-deployment/worker-deployments/worker-versioning)
- [Temporal Service default limits](https://docs.temporal.io/self-hosted-guide/defaults)
- [Workflow ID reuse and conflict policies](https://docs.temporal.io/workflow-execution/workflowid-runid)
