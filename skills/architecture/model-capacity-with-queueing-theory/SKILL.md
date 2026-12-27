---
name: model-capacity-with-queueing-theory
description: Calculate worker counts, pool sizes and expected waiting time from arrival rate and service time, using Little's law and Erlang C. Use when sizing thread pools, connection pools, consumers or replicas, when latency explodes at 80% utilisation, when choosing an autoscaling target, or when asked how many workers are needed for a p99 goal. Not for growth forecasting over months; see forecast-service-capacity.
license: MIT
metadata:
  subcategory: scale
  technologies: any, python
  stage: design
  level: senior
  environment: any
  tools: python
  outputs: capacity model, worker count with predicted wait, utilisation target, validation against measurements
  related: forecast-service-capacity, find-breaking-point-with-stress-tests, analyze-tail-latency, autoscale-compute-with-correct-signals, implement-load-shedding
  version: '1.0'
  provenance: original
---

# Model capacity with queueing theory

End state: a worker count justified by a predicted waiting time, a utilisation limit derived from it, and a comparison with measured waiting that shows whether the model fits.

## Workflow

1. **Name the constrained resource.** Each pool is its own queue: threads, database connections, GPU slots, a lock. Model the one with waiters, not the whole service.
2. **Measure three inputs at peak minute, not per day:**
   - Arrival rate of attempts, including those rejected or retried.
   - Service time: how long the resource is *held*, without waiting for it. Taking it from request latency under load already includes queueing and overestimates badly.
   - Variability: variance divided by mean squared, for service times (`Cs2`) and gaps between arrivals (`Ca2`). 1 means exponential, 0 constant. A mix of 5 ms and 2 s requests easily exceeds 4.
3. **Get offered load with Little's law**: busy workers = rate x service time. 180/s x 40 ms = 7.2, so 8 is the minimum for stability and says nothing about latency.
4. **Compute waiting** with the bundled `scripts/queue_model.py`:

   ```bash
   python3 scripts/queue_model.py --rate 180 --service-ms 40 --servers 8,9,10,12
   ```

   ```text
   workers   util  P(wait)  mean wait   p95 wait   p99 wait
         8    90%    70.2%     35.1ms    132.1ms    212.5ms
         9    80%    43.2%      9.6ms     47.9ms     83.7ms
        10    72%    25.4%      3.6ms     23.2ms     46.2ms
        12    60%     7.5%      0.6ms      3.3ms     16.8ms
   ```

   One extra worker cuts the p99 wait by more than half. `--p99-wait-ms 50 --cs2 4` searches for the smallest count instead.
5. **Add failure headroom afterwards**: the remaining workers must meet the target when a zone or one deploy batch is missing.
6. **Bound the queue.** Longest useful queue = acceptable wait x throughput. Anything longer serves requests whose callers have given up. Reject beyond it.

## Rules the model gives

- **Pool size changes the safe utilisation.** At 90%, one worker with 10 ms jobs has a mean wait of 90 ms, 10 workers 6.7 ms, and 100 workers 0.2 ms. A single "70% CPU" target wastes large pools and overloads tiny ones.
- **One shared queue beats a queue per worker** at equal capacity, because no worker idles while others have a backlog. The exception is mixing long and short jobs: give the long ones their own pool.
- **Waiting scales with variability.** Halving the variance of job size can help as much as adding machines. Split or cap the giant jobs.

## Pitfalls

- **More connections do not add capacity** if the database is the server. Its service time rises with concurrency, so the formula's constant service time no longer holds. Find the throughput peak by load test and size the pool below it.
- **Retries change the arrival rate** precisely when the system is slow. Beyond saturation the steady-state formula has no answer; that region needs load shedding.
- **Correlated arrivals**, such as cron at minute zero, violate the assumption of independence. Simulate, or spread them.
- **CPU utilisation averaged over a minute** hides seconds at 100%. Queue delay, not CPU, is the direct signal.
- **The non-exponential result is an approximation**, most reliable at high load, and tail figures are rougher than means.

## Verify

- Compare predicted and measured wait at three load levels. If the measured figure exceeds twice the prediction, service time was measured wrongly or the bottleneck is elsewhere.
- Check Little's law on live data: average in flight must equal throughput x average latency. A mismatch means one of the metrics is defined differently than you think.
- Remove one worker in a load test, and see whether latency moves to the row above in the table.

## References

- [M/M/c queue and the Erlang C formula](https://en.wikipedia.org/wiki/M/M/c_queue)
- [Kingman's formula](https://en.wikipedia.org/wiki/Kingman%27s_formula)
- [The Tail at Scale](https://research.google/pubs/the-tail-at-scale/)
