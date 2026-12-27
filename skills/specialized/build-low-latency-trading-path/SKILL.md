---
name: build-low-latency-trading-path
description: Build a market-data-to-order path with predictable microsecond latency, sequenced state, hardware timestamps and pre-trade risk checks. Use when median latency is good but tail spikes lose fills, order books drift from the exchange, warm-up trades are slow, or a strategy sends runaway orders. Not for the network stack bypass itself; see use-kernel-bypass-networking.
license: MIT
metadata:
  subcategory: low-latency
  technologies: c++, linux, fix, itch
  stage: implement
  level: staff
  environment: linux on dedicated hardware
  tools: perf, hardware timestamping nic
  outputs: tick-to-trade pipeline, latency histogram, risk gate, replay harness
  related: use-kernel-bypass-networking, synchronize-clocks-with-ptp, implement-lock-free-queues, optimize-cpp-cache-locality, analyze-tail-latency
  version: '1.0'
  provenance: original
---

# Build a low-latency trading path

End state: wire-to-wire latency is measured by hardware at the 99.9th percentile under replayed peak load, any day can be replayed to identical decisions, and no order bypasses the risk gate.

## Workflow

1. **Measure at the wire.** Timestamp the inbound packet and the outbound order at the NIC or by an optical tap. Software timers omit the kernel, the driver and queueing, which is where spikes live.
2. **Build the replay harness first.** Feed captured packets with the original spacing, including the opening and a news burst. Average load reveals nothing about the tail.
3. **Keep the hot path to one thread** where possible: receive, update the book, decide, check risk, send. Each hand-off between cores costs a cache-line transfer and one more chance to be descheduled.
4. **Move everything else off it**: logging as binary records through a single-producer ring, persistence, metrics.
5. **Isolate the core**: `isolcpus` or cpusets, `nohz_full`, `rcu_nocbs`, IRQs steered elsewhere, busy polling, and deep C-states disabled. Fix the frequency. Check for firmware interrupts (SMIs) with `hwlatdetect`.
6. **Avoid allocation, locks, system calls and page faults** after start. Preallocate, pre-fault, use huge pages, and `mlockall`.
7. **Keep the path warm.** Orders are rare, so their code and branch history are cold. Run the complete send path regularly with a flag that stops at the last step, without making a different branch in the hot code.

## Book correctness

- Apply updates by sequence number. On a gap, mark the book invalid, stop quoting, recover from the retransmission service or snapshot, then replay the buffered messages.
- Arbitrate the redundant A and B feeds by taking the first copy of each sequence number.
- Prices are integers in ticks. Tick size may depend on price band and date.

## Risk gate

- US broker-dealers with market access must have pre-trade controls under SEC Rule 15c3-5; EU algorithmic trading firms have comparable duties under MiFID II RTS 6. Have compliance approve the limits.
- Check inline: order size, notional, price collar, position including open orders, message rate, duplicates.
- A kill switch cancels open orders through a separate path, and is tested on a schedule.
- On session loss, know whether the venue cancels on disconnect. If unsure, treat your orders as live.

## Pitfalls

- Coordinated omission: a load generator that waits for the previous reply hides queues. Send on the recorded schedule.
- `std::vector` growth, first-use static initialisation, lazy symbol binding and exceptions all appear as single spikes. Link with `-Wl,-z,now`.
- Hyper-threaded siblings share caches and execution ports. Leave the sibling of a hot core idle.
- Denormal floating-point values slow arithmetic sharply; set flush-to-zero on that thread.
- `rdtsc` on different sockets or with a changing frequency misleads unless the TSC is invariant.
- NUMA: the NIC, its interrupts, the memory and the thread belong on the same node.

## Verify

- Publish histograms, not averages: p50, p99, p99.9 and maximum per replay, compared per commit.
- Correlate each outlier with a trace of scheduler and IRQ events on that core. The hot core shows zero context switches during the session.
- Replaying one day twice produces byte-identical orders.
- In simulation, make the strategy send in a loop. The gate stops it within the configured count.

## References

- [SEC Rule 15c3-5, market access](https://www.law.cornell.edu/cfr/text/17/240.15c3-5)
- [Linux full dynticks and CPU isolation](https://docs.kernel.org/timers/no_hz.html)
- [Kernel hardware latency detector](https://docs.kernel.org/trace/hwlat_detector.html)
