---
name: tune-aws-lambda-cold-starts-and-concurrency
description: Reduce AWS Lambda cold start latency and set reserved, provisioned and event source concurrency correctly. Use when p99 spikes after idle periods or deploys, on "Rate Exceeded" or TooManyRequestsException throttles, when one function starves others, or when Lambda overwhelms a database. Not for deciding whether to go serverless; see design-serverless-application-architecture.
license: MIT
metadata:
  subcategory: aws
  technologies: aws, aws lambda
  stage: optimize
  level: mid
  environment: aws lambda
  tools: aws cli, cloudwatch logs insights
  outputs: cold start breakdown, memory setting, concurrency configuration
  related: design-serverless-application-architecture, reduce-server-startup-time, autoscale-compute-with-correct-signals, build-idempotent-message-consumers
  version: '1.0'
  provenance: original
---

# Tune AWS Lambda cold starts and concurrency

End state: you know what share of requests start cold and what the init time is spent on, and each function has a concurrency setting chosen for a stated reason.

## Discover

Measure before paying for anything. `@initDuration` exists only on cold invocations:

```text
filter @type = "REPORT"
| stats count(*) as total, count(@initDuration) as cold,
        pct(@initDuration, 95) as p95_init, pct(@duration, 95) as p95_run
  by bin(1h)
```

If cold starts are well under 1% and the p99 is still bad, the problem is in the handler or a downstream call.

## Workflow

1. **Shrink init.** Load fewer modules, import SDK clients individually, bundle and tree-shake, and move rarely used imports into the branch that needs them. Keep clients and connection pools at module scope so warm calls reuse them.
2. **Raise memory and re-measure.** CPU scales with memory and reaches one full vCPU at 1,769 MB, so a CPU-bound init at 256 MB runs on a sliver of a core. Test 512, 1024 and 1769 and compare duration multiplied by memory. The larger size is sometimes cheaper.
3. **Try SnapStart** on Java 11+, Python 3.12+ or .NET 8+ managed runtimes. Node.js and Ruby are not supported, nor is combining it with provisioned concurrency, EFS or more than 512 MB of `/tmp`. Anything unique created during init (random seeds, IDs, connections) is cloned into every environment, so recreate it after restore.
4. **Use provisioned concurrency** when a user-facing path still misses its target. It attaches to a version or alias, never `$LATEST`, and callers must invoke that alias. Scale it on a schedule or on its utilisation.
5. **Set the concurrency controls deliberately.**

   | Setting | What it really does |
   |---|---|
   | Reserved concurrency | Guarantees *and* caps the function, and removes that amount from the shared pool |
   | Provisioned concurrency | Keeps environments initialised; overflow still starts cold |
   | SQS maximum concurrency | Limits how fast the event source feeds the function |

## Pitfalls

- **Throttling an SQS consumer with reserved concurrency sends good messages to the dead-letter queue.** Throttled batches return to the queue and use up `maxReceiveCount`. Use the event source's maximum concurrency instead.
- **429 below the concurrency limit** comes from the request rate cap, which is 10 times the concurrency. Functions that finish in under 100 ms reach it first.
- **Bursts have a ramp**: each function gains at most 1,000 environments every 10 seconds, whatever the account quota.
- **Init has its own 10-second limit.** When it is exceeded, Lambda runs init again inside the first invocation under the function timeout. The symptom is one very long request, not an init error.
- **A crash or timeout resets the environment.** The next call pays a "suppressed init" that no log line labels; only a longer billed duration hints at it.
- **Ping-based warmers keep one environment warm.** The second concurrent request still starts cold.
- **Database connections multiply by concurrency.** Cap concurrency to what the database accepts, or put a proxy in front.

## Verify

- Publish a version to force cold starts, send a concurrent burst, and compare `p95_init` with the baseline.
- Chart `ProvisionedConcurrencySpilloverInvocations`. A steady non-zero value means the setting is too low or callers bypass the alias.
- Alarm on `Throttles` per function and on `ClaimedAccountConcurrency` against the account quota.

## References

- [Lambda execution environment lifecycle](https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtime-environment.html)
- [Lambda concurrency](https://docs.aws.amazon.com/lambda/latest/dg/lambda-concurrency.html)
- [SnapStart](https://docs.aws.amazon.com/lambda/latest/dg/snapstart.html)
- [SQS event source scaling](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-scaling.html)
