---
name: design-reliable-protocols-over-udp
description: Design acknowledgement, retransmission, pacing, fragmentation and abuse protection for a custom protocol on UDP, or decide not to write one. Use when TCP head-of-line blocking hurts, when messages have different reliability needs, or when a homemade UDP protocol stalls, floods the link or breaks above 1,400 bytes. Not for adopting an existing standard transport; see build-services-on-quic.
license: MIT
metadata:
  subcategory: transport
  technologies: udp
  stage: design
  level: senior
  environment: any
  tools: tc, tcpdump
  outputs: protocol specification, loss and reorder test suite
  related: build-services-on-quic, design-binary-wire-protocols, reduce-game-network-bandwidth, traverse-nats-with-stun-and-turn, fuzz-test-parsers-and-apis
  version: '1.0'
  provenance: original
---

# Design reliable protocols over UDP

End state: a written specification in which every message class has a stated delivery guarantee, the sender backs off under congestion, and a spoofed packet cannot make the server do expensive work.

## Decisions

Write your own only if a row below really applies:

| Need | Use |
|---|---|
| Independent reliable streams plus encryption | QUIC |
| Reliable and unreliable data between browsers | WebRTC data channels, or WebTransport |
| Newest value wins (positions, sensor readings) | Plain datagrams with a sequence number; never retransmit |
| Mixed classes on a constrained device or an engine-owned loop | Custom, following the steps below |

## Workflow

1. **Classify the messages**: unreliable, unreliable-sequenced (drop stale), reliable-unordered, reliable-ordered per channel. One global order recreates TCP's head-of-line blocking.
2. **Number packets, not messages.** Give every transmission a new packet number and map it to the message IDs it carried. Reusing the number on retransmission makes RTT samples ambiguous, because an ACK could belong to either copy.
3. **Acknowledge with ranges or a bitmask**: the highest number received plus the previous 32 or 64 as bits. Repeating state in each ACK makes ACK loss harmless, with no ACKs of ACKs.
4. **Detect loss in two ways.** Declare a packet lost when one sent three or more later has been acknowledged. For the tail, where nothing later exists, use a timer derived from smoothed RTT plus four times its variance, doubled on each expiry.
5. **Pace and limit in-flight data.** At a minimum, cap unacknowledged bytes and reduce the cap on loss. RFC 8085 expects congestion control from any application that sends more than about one datagram per RTT, whether or not it needs reliability.
6. **Keep datagrams within 1,200 bytes of payload** until you probe for more. Fragment large messages yourself; IP fragments are dropped by many firewalls, and losing one loses them all.
7. **Validate the source address before allocating state.** Reply to a first packet with a stateless cookie, an HMAC over address and time, and never send more than three times the bytes received from an unvalidated address.
8. **Authenticate every packet** with an AEAD whose nonce comes from the packet number, and keep a replay window. DTLS 1.2 or 1.3 supplies this without inventing cryptography.
9. **Send keepalives** if a NAT is in the path. Mappings commonly expire after about 30 s without traffic; start at 15 to 25 s.

## Pitfalls

- **`recvfrom` truncates silently.** A buffer smaller than the datagram discards the rest. Check `MSG_TRUNC` on Linux and macOS.
- **ECONNREFUSED on a UDP `send`** is the ICMP error for an *earlier* datagram on a connected socket. Treat it as a hint, not as proof about this packet.
- **Drops inside your own host look like network loss.** Compare `nstat -az UdpRcvbufErrors` on Linux, or `netstat -s -p udp` ("dropped due to full socket buffers") on macOS, before blaming the path.
- **Sequence wraparound.** Compare with serial-number arithmetic (`(int16_t)(a - b) > 0`) and test it by starting the counter near its limit.
- **Synchronised retransmission.** If every client retries on the same fixed timer, an outage ends in a storm. Add jitter.
- **Clean-network testing hides everything.** On loopback, broken loss recovery works perfectly.

## Verify

- Linux: `sudo tc qdisc add dev eth0 root netem delay 40ms 10ms loss 5% duplicate 1% reorder 5%`. macOS: `dnctl` pipes attached by a `pfctl` dummynet rule. All reliable messages arrive exactly once at the application under these settings.
- Two flows sharing a throttled link converge to comparable rates, and one flow does not starve a TCP transfer.
- Replayed, truncated and bit-flipped captures cause neither a crash nor a state change.
- Bytes sent to an address that never answers stay under the three-times limit.

## References

- [RFC 8085: UDP usage guidelines](https://www.rfc-editor.org/rfc/rfc8085.html)
- [RFC 9002: QUIC loss detection and congestion control](https://www.rfc-editor.org/rfc/rfc9002.html)
- [RFC 9147: DTLS 1.3](https://www.rfc-editor.org/rfc/rfc9147.html)
- [tc-netem manual](https://man7.org/linux/man-pages/man8/tc-netem.8.html)
