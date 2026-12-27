---
name: measure-network-throughput-and-loss
description: Measure capacity, packet loss, jitter and latency under load with iperf3, mtr and networkQuality so the numbers can be defended. Use when accepting a new link or VPN, when a speed test disagrees with real transfers, when calls stutter only while something uploads, or when someone asks for a before-and-after comparison. Not for fixing slow single flows; see tune-tcp-for-high-latency-links.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: iperf3, tcp, udp
  stage: test
  level: mid
  environment: any
  tools: iperf3, mtr, networkQuality, ping, tc
  outputs: repeatable test script, results table with conditions, pass or fail against a target
  related: tune-tcp-for-high-latency-links, investigate-intermittent-network-problems, forecast-service-capacity
  version: '1.0'
  provenance: original
---

# Measure network throughput and loss

End state: a table of results in both directions, with stated conditions, that another person can reproduce and that separates the path's limits from the test hosts'.

## Workflow

1. **Get permission and a window.** These tests saturate links and cost money on metered cloud egress.
2. **Prove the hosts first.** Run `iperf3 -c 127.0.0.1` on each. If loopback is not well above the link rate, the CPU is the limit. Watch per-core load, because one full core caps a stream.
3. **Measure idle latency**: `ping -c 100 HOST`, keeping minimum, average and maximum.
4. **Measure TCP capacity**, both directions, discarding slow start:

   ```bash
   iperf3 -s                                       # on the server; serves one test at a time
   iperf3 -c "$HOST" -t 30 -O 3 -P 4 --json > up.json
   iperf3 -c "$HOST" -t 30 -O 3 -P 4 -R --json > down.json
   ```

   Also run with `-P 1`. If one stream gets much less than four, the path has a per-flow limit.
5. **Measure UDP loss at a chosen rate.** The default target is only 1 Mbit/s, so always set `-b`:

   ```bash
   iperf3 -c "$HOST" -u -b 50M -l 1200 -t 60 --get-server-output
   ```

   Raise the rate in steps. The useful result is the highest rate with loss under your target, not the loss at full blast. `-l 1200` avoids IP fragmentation, which multiplies apparent loss.
6. **Measure latency under load.** Ping during step 4. An increase of more than about 100 ms over idle is bufferbloat, and explains bad calls on a "fast" link. macOS has this built in: `networkQuality -v` reports responsiveness in round trips per minute, and `-s` tests each direction separately.
7. **Repeat** at least five times, at quiet and busy hours, and report the median and the range.

## Decisions

- **Expected TCP goodput** on 1 Gbit/s Ethernet with 1,500-byte frames is about 940 Mbit/s. That result is a full pass, not 6% missing.
- **Loss budget by use:** a single long-distance TCP flow suffers from 0.01%. Its ceiling is roughly 1.22 × MSS / (RTT × √loss), so at 80 ms and 0.01% that is around 18 Mbit/s for loss-based congestion control. Voice copes with about 1% if it is not bursty.
- **Policer or shaper?** A policer shows a burst at full speed, then a steady rate with loss. A shaper shows a steady rate with rising delay and little loss.

## Pitfalls

- **Browser speed tests use many parallel connections to a nearby server.** They measure the access link, not the route to your data centre.
- **`-R` matters.** Direction asymmetry is common, and by default only client-to-server is tested.
- **iperf3 before 3.16 runs all streams on one thread**, so `-P 8` does not use eight cores. Check `iperf3 --version` on both ends.
- **Sender-reported rates mislead.** Data in socket buffers counts as sent. Quote the receiver line.
- **UDP loss at the receiver's socket is not path loss.** Compare with the receiving host's UDP buffer error counter, and raise `-w` if it climbs.
- **Cloud instances have burst credits.** A 30 s test may show several times the sustained rate; run one for 30 minutes.
- **Emulation belongs on a router between the hosts.** `tc netem` on the sending host interacts with TCP's local queue limits and flatters or harms results in ways the real path would not.

## Verify

- Two runs back to back agree within about 5%. If not, something else is using the path, and the figures are not yet evidence.
- Interface byte counters (`ip -s link` on Linux, `netstat -ib` on macOS) agree with the tool's total.
- The report states tool versions, hosts, MTU, direction, stream count, duration, time of day and competing traffic.

## References

- [Invoking iperf3](https://software.es.net/iperf/invoking.html)
- [RFC 6349: TCP throughput testing framework](https://www.rfc-editor.org/rfc/rfc6349.html)
- [tc-netem](https://man7.org/linux/man-pages/man8/tc-netem.8.html)
