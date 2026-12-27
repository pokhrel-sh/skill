---
name: build-sip-voip-systems
description: Build and debug SIP telephony covering call signalling, RTP media through NAT, codecs, trunks, fraud limits, emergency calling and caller ID authentication. Use when calls have one-way audio, drop after about 32 seconds, fail with 408 or 488, DTMF is ignored, or a phone system must support 911. Not for browser peer connections; see establish-webrtc-connections.
license: MIT
metadata:
  subcategory: energy-telecom
  technologies: sip, rtp, sdp, srtp
  stage: implement
  level: senior
  environment: voice infrastructure
  tools: sngrep, wireshark, sipp
  outputs: call flow, nat and media configuration, fraud controls, emergency call test
  related: establish-webrtc-connections, traverse-nats-with-stun-and-turn, analyze-packets-with-wireshark-and-tcpdump, scale-video-conferencing-with-sfu, implement-distributed-rate-limiting
  version: '1.0'
  provenance: original
---

# Build SIP VoIP systems

End state: calls set up, carry audio both ways, end cleanly behind NAT, and emergency calls reach the correct centre with a usable location.

## Diagnose by symptom

| Symptom | Likely cause | Look at |
|---|---|---|
| Drops at about 32 seconds | The `ACK` for `200 OK` never arrives; the callee gives up after 64*T1 | `Contact` and `Record-Route` addresses: is a private IP being used? |
| One-way or no audio | SDP advertises a private address, or the RTP port range is blocked | `c=` and `m=` lines against real packet sources |
| Drops at a regular longer interval | Session timer refresh fails, or a NAT mapping expires | `Session-Expires`, re-INVITE handling |
| `488 Not Acceptable Here` | No shared codec, or SRTP demanded by one side only | SDP offer |
| Large INVITE disappears | UDP fragmentation | Message size |
| Odd rewriting of addresses | Router SIP helper (ALG) | Turn it off |

Capture both legs before theorising: `sngrep -d any` for signalling, then RTP stream analysis in Wireshark for loss and jitter.

## Workflow

1. **Place a session border controller or proxy at the edge**, with public signalling and media addresses configured explicitly.
2. **Anchor media** through a relay for endpoints behind NAT, and let it learn the source address from the first packets received (symmetric RTP).
3. **Keep NAT mappings open** with registrations or `OPTIONS` pings at under 30 seconds on UDP. Prefer TLS over TCP for clients on mobile networks.
4. **Use TCP or TLS for big messages.** RFC 3261 requires a congestion-controlled transport when a request exceeds 1300 bytes and the path MTU is unknown. Long codec lists and identity headers pass that size.
5. **Offer few codecs:** Opus where possible, G.711 for trunks. Each transcoding costs CPU and quality.
6. **Carry DTMF as RFC 4733 telephone events.** In-band tones fail under compressed codecs.
7. **Limit abuse prior to launch:** block international and premium destinations by default, cap concurrent calls and daily spend per account, and refuse anonymous INVITEs.

## US obligations

Confirm with telecom counsel; other countries have their own regimes.

- **Emergency calls:** 47 CFR 9.16 requires multi-line systems to dial 911 directly without a prefix, to notify a central location at the site, and to convey a dispatchable location. Remote softphones need a location process too.
- **Caller ID:** providers with a STIR/SHAKEN duty must, since 18 September 2025, make attestation decisions themselves and sign with their own certificate, even when a third party operates the signing. Attest at level A only when you know the customer and their right to use the number.

## Pitfalls

- `ACK` for a 2xx reply is a new transaction, sent directly by the caller's core. A proxy that treats it like the `ACK` of an error loses it.
- `CANCEL` can cross with `200 OK`. If the call was answered, send `ACK` then `BYE`, or the callee sits in a ghost call.
- Forked calls may return early media from several branches. Pick one deliberately.
- Toll fraud peaks at weekends and at night. A stolen account can spend thousands before Monday; the cap must be automatic.
- Recording consent varies by state and country.

## Verify

- Call matrix: office NAT, home NAT, mobile, IPv6-only, each in both directions, and hold for 40 minutes.
- Load test with SIPp to twice the expected call setup rate while monitoring answer delay and RTP loss.
- Test emergency calling through the provider's test number (such as 933 where offered), never by unscheduled calls to 911.
- Exceed the spend cap in staging and confirm that new calls are refused.
- Alert on answer-seizure ratio and average call duration per trunk. A sudden drop reveals one-way audio before users report it.

## References

- [RFC 3261, SIP](https://www.rfc-editor.org/rfc/rfc3261.html)
- [RFC 4028, session timers](https://www.rfc-editor.org/rfc/rfc4028.html)
- [47 CFR 9.16, multi-line telephone systems](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-9/subpart-F/section-9.16)
- [FCC third-party caller ID authentication rule](https://www.govinfo.gov/content/pkg/FR-2025-08-19/html/2025-15809.htm)
