---
name: simulate-queues-and-service-systems
description: Simulate call centres, clinics, checkouts and server pools with realistic arrivals, abandonment and valid confidence intervals. Use when formulas do not cover priorities, skills or time-varying load, when waits from one long run have suspiciously tight error bars, when staffing by average load fails at the peak, or when a run length must be chosen. Not for closed-form sizing, see model-capacity-with-queueing-theory.
license: MIT
metadata:
  subcategory: applied
  technologies: python, simpy
  stage: design
  level: mid
  environment: any
  tools: simpy, numpy
  outputs: service model, staffing curve, run-length plan, interval estimates
  related: model-capacity-with-queueing-theory, build-discrete-event-simulation, reduce-monte-carlo-variance, simulate-logistics-networks, forecast-service-capacity
  version: '1.0'
  provenance: original
---

# Simulate queues and service systems

End state: waiting-time percentiles with intervals that truly cover, from arrivals and patience fitted to data, checked against the nearest solvable queue.

## Workflow

1. **Fit inputs without the common contaminations.**
   - Arrivals: use offered attempts, including blocked and abandoned ones. Completed counts cap at capacity.
   - Service: handling time only. Timestamps from ticket opened to closed include waiting.
   - Patience: customers who were served give only a lower bound. Use a censored (Kaplan-Meier) estimate; averaging the waits of those who left understates patience.
2. **Generate time-varying arrivals by thinning.** Draw at the maximum rate, and keep each with probability `rate(t) / rate_max`:

   ```python
   def arrivals(rng, rate, rate_max, horizon):
       t = 0.0
       while True:
           t += rng.exponential(1 / rate_max)
           if t > horizon:
               return
           if rng.random() < rate(t) / rate_max:
               yield t
   ```

   Drawing the next gap from the *current* rate skips over surges. With a rate of 0.1 that jumps to 10 halfway through a 10-unit window, that shortcut generated 11 arrivals on average, against 50.5 expected.
3. **Decide between terminating and steady state.** A clinic day opens empty and closes: run many independent days. A round-the-clock service needs warm-up removal and long runs.
4. **Plan the length.** For M/M/1-like systems the run needed for relative half-width `e` on mean number in system is about `z² * 2(1+rho) / (rho * (1-rho)² * e²)` mean service times. At 90% load and 5%, that is roughly 650,000. Heavily loaded systems need far longer runs than intuition says.
5. **Report the percentile that matters** (for example, the share answered in 20 s), plus abandonment. Improving one can worsen the other.
6. **Sweep staff around offered load plus a square-root margin**, `a + b*sqrt(a)`, instead of around a utilisation target.

## Pitfalls

- **Intervals from individual waits.** Successive waits are strongly correlated. At 90% load with 20,000 customers per run, the textbook 95% interval covered the true mean in only 11% of 400 runs; 20 batch means raised that to 90%. Use replications or long batches.
- **Averages hide peaks.** A day at 70% mean utilisation can spend two hours above 100%, and the backlog outlives the peak. Plot by interval.
- **Agents are not always available.** Breaks, wrap-up and meetings (shrinkage) are typically a large fraction. Model schedules, not headcount.
- **Percentiles averaged across replications or intervals** are not the percentile of the pooled waits. Choose the definition and state it.
- **Priority queues need a policy for work in progress.** Preemptive-resume, preemptive-restart and non-preemptive give very different low-priority waits.
- **Retries.** Abandoned callers who redial inflate arrivals precisely when the system is worst. Without this loop the model recovers from overload faster than reality.

## Verify

- **M/M/c**: with offered load 8 and 10 servers, the probability of waiting is 0.409 (Erlang C), and the mean wait is that divided by `c*mu - lambda`.
- **M/G/1**: mean queue wait `rho/(1-rho) * (1+cv²)/2 * mean service`. Constant service halves the exponential case exactly.
- **No waiting room**: the blocked fraction depends on the service distribution only through its mean (Erlang B). Change exponential to constant service and it must not move.
- **Work conservation**: any order that ignores job size leaves the mean wait unchanged, so first-come and last-come non-preemptive averages agree while their tails differ.
- Busy servers average `lambda_served * mean service`, computed from separate counters.

## References

- [SciPy Poisson and Erlang-related distributions](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.poisson.html)
- [SimPy bank reneging example](https://simpy.readthedocs.io/en/latest/examples/bank_renege.html)
