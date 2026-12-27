---
name: tune-tcp-for-high-latency-links
description: Raise single-connection throughput on long-distance or lossy paths by identifying whether the receive window, send buffer, congestion window or application is the limit. Use when a transfer between regions crawls although the link is fast, when parallel streams are quick but one is slow, or when choosing BBR against CUBIC. Not for connect failures; see diagnose-tcp-connection-problems.
license: MIT
metadata:
  subcategory: transport
  technologies: tcp, linux, macos
  stage: optimize
  level: senior
  environment: linux
  tools: ss, iperf3, sysctl, tc
  outputs: identified limiter, sysctl or socket change, before and after throughput
  related: measure-network-throughput-and-loss, diagnose-tcp-connection-problems, build-services-on-quic, analyze-packets-with-wireshark-and-tcpdump
  version: '1.0'
  provenance: original
---

# Tune TCP for high-latency links

End state: one flow uses the share of the path you intended, and you changed only the setting that was limiting it.

## Discover

- Compute the bandwidth-delay product first: bandwidth in bytes per second times RTT. 1 Gbit/s at 200 ms needs 25 MB in flight.
- Note the application protocol. An HTTP/2 stream with the default 65,535-byte window is capped near 2.6 Mbit/s at 200 ms however well TCP is tuned. SSH, SMB and database replication have windows of their own too.
- Find any proxy in the path. It splits the connection, so each half has its own limiter.

## Workflow

1. **Baseline** with `iperf3 -c HOST -t 30 -O 5`, then `-R` for the reverse direction, then `-P 8`. If eight streams scale and one does not, a per-flow limit applies: window, loss response or a policer.
2. **Ask the sending kernel what limits it**, while the slow transfer runs:

   ```bash
   ss -tin dst "$PEER_IP"
   ```

   | Field on the sender | Meaning | Fix |
   |---|---|---|
   | `rwnd_limited` high | Receiver's buffer is too small | Receiver's `tcp_rmem` maximum |
   | `sndbuf_limited` high | Sender's buffer is too small | Sender's `tcp_wmem` maximum |
   | Neither, `cwnd` low, `retrans` climbing | Loss is throttling congestion control | Fix the loss, or try BBR |
   | `app_limited` shown | Application is not supplying data | Disk, encryption or the protocol window |

3. **Raise the autotuning ceiling on the end that needs it**, to about twice the BDP. Current values come first: `sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem`. Maximums scale with RAM and differ between kernel versions, so read them, do not assume them.

   ```bash
   sudo sysctl -w net.ipv4.tcp_rmem="4096 131072 67108864"
   sudo sysctl -w net.ipv4.tcp_wmem="4096 16384 67108864"
   ```

4. **Change congestion control only for loss-limited paths.** `sudo modprobe tcp_bbr`, then set `net.ipv4.tcp_congestion_control=bbr`. It acts on the sender, so configure the side that transmits the bulk data. New connections pick it up; existing ones keep the old algorithm.
5. **Handle bursty connections.** `net.ipv4.tcp_slow_start_after_idle=1` is the default and collapses the window after an idle gap of one retransmission timeout. Setting it to 0 helps long-lived, intermittently busy connections.
6. **Persist** the change in `/etc/sysctl.d/`, one file, with the measured reason in a comment.

On macOS, autotuning is capped by `net.inet.tcp.autorcvbufmax` and `net.inet.tcp.autosndbufmax`. A laptop with a few megabytes there is a poor test client for a long fat path.

## Pitfalls

- **`setsockopt(SO_RCVBUF)` makes things worse.** It switches off autotuning for that socket and is capped by `net.core.rmem_max`, often far below what autotuning would reach. Search the application for it before editing sysctls.
- **Raising the default (middle) value instead of the maximum** charges every socket, including thousands of idle ones.
- **Window scaling is negotiated only in the SYN.** A capture that starts mid-connection shows absurdly small windows, and a middlebox that strips the option caps you at 64 KB for good.
- **BBR can crowd out CUBIC flows** and can sustain visible retransmissions on shallow buffers. Judge it on your neighbours' traffic as well as yours.
- **Time to first byte is untouched by buffers.** Small responses are governed by round trips and the initial window; move them closer or save round trips.

## Verify

- Repeat the baseline at the same hour, at least five runs each way, and compare medians.
- `ss -tin` shows that the previous limiter's share fell. If a different limiter now dominates, decide whether it matters before going on.
- Memory: `cat /proc/net/sockstat` under peak connection count stays well below the `tcp_mem` pressure threshold.

## Rollback

Reapply the recorded old values with `sysctl -w` and remove the file. Restart long-lived connections, since they keep their congestion control.

## References

- [Linux IP sysctl reference](https://www.kernel.org/doc/Documentation/networking/ip-sysctl.rst)
- [ss manual, TCP internal fields](https://man7.org/linux/man-pages/man8/ss.8.html)
- [RFC 7323: TCP extensions for high performance](https://www.rfc-editor.org/rfc/rfc7323.html)
