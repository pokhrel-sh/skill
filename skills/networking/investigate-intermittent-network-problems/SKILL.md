---
name: investigate-intermittent-network-problems
description: Track down sporadic timeouts, drops or latency spikes between hosts by correlating failures with flow, path, size, idle time and clock. Use when "the network is flaky", when one request in several fails for no reason, when small packets work but large ones hang, or when each team says its side is healthy. Not for faults inside application code; see diagnose-intermittent-production-failures.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: tcp, udp, linux, macos
  stage: debug
  level: senior
  environment: any
  tools: curl, mtr, ping, conntrack, tcpdump
  outputs: correlated failure pattern, faulty component, permanent probe
  related: diagnose-intermittent-production-failures, diagnose-tcp-connection-problems, analyze-packets-with-wireshark-and-tcpdump, measure-network-throughput-and-loss, debug-kubernetes-networking
  version: '1.0'
  provenance: original
---

# Investigate intermittent network problems

End state: a condition under which the fault happens every time, which identifies the component, and a probe that will catch its return.

## Workflow

1. **Record failures as rows**: UTC time, source and destination address *and port*, duration, bytes and error. Without source ports, the most common cause (one bad path among several) stays invisible.
2. **Read the duration.** Timers have signatures:

   | Extra delay | Likely source |
   |---|---|
   | About 1 s, then 2 or 3 s on connect | Lost SYN, retransmitted |
   | 200 ms or slightly more mid-connection | Minimum retransmission timeout on Linux |
   | 40 ms | Delayed ACK interacting with small writes |
   | 5 s before connecting | A lost DNS query |
   | Fails only after minutes of silence | NAT, firewall or load balancer idle timer |

3. **Test for one bad path.** Routers hash the 5-tuple, so a given source port always takes the same link. Repeat with fixed ports:

   ```bash
   for p in $(seq 40000 40063); do
     curl -s -o /dev/null --connect-timeout 2 --local-port "$p" "https://$HOST/" || echo "port $p failed"
   done
   ```

   Run it twice, waiting over a minute so that TIME_WAIT clears. If the *same* ports fail, one member of an ECMP group, LAG or backend pool is faulty. If failures move, suspect loss or overload.
4. **Test for a size limit.** Linux: `ping -M do -s 1472 HOST`. macOS: `ping -D -s 1472 HOST`. Reduce until it passes, then add 28 for the path MTU. Handshakes that succeed while bulk responses hang are the classic sign.
5. **Test for full tables** on every stateful hop:

   ```bash
   sysctl net.netfilter.nf_conntrack_count net.netfilter.nf_conntrack_max
   sudo dmesg -T | grep -i 'nf_conntrack: table full'
   ip -s link show dev eth0; ethtool -S eth0 | grep -iE 'drop|err|discard|fifo'
   ```

   On managed NAT, look for a port-allocation error metric. Exhaustion is per destination address and port, so one busy API fails while everything else is fine.
6. **Correlate with the clock.** Failures on the hour suggest cron or backups; at fixed lease intervals, DHCP or ARP; at deployment time, connection draining.
7. **Bisect** by placing a probe at an intermediate host, halving the path each time.

## Pitfalls

- **Loss shown at a middle hop in mtr is usually not loss.** Routers rate-limit their ICMP replies. It counts only if it continues through to the final hop.
- **ICMP takes another path than your traffic.** Use `mtr -T -P 443` to probe with TCP.
- **Averages hide it.** One failed link in eight is a 12.5% failure rate for new connections and zero for established ones. Plot by flow, not by host.
- **Blocking all ICMP creates the size fault.** Path MTU discovery needs "fragmentation needed" (IPv4 type 3 code 4) and "packet too big" (IPv6 type 2). Clamping MSS on the tunnel is the workaround for TCP only.
- **Asymmetric routing past a stateful firewall** drops replies for flows it never saw begin. It often starts after a failover that "went fine".
- **Restarting a component "fixes" it** by changing the source ports or emptying the table. Capture evidence first, or the next occurrence starts from zero.
- **Wi-Fi and VPN on the tester's laptop** introduce their own drops. Reproduce from a wired host or server.

## Verify

- You can switch the failure on and off by changing the single condition you found.
- After the repair, the port sweep runs clean for more iterations than the old failure rate needs: at 1 in 100, some 500 trials.
- A continuous probe from the affected segment records results per source port, with an alert.

## References

- [mtr project](https://github.com/traviscross/mtr)
- [RFC 2992: Analysis of equal-cost multi-path](https://www.rfc-editor.org/rfc/rfc2992.html)
- [RFC 8899: Datagram path MTU discovery](https://www.rfc-editor.org/rfc/rfc8899.html)
- [Linux conntrack sysctls](https://docs.kernel.org/networking/nf_conntrack-sysctl.html)
