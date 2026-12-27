---
name: forecast-service-capacity
description: Forecast when a service runs out of capacity by finding its binding constraint, the load-to-resource relationship and failure headroom, then converting that to order dates. Use when planning for a launch or seasonal peak, when autoscaling hits a ceiling, or when someone asks "how much traffic can we take". Not for queueing maths itself; see model-capacity-with-queueing-theory.
license: MIT
metadata:
  subcategory: objectives
  technologies: prometheus, any
  stage: discover
  level: senior
  environment: production services
  tools: metrics backend, load testing tool
  outputs: capacity model, headroom table, scaling actions with dates
  related: model-capacity-with-queueing-theory, design-realistic-load-tests, autoscale-kubernetes-workloads-and-nodes, plan-scaling-from-hundreds-to-millions
  version: '1.0'
  provenance: original
---

# Forecast service capacity

End state: for each tier, a measured maximum safe load per unit, the date demand crosses it with one failure domain missing, and an action whose lead time ends before that date.

## Workflow

1. **Express demand in a business unit** (orders per minute, active users), then measure how many requests, queries and bytes each unit causes. CPU trends alone hide a release that doubled queries per order.
2. **Find the binding constraint per tier.** It is often not CPU. Check the limits that end abruptly:

   - database `max_connections` and pool size multiplied by the *maximum* replica count, not the current one
   - cloud quotas: vCPU per region, IPs left in the subnet, load balancer targets, API rate limits
   - disk IOPS or throughput running on burst credits, which look healthy until the credits end
   - a single partition, shard or leader that cannot scale out
   - third-party API quota

3. **Measure capacity per unit** by raising load on one instance until latency leaves the SLO, not until it crashes. Weighting one production instance higher at the load balancer gives more honest numbers than a synthetic test because the request mix and cache state are real.
4. **Regress resource against load** across a month of samples. If the intercept is large, scaling in saves little; if the slope bends upward, contention has begun and linear extrapolation is wrong.
5. **Forecast from peaks.** Use the weekly maximum of the 5-minute rate, at least 13 weeks of history, and add known events separately from organic growth.

   ```promql
   max_over_time(sum(rate(orders_created_total[5m]))[7d:5m])
   ```

6. **Subtract failure headroom.** With N equal zones, normal peak utilisation must stay below `(N-1)/N` of the safe maximum: about 66% with three zones and 50% with two. Take the deploy surge out as well if rollouts happen at peak.
7. **Turn it into dates.** Crossing date minus lead time (quota increase, reserved purchase, resharding project) is when work starts. Resharding is usually the longest item and the one nobody schedules.

## Pitfalls

- **`predict_linear` on a sawtooth.** It fits a straight line through daily cycles, so the answer flips with the time of day you ask. It suits steadily filling disks, not traffic.
- **CPU at 60% read as 40% free.** Hyperthreads share a core, so the second half of reported CPU often buys far less than the first. Measure throughput at the target rather than scaling the percentage.
- **Averages across a fleet** conceal the hot shard that will fail first. Forecast the maximum shard.
- **Cache-warm figures.** After a cache flush or region failover the database sees the miss traffic. Check that it survives a hit rate of zero, or that you can ramp traffic slowly.
- **Autoscaler as the plan.** It cannot exceed `maxReplicas`, node quota or database connections, and it reacts minutes after a spike that lasts seconds.

## Verify

- Backtest: build the model from data ending 8 weeks ago and compare its prediction with last week's peak. Report the error with the forecast.
- Load-test the whole path to forecast peak plus headroom, with one zone drained.
- Confirm quota values from the provider's API, not from a wiki page.
- Re-run the per-unit measurement after major releases, since the coefficient drifts silently.

## References

- [Google SRE Workbook: Managing load](https://sre.google/workbook/managing-load/)
- [Google SRE Book: Capacity planning in software engineering at SRE](https://sre.google/sre-book/software-engineering-in-sre/)
