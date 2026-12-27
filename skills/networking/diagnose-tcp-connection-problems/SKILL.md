---
name: diagnose-tcp-connection-problems
description: Find why TCP connections are refused, time out, reset or hang, by reading the exact errno, socket states and kernel counters on both ends. Use when seeing ECONNREFUSED, ETIMEDOUT, "connection reset by peer", "no route to host", "cannot assign requested address", piles of TIME_WAIT or CLOSE_WAIT, or idle connections that die. Not for slow transfers over long distances; see tune-tcp-for-high-latency-links.
license: MIT
metadata:
  subcategory: transport
  technologies: tcp, linux, macos
  stage: debug
  level: mid
  environment: any
  tools: ss, netstat, nc, tcpdump, nstat
  outputs: root cause with evidence from both ends, targeted fix
  related: analyze-packets-with-wireshark-and-tcpdump, investigate-intermittent-network-problems, tune-tcp-for-high-latency-links, tune-http-client-connection-pools
  version: '1.0'
  provenance: original
---

# Diagnose TCP connection problems

End state: you can name the host, and the layer on it, that refused, dropped or closed the connection, with a counter or packet to prove it.

## Workflow

1. **Classify by the error.** Each one eliminates most causes:

   | Symptom | What happened | Look at |
   |---|---|---|
   | Refused, instantly | An RST came back: nothing listens on that address, or a firewall rejects with a reset | Bind address on the server (`127.0.0.1` against `0.0.0.0`) |
   | Timeout on connect | SYN or SYN-ACK silently dropped | Security groups, DROP rules, return route, full accept queue |
   | "No route to host" although a route exists | ICMP administratively prohibited, typical of firewalld REJECT | The server's firewall, not routing |
   | Reset after data flowed | Peer closed with unread data, crashed, or a middlebox forgot the flow | Capture on both ends |
   | "Cannot assign requested address" on connect | Local ephemeral ports exhausted for that destination | Connection reuse in the client |

2. **Test from the failing host**, not from your laptop: `nc -vz -w 3 HOST PORT` on Linux. On macOS, `-G 3` sets the connect timeout, while `-w` covers idle time.
3. **Read socket state on both ends.**

   ```bash
   ss -tan | awk 'NR>1 {print $1}' | sort | uniq -c      # Linux: count by state
   ss -ltn "sport = :$PORT"                              # listener: Recv-Q is the accept queue now, Send-Q its limit
   ss -tinp dst "$PEER_IP"                               # per-socket rtt, retrans, cwnd, owning process
   netstat -an -p tcp; netstat -Lan; lsof -nP -iTCP:"$PORT"   # macOS equivalents
   ```

4. **Check whether the kernel dropped it** on a Linux server: `nstat -az TcpExtListenOverflows TcpExtListenDrops TcpExtTCPTimeouts`. Run it twice around a failure, since totals since boot prove nothing.
5. **Capture on both ends at once** if still ambiguous. A SYN that leaves the client and never reaches the server is a path problem. One that arrives and gets no answer is a server problem.

## Decisions

- **Many CLOSE_WAIT:** the local application received a FIN and never called `close()`. It is a descriptor leak in your code; no sysctl fixes it.
- **Many TIME_WAIT:** normal on whichever side closes first. It hurts only when a client opens connections to one destination faster than about 28,000 ports / 60 s, roughly 470 per second with Linux defaults. Reuse connections before touching the port range.
- **SYN_SENT stuck:** filtering or a dead host. **SYN_RECV stuck:** the final ACK is lost, or a SYN flood.
- **Accept queue full:** the limit is the smaller of the `listen()` backlog and `net.core.somaxconn` (4096 since Linux 5.4, 128 before). Raising the sysctl alone changes nothing if the application passes 128.

## Pitfalls

- **A successful connect does not mean the application is alive.** The kernel completes handshakes into the backlog while the process is deadlocked, so `nc -z` passes. Send a real request.
- **Default keepalive is useless against middleboxes.** It first fires after 7,200 s, while cloud NAT and load balancers often drop idle flows after 4 to 6 minutes. Set the socket's own idle and interval values below the shortest timer on the path.
- **Dead peers during a write take about 15 minutes to surface** on Linux (`tcp_retries2=15`). Set `TCP_USER_TIMEOUT` where failover must be quick.
- **`tcp_tw_recycle` advice is obsolete.** It broke clients behind NAT and was removed in Linux 4.12.

## Verify

- The explanation predicts which side sent the first RST or FIN, and the capture agrees.
- The counter that rose during failures stays flat across the same load after the fix.
- For idle drops, hold a connection silent for longer than the old failure time, then use it successfully.

## References

- [ss manual](https://man7.org/linux/man-pages/man8/ss.8.html)
- [Linux IP sysctl reference](https://www.kernel.org/doc/Documentation/networking/ip-sysctl.rst)
- [RFC 9293: TCP](https://www.rfc-editor.org/rfc/rfc9293.html)
