---
name: detect-performance-regressions-in-ci
description: Catch slowdowns in pull requests or on the main branch without drowning the team in false alarms from noisy runners. Use when CI benchmarks flake, when regressions are found weeks after merge, when choosing between instruction counts and wall time, or when bisecting which commit made a service slower. Not for writing the benchmark itself; see design-trustworthy-benchmarks.
license: MIT
metadata:
  subcategory: method
  technologies: github-actions, cachegrind, benchstat
  stage: test
  level: senior
  environment: ci
  tools: benchstat, cachegrind, perf, git bisect
  outputs: CI job, alert rule, bisect procedure
  related: design-trustworthy-benchmarks, establish-performance-baselines, set-performance-budgets, implement-canary-analysis
  version: '1.0'
  provenance: original
---

# Detect performance regressions in CI

Split detection into two layers: a cheap deterministic gate on each pull request, and a statistical watch on the main branch. A single timing threshold on shared runners does neither job.

## Baseline

For two weeks, run the suite on unchanged main several times a day and store every result. This gives the coefficient of variation per benchmark and predicts the false alarm rate before anyone sees an alert.

## Decisions

| Signal | Noise on shared runners | Use for |
|---|---|---|
| Instructions executed | Usually well under 1% | Pull request gate on CPU-bound code |
| Allocations, bytes, query count | Near zero | Pull request gate |
| Wall time, base and head interleaved on one runner | A few percent | Pull request comment, larger effects |
| Wall time on dedicated hardware | Low | Main branch trend |
| Production latency by version | Real | Final word, at the canary stage |

Instruction counts miss cache misses, I/O, lock waits and SIMD down-clocking. Vectorising can raise speed while barely moving the count. Never let them be the only layer.

## Workflow

1. **Gate on counts**:

   ```bash
   valgrind --tool=cachegrind --cache-sim=no --cachegrind-out-file=head.cg ./bench --one-iteration
   cg_annotate head.cg | head -20
   ```

   Fix hash seeds, thread counts and address-space randomisation (`setarch -R`), or counts vary as well.
2. **Compare within the job.** Build base and head in the same workflow run and alternate them. Never compare with a number stored from another runner; CPU models differ between machines of the same label.
3. **Require effect size and significance together**, for example benchstat's p below 0.01 and a median change above 5%. With 200 benchmarks at p below 0.05, ten false alarms per run are expected by chance alone.
4. **On main, detect steps in the series**, not single points. Compare a window before each commit with a window after it, or use change-point detection. This finds 2% shifts that no single run could prove, and catches creep.
5. **Bisect automatically**: `git bisect run ./check_perf.sh`, where the script runs several repetitions, exits 1 when slower, 0 when not, and 125 when the build fails.
6. **Route the alert to the commit's author** with a differential profile attached. An alert without a suspect is closed unread.

## Pitfalls

- **A rolling baseline that includes the regression** forgives it after a few days. Pin the baseline to an accepted commit and move it deliberately.
- **Compiler, runtime or image updates** shift everything at once. Many benchmarks moving together points to the toolchain, so check the environment before the code.
- **Benchmarks nobody owns** decay. Delete those that have not influenced a decision within a year.
- **Rerun until green** turns a real 4% loss into a pass. Record every attempt.
- **Pull request jobs from forks** on self-hosted benchmark hardware execute untrusted code on that machine.

## Verify

- Seed the pipeline with a deliberate 10% regression and with a no-op change. The first is flagged, the second is not, on at least 20 tries each.
- Track precision monthly: alerts that led to a fix or an accepted trade-off, divided by all alerts. Below about half, tighten.
- Replay three past regressions from history and confirm that each would have been caught, and by which layer.
- Each confirmed alert closes with before and after numbers from the same job.

## References

- [Cachegrind manual](https://valgrind.org/docs/manual/cg-manual.html)
- [git bisect run](https://git-scm.com/docs/git-bisect#_bisect_run)
- [The Use of Change Point Detection to Identify Software Performance Regressions (Daly et al.)](https://arxiv.org/abs/2003.00584)
