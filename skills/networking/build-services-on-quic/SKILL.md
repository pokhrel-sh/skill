---
name: build-services-on-quic
description: Build an application protocol directly on QUIC streams and datagrams, covering stream mapping, flow control, 0-RTT safety, idle timeouts and load balancing. Use when working with quic-go, quinn, msquic, aioquic or OpenSSL QUIC, when opening a stream blocks forever, when connections die after 30 seconds idle, or when UDP buffer warnings appear. Not for turning on HTTP/3 for a website; see enable-http2-and-http3.
license: MIT
metadata:
  subcategory: transport
  technologies: quic, udp, tls
  stage: implement
  level: senior
  environment: any
  tools: qlog, tcpdump, sysctl
  outputs: stream design, transport settings, load-balancer plan, fallback path
  related: enable-http2-and-http3, design-reliable-protocols-over-udp, design-binary-wire-protocols, configure-cloud-load-balancers
  version: '1.0'
  provenance: original
---

# Build services on QUIC

End state: application messages map onto streams so that a loss stalls only what depends on it, limits are set deliberately, and clients still work where UDP is blocked.

## Workflow

1. **Choose an ALPN identifier** for your protocol, with a version in it (`myproto/1`). QUIC requires ALPN, and a mismatch closes the connection with crypto error 0x178, which looks like a TLS failure.
2. **Map work to streams.**
   - One bidirectional stream per request. Finish the send side to mark the end of the request, so no length prefix is needed.
   - One unidirectional stream per independent push.
   - Datagrams (RFC 9221) for data that is worthless when late. They are congestion controlled, never retransmitted, and must fit in one packet.
   - Ordering exists only inside a stream. If message B needs A, use the same stream or carry an explicit dependency.
3. **Set limits.** Defaults in quic-go, for example, are 100 incoming streams of each type, a 6 MB maximum window per stream and 15 MB per connection. Multiply the connection window by the connection count to get worst-case memory.
4. **Set the idle timeout and keepalive together.** The effective timeout is the *smaller* of the two endpoints' values, so raising yours alone does nothing. Mobile and NAT paths need keepalives below roughly 30 s, at a battery cost.
5. **Decide on 0-RTT per operation.** Early data can be replayed by an attacker. Accept it only for operations that are safe to run twice, and reject it by default.
6. **Raise UDP socket buffers** on Linux, where defaults are around 200 KB:

   ```bash
   sudo sysctl -w net.core.rmem_max=7500000 net.core.wmem_max=7500000
   ```

   On macOS the comparable ceiling is `kern.ipc.maxsockbuf`.
7. **Plan the load balancer.** A 4-tuple hash breaks when a phone changes network, because the same connection arrives from a new address. Either route on a server ID encoded in the connection ID, or accept that migration ends in a reconnect.
8. **Provide a TCP fallback** with TLS, raced after a short delay (start at 200 to 300 ms). Some enterprise networks drop UDP silently, so failure appears as a timeout, not an error.

## Pitfalls

- **The peer never sees an opened stream until you write to it.** Opening is local bookkeeping. If the *acceptor* is meant to speak first, both sides wait forever.
- **Leaked streams.** A stream counts against the limit until both directions finish. Reading a response without draining it to EOF, or without cancelling the read, exhausts the peer's allowance and new opens block.
- **Closing the connection discards unsent stream data.** Have the receiver confirm at application level before anyone calls close.
- **Reset is not graceful.** Resetting a stream may drop bytes already sent but not yet delivered.
- **Clients must send 1,200-byte Initial packets.** A tunnel with a smaller MTU makes every handshake time out while small UDP tests pass.
- **CPU, not bandwidth, is often the ceiling.** Check that segmentation offload (GSO on Linux) is active before comparing with kernel TCP.

## Verify

- Open more streams than the limit with slow handlers. Opens wait, then proceed as earlier ones finish.
- With 2% loss injected, delay on one stream does not raise latency on the others.
- Change the client's network, or rebind its socket, mid-transfer. The transfer resumes or reconnects as designed.
- Block UDP at the firewall. The client reaches the service by TCP within your fallback budget.
- Record qlog on a failing run and confirm the closing side and the error code.

## References

- [RFC 9000: QUIC transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 9308: Applicability of QUIC](https://www.rfc-editor.org/rfc/rfc9308.html)
- [RFC 9221: Unreliable datagrams](https://www.rfc-editor.org/rfc/rfc9221.html)
- [quic-go UDP buffer sizes](https://github.com/quic-go/quic-go/wiki/UDP-Buffer-Sizes)
