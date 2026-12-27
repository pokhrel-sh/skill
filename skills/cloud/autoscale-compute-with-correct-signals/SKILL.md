---
name: autoscale-compute-with-correct-signals
description: Choose scaling metrics, targets and limits so cloud compute grows before users notice and shrinks without flapping. Use when autoscaling reacts too late, oscillates, never scales in, when queue workers scale on CPU, or when scaling out overloads the database. Not for pod and node autoscaler setup; see autoscale-kubernetes-workloads-and-nodes.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, gcp, azure, autoscaling
  stage: optimize
  level: senior
  environment: cloud
  tools: cloudwatch, load testing tool, cloud cli
  outputs: scaling metric and target, warmup and cooldown settings, load test evidence
  related: autoscale-kubernetes-workloads-and-nodes, forecast-service-capacity, model-capacity-with-queueing-theory, tune-aws-lambda-cold-starts-and-concurrency
  version: '1.0'
  provenance: original
---

# Autoscale compute with correct signals

End state: the metric rises in proportion to load per instance, new capacity is ready before the old is saturated, and the maximum protects what sits behind it.

## Discover

Measure one instance alone: raise load until latency leaves its target, and note which resource or limit gave out. That number is the capacity per instance. Then time a scale-out from metric breach to first served request. If it takes 4 minutes, no reactive policy can absorb a 1-minute spike.

## Decisions

| Workload | Signal | Avoid |
|---|---|---|
| CPU-bound request service | CPU utilisation | - |
| I/O-bound request service | Requests or in-flight requests per instance | CPU, which stays low while threads wait |
| Queue consumers | Backlog per instance, or age of the oldest message | CPU; raw queue length |
| Scheduled or daily pattern | Schedule or predictive scaling, plus a reactive policy | Reactive alone |
| Memory-heavy | Fix the size of the instance | Memory: runtimes rarely give it back, so it never scales in |

A tracking metric must fall when instances are added at constant load. Total requests, total queue depth and latency from a slow database do not.

## Workflow

1. **Compute the queue target**: acceptable latency divided by average processing time. With 10 minutes allowed and 2 seconds per message on one worker, the target is 300 messages per worker. AWS can calculate backlog per instance with metric math, without a custom metric.
2. **Set the target from the saturation test**, minus what arrives during the time to scale. Starting at 50-60% of the measured limit is typical; fast starters can go higher.
3. **Speed up the signal.** EC2 publishes metrics every 5 minutes unless detailed monitoring is on, which alone can explain late reactions.
4. **Set instance warmup** to the measured time to ready. Too short, and half-started instances drag the average down and trigger more; too long, and the policy ignores real load.
5. **Scale out fast, in slowly.** Protect long jobs with scale-in protection or a lifecycle hook.
6. **Choose the maximum from dependencies**: database connections, partner rate limits, subnet addresses, account quota. Alarm when desired equals maximum.
7. **Set the minimum to survive losing a zone**, not to the quiet-hour average.

## Pitfalls

- **Scaling out on latency caused by a dependency makes it worse.** More instances add more connections to the slow database. Pair with load shedding.
- **Several policies on one group**: scale-out happens if any asks, scale-in only if all agree. One stuck metric keeps the fleet large forever.
- **ECS stops scaling in during deployments** but continues to scale out, so a hung deployment looks like a scaling fault.
- **Average hides a hot instance.** With sticky sessions or uneven partitions, the mean is fine while one node burns. Fix the distribution.
- **Scaling from zero needs a metric that exists at zero.** CPU does not. Use queue depth or request count.
- **Kafka consumers cannot exceed the partition count.** Extra instances sit idle.
- **Scale-in kills work** unless SIGTERM drains it. Error spikes ten minutes after a peak are the sign.

## Verify

- Replay a real spike at 1.5 times its size. Latency stays within target and desired capacity settles without crossing back and forth.
- Hold load constant for an hour. The instance count changes at most once.
- Stop the load and time the return to minimum.
- Run predictive scaling in forecast-only mode for two weeks and compare with actual load before enabling it.

## References

- [EC2 target tracking](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html)
- [Scaling on SQS backlog](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-using-sqs-queue.html)
- [Predictive scaling](https://docs.aws.amazon.com/autoscaling/ec2/userguide/predictive-scaling-policy-overview.html)
- [Cloud Run autoscaling](https://docs.cloud.google.com/run/docs/about-instance-autoscaling)
