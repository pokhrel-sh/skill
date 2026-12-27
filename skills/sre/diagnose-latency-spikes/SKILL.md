---
name: diagnose-latency-spikes
description: Trace sudden or periodic latency spikes in production to their cause using spike shape, telltale durations, queueing signals and per-layer timing. Use when p99 jumps while the median is steady, requests stall for exactly 40 ms, 200 ms, 1 s or 5 s, slowness recurs on a schedule, or every service blames another. Not for steady-state tail analysis; see analyze-tail-latency.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: linux, any
  stage: debug
  level: senior
  environment: production
  tools: tracing backend, ss, nstat, metrics backend
  outputs: spike characterisation, responsible layer, fix and guard
  related: analyze-tail-latency, diagnose-high-cpu-in-production, diagnose-tcp-connection-problems, diagnose-slow-database-in-production, profile-off-cpu-waits
  version: '1.0'
  provenance: original
---

# Diagnose latency spikes

End state: the spike is explained by one mechanism in one layer, reproduced or predicted at least once, and no longer visible in the distribution.

## Workflow

1. **View the distribution, not the average.** A heatmap or bucket counts tell you whether everything shifted (shared resource) or a second hump appeared (a subset hits something). The gap between humps is a measurement.
2. **Match the duration.** Fixed timers leave fingerprints:

   | Extra delay | Likely source |
   |---|---|
   | About 40 ms | Delayed ACK meeting Nagle's algorithm; check `TCP_NODELAY` |
   | Up to 100 ms, stepwise | CFS quota exhausted until the next period |
   | About 200 ms, then doubling | TCP retransmission at the minimum timeout |
   | 1 s, 3 s, 7 s; or 1 s steps on Linux 6.5+ (`tcp_syn_linear_timeouts`) | Lost SYN: full accept queue, firewall or dead host |
   | 5 s or multiples | DNS resolver timeout and moving to the next server |
   | Equals a configured value | Pool wait or client timeout followed by a retry |

3. **Match the timing.** Overlay deploys, cron, backups, checkpoints, compactions, autoscaling, token refresh and garbage collections. A spike on the hour often comes from *other people's* cron on a shared host or database.
4. **Split wait from work.** In one slow trace look for gaps between spans: uninstrumented time is usually waiting for a thread, connection, lock or CPU. If the server's own duration is normal while the client's is long, the delay is in queue or network before your handler.
5. **Check each layer's queue** during the spike:

   ```bash
   nstat -az TcpRetransSegs TcpExtListenDrops TcpExtListenOverflows TcpExtTCPSynRetrans
   ss -ltn          # Recv-Q near Send-Q on a listener means a full accept queue
   cat /proc/pressure/cpu /proc/pressure/io /proc/pressure/memory
   ```

   Also pool wait time, run queue, database lock waits and disk latency.
6. **Capture automatically.** Spikes finish before you log in. Trigger a 10-second profile, thread dump and `ss -s` when p99 passes a threshold, storing it with the timestamp.
7. **Confirm through the mechanism.** Change that one thing on part of the fleet and compare distributions.

## Pitfalls

- **One-minute averages erase a 3-second stall.** Use maximum or high-resolution buckets for the affected window.
- **p99 artefacts.** At 50 requests a minute, p99 is a single request, and a traffic dip can move it with nothing slower. Look at the count over a threshold.
- **Load generators that wait for replies** stop sending during the stall and so record a single slow request instead of hundreds. Use a constant arrival rate.
- **Blaming the slowest span.** It may be the victim of a pause in its caller; process-wide stalls make every concurrent span on that host look slow at once.
- **Fsync coupling.** Synchronous log writes on a disk shared with a backup stall request threads though CPU and network are idle.
- **Fan-out.** With 100 parallel calls, 63% of requests meet at least one p99 event, so a rare backend hiccup becomes a common page delay.

## Verify

- The second hump is gone from the histogram through at least three occurrences of the old period.
- Deliberately recreating the condition (run the backup, force the GC, shrink the pool) no longer yields the spike.
- The mechanism's own signal, such as retransmits, throttled periods or pool wait, now has an alert.

## References

- [The Tail at Scale](https://research.google/pubs/the-tail-at-scale/)
- [Linux pressure stall information](https://docs.kernel.org/accounting/psi.html)
- [resolv.conf(5): timeout and attempts](https://man7.org/linux/man-pages/man5/resolv.conf.5.html)
- [tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html)
