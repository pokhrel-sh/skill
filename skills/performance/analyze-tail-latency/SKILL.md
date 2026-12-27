---
name: analyze-tail-latency
description: Explain why the slowest one percent of requests are slow and reduce p99 or p99.9 without chasing the average. Use when p50 is fine but p99 is ten times higher, when fan-out services are slower than any of their backends, when load tests and production disagree on the tail, or when considering hedged requests. Not for a sudden live spike; see diagnose-latency-spikes.
license: MIT
metadata:
  subcategory: method
  technologies: any
  stage: debug
  level: senior
  environment: backend service, distributed system
  tools: distributed tracing, histograms, profiler
  outputs: tail cause breakdown, mitigation, before and after percentiles
  related: diagnose-latency-spikes, build-latency-budget-for-request, profile-off-cpu-waits, implement-load-shedding, tune-jvm-garbage-collectors
  version: '1.0'
  provenance: original
---

# Analyze tail latency

Slow requests are a different population, not unlucky members of the main one. Find what they share that fast ones lack.

## Baseline

Record p50, p90, p99, p99.9 and maximum with request counts, at a fixed load. A p99.9 needs at least tens of thousands of requests per window to mean anything: with 1,000 requests it is one sample.

First check the numbers are honest:

- **Coordinated omission.** A closed-loop client that waits for each reply sends nothing during a stall, so one 2 s freeze is recorded once, not as the hundreds of requests that would have hit it. Measure from the intended send time.
- **Averaged percentiles.** The mean of per-host p99s is not a p99 of anything.
- **Queue time excluded.** Server timers usually start after accept and queueing. Compare with the load balancer's figure.

## Workflow

1. **Plot the distribution, not percentiles.** A second hump means a distinct mode (cache miss, retry, cold connection, large tenant). A smooth long tail means queueing or variable work.
2. **Read the values themselves.** Clusters at 40 ms suggest delayed ACK with Nagle, at 200 ms a minimum TCP retransmission timeout on Linux, at 1 s a lost SYN, at 5 s a DNS resolver timeout, and at round numbers your own timeouts and retries.
3. **Compare attributes of slow and fast traces**: tenant, payload size, host, shard, cache state, connection age, attempt number. Rank by over-representation in the slow set.
4. **Plot slow requests against time per host.** Vertical stripes across all requests on one host mean a pause: GC, CPU quota throttling (`nr_throttled` in `cpu.stat`), disk flush or a noisy neighbour.
5. **Split each slow request** into running, runnable, blocked and downstream time. High runnable or pool wait means queueing, so reduce utilisation or variance before optimising code.
6. **Fix the largest group, then re-measure**. Tails shift; the second cause was hidden by the first.

## Decisions

- **Queueing at high utilisation**: add capacity, shed load, or separate slow work into its own pool so that it cannot block fast work.
- **A few heavy inputs**: paginate, cap or make them asynchronous.
- **Random slowness in replicated, idempotent reads**: hedge. Send a second request after about the p95 latency, cancel the loser, and cap hedges at a few percent of traffic. Without the cap, hedging multiplies load exactly when the system is slow.
- **Pauses**: tune the collector or remove the quota that causes throttling.

## Pitfalls

- **Fan-out turns rare into normal.** If each of 100 backends exceeds its p99 1% of the time, 63% of requests that touch all of them wait for at least one such reply. The backend's p99 is your median.
- **More concurrency** often worsens the tail while raising throughput.
- **Sampling traces at the head at 1%** loses nearly every slow one. Keep them with tail-based sampling or latency exemplars.

## Verify

- Same offered load before and after: p99 and p99.9 fall, p50 and error rate do not rise, and the shape of the histogram has lost the targeted hump.
- The share of slow requests carrying the suspect attribute returns to its share of traffic.
- Results hold for at least a full day, covering batch jobs and backups.
- With one replica artificially slowed by 500 ms, the user-visible p99 stays within target.

## References

- [The Tail at Scale (Dean and Barroso)](https://research.google/pubs/the-tail-at-scale/)
- [HdrHistogram: coordinated omission correction](https://github.com/HdrHistogram/HdrHistogram)
- [wrk2: constant throughput and correct latency recording](https://github.com/giltene/wrk2)
