---
name: run-soak-tests
description: Hold steady load for hours or days to expose leaks, exhaustion, log growth and time-based failures that short tests miss. Use when services degrade after days of uptime, when restarts fix mysterious slowness, before shipping software that runs unattended, or when validating a leak fix. Not for finding maximum throughput; see find-breaking-point-with-stress-tests.
license: MIT
metadata:
  subcategory: load
  technologies: any
  stage: test
  level: mid
  environment: staging
  tools: load generator, metrics store
  outputs: soak plan, slope report, time-to-exhaustion estimate
  related: profile-heap-growth, find-breaking-point-with-stress-tests, design-realistic-load-tests, diagnose-unexplained-memory-growth
  version: '1.0'
  provenance: original
---

# Run soak tests

You are looking for slopes, not failures. A test that ends without a crash but with file descriptors rising by 40 an hour has failed.

## Baseline

Soak the current release first with the same plan. Without its slopes, a small rise in the candidate cannot be judged new or old.

## Workflow

1. **Choose the duration from the slowest cycle** the system contains, and cover at least two of them. List them: access-token and certificate renewal, DNS and cache TTLs, pooled connection lifetime, log rotation, nightly jobs, compaction, partition creation, counters that wrap.
2. **Shorten the cycles rather than lengthening the test.** Set token lifetime to ten minutes and rotate logs hourly in the soak environment. A weekend then covers months of renewals.
3. **Load at 50 to 70% of the knee** with the production mix, including errors, slow clients, disconnects and reconnects. Leaks usually sit on failure paths that a clean load never enters.
4. **Leave some quiet periods.** Idle timeouts, scale-down and pool shrinking break only when traffic stops.
5. **Record per process, every minute**:

   ```bash
   ls /proc/$PID/fd | wc -l
   grep -E 'VmRSS|Threads' /proc/$PID/status
   ss -s
   df --output=pcent,ipcent "$DATA_DIR"
   ```

   Add live heap after collection, pool sizes, queue depths, temp file count, table and index sizes, and p99.
6. **Fit a line after warm-up**, ignoring the first hour or two, and extrapolate: hours until the limit is (limit minus current) divided by slope.
7. **Do not restart anything** during the run. Disable automatic restarts, or count them as failures; they hide exactly what you seek.

## Decisions

- **Pass** when each slope is flat within noise, or its time to exhaustion exceeds the longest expected uptime by about ten times.
- **Investigate** any rise proportional to requests, however small. Production may have 50 times the traffic.
- **Per release or periodically**: run a short soak with shortened cycles on every release candidate, and a multi-day one after runtime, driver or framework upgrades.

## Pitfalls

- **Test data that grows** slows queries legitimately. Delete at the rate you create, or report it separately from leaks.
- **Sawtooth memory** hides a trend. Fit the line to the minima after each full collection.
- **Metrics retention or downsampling** shorter than the test loses its beginning.
- **Staging resets**: nightly redeploys or database refreshes silently end the soak. Check uptime at the end.
- **Average latency** stays flat while a slowly growing scan raises only p99.9.

## Verify

- Plant a known leak (one unclosed descriptor per 1,000 requests) and confirm that the report flags it with a correct exhaustion estimate.
- Process start time predates the test on every instance when it finishes.
- p99 in the last hour equals p99 in the second hour, at the same rate.
- Each scheduled cycle appears in the logs at least twice.
- Slopes before and after a fix are listed next to each other in the release notes.

## References

- [k6: soak testing](https://grafana.com/docs/k6/latest/testing-guides/test-types/soak-testing/)
- [Linux /proc documentation](https://docs.kernel.org/filesystems/proc.html)
- [Google SRE book: testing for reliability](https://sre.google/sre-book/testing-reliability/)
