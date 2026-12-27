---
name: analyze-packets-with-wireshark-and-tcpdump
description: Capture the right packets with tcpdump and read them in Wireshark or tshark to prove loss, resets, stalls or slow servers. Use when logs from both sides disagree, when you need to know who closed a connection, when a capture shows bad checksums or 64 KB packets, or when TLS traffic must be decrypted for debugging. Not for choosing what to suspect in sporadic faults; see investigate-intermittent-network-problems.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: tcpdump, wireshark, tcp, tls
  stage: debug
  level: mid
  environment: any
  tools: tcpdump, tshark, wireshark, editcap
  outputs: minimal capture file, annotated finding, filters used
  related: diagnose-tcp-connection-problems, investigate-intermittent-network-problems, debug-tls-handshake-failures, tune-tcp-for-high-latency-links
  version: '1.0'
  provenance: original
---

# Analyse packets with Wireshark and tcpdump

End state: a small capture that shows the fault, plus one sentence naming the packet and the host responsible for the delay or the close.

Capture only on systems and traffic you are authorised to inspect. Payloads contain credentials and personal data.

## Workflow

1. **Capture close to each end at the same time**, with clocks synchronised. A single-sided capture cannot distinguish "never sent" from "lost".

   ```bash
   sudo tcpdump -i eth0 -nn -s 0 -C 100 -W 20 -w cap.pcap "host $PEER and port 443"
   ```

   `-C 100 -W 20` keeps a ring of twenty files of about 100 MB, so it can run for days until the fault appears. If payload is irrelevant, `-s 128` keeps headers only and lowers the privacy risk.
2. **Check the capture itself.** The exit line "packets dropped by kernel" above zero means that gaps may be yours. Raise the buffer with `-B 65536` (KiB) or narrow the filter.
3. **Get the overview** before reading packets:

   ```bash
   tshark -r cap.pcap -q -z conv,tcp
   tshark -r cap.pcap -q -z expert
   ```

4. **Isolate one bad connection** with `tcp.stream eq N`, then apply the filter for your question:

   | Question | Display filter |
   |---|---|
   | Is data lost? | `tcp.analysis.retransmission or tcp.analysis.fast_retransmission` |
   | Is the receiver not reading? | `tcp.analysis.zero_window` |
   | Who ended it? | `tcp.flags.reset == 1 or tcp.flags.fin == 1`, first match |
   | Unanswered connects | `tcp.flags.syn == 1 and tcp.flags.ack == 0`, look for repeats |
   | Where is the pause? | `tcp.time_delta > 0.2` |

5. **Attribute the pause.** Network RTT is SYN to SYN-ACK seen from the client. If the server's bare ACK of the request returns in one RTT and the first response byte comes 2 s later, the application is slow, not the network. If the ACK itself is late, look at the path.
6. **Decrypt TLS** when necessary. Start the client with `SSLKEYLOGFILE=/path/keys.log` (browsers and curl builds on OpenSSL support it) and set that file in Wireshark's TLS preferences. To share one self-contained file: `editcap --inject-secrets tls,keys.log in.pcapng out.pcapng`. Server private keys cannot decrypt sessions that use ephemeral key exchange.

## Pitfalls

- **Giant packets and bad checksums on the sender are normal.** The network card segments and checksums after the capture point. Compare with the receiver before blaming hardware.
- **Where the tap sits relative to the firewall.** On Linux, tcpdump sees inbound packets *before* netfilter and outbound ones *after* it. An inbound SYN in the capture may still have been dropped by a local rule.
- **VLAN tags break filters.** `host X` misses tagged frames, and the `vlan` keyword shifts all later offsets. Use `host X or (vlan and host X)`, in that order.
- **"Previous segment not captured"** at one end only is usually capture loss. If the receiver acknowledges the data, it arrived.
- **`port 53` misses fragments**, since only the first carries the port. Add `or (ip[6:2] & 0x1fff != 0)`.
- **`-i any` changes the link type** on Linux, hiding Ethernet addresses, and can show the same packet twice across bridges and containers.
- **macOS attribution:** `sudo tcpdump -i pktap,en0 -k NP` labels packets with process name and PID, which Linux tcpdump cannot do.

## Verify

- A second capture of a *working* request, read with the same filters, lacks the anomaly.
- The conclusion holds from both ends. Match packets by sequence number or IP ID, not by timestamp alone.
- Before sharing, reduce the file: `tshark -r cap.pcap -Y 'tcp.stream eq 7' -w one.pcap`, and check it for secrets.

## References

- [tcpdump manual](https://www.tcpdump.org/manpages/tcpdump.1.html)
- [Wireshark TCP analysis](https://www.wireshark.org/docs/wsug_html_chunked/ChAdvTCPAnalysis.html)
- [Wireshark TLS decryption](https://wiki.wireshark.org/TLS)
