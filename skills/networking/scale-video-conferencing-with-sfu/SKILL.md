---
name: scale-video-conferencing-with-sfu
description: Move group video from mesh to a selective forwarding unit with simulcast or SVC, bandwidth-driven layer selection, keyframe control and cascading. Use when calls collapse beyond four or five participants, when one bad connection degrades everyone, when SFU egress or CPU is the limit, or when planning capacity for mediasoup, LiveKit, Janus or Jitsi. Not for one-to-many broadcast; see build-low-latency-live-streaming.
license: MIT
metadata:
  subcategory: realtime
  technologies: webrtc, simulcast, svc
  stage: design
  level: senior
  environment: media server
  tools: getStats, chrome://webrtc-internals, tc
  outputs: layer policy, capacity model, degradation tests
  related: establish-webrtc-connections, traverse-nats-with-stun-and-turn, build-low-latency-live-streaming, choose-video-codecs-and-containers, forecast-service-capacity
  version: '1.0'
  provenance: original
---

# Scale video conferencing with an SFU

End state: each participant uploads once, receives only what is displayed at a rate their link can carry, and one weak participant affects nobody else.

## Decisions

- **Mesh** suits up to about four participants: each uploads and *encodes* N−1 times. **SFU** is the default beyond that. **MCU** (mixing on the server) is for telephone gateways, recording layouts or very weak receivers, since it costs a decode and encode per room.
- **Simulcast or SVC?** Simulcast sends two or three separate encodings and works across codecs. SVC sends one layered stream, saves uplink and switches layers more smoothly, but depends on codec and browser support (VP9, AV1). Start with simulcast on VP8 or H.264, and add SVC where `sender.getCapabilities` and tests allow.
- **Adopt a server** (LiveKit, mediasoup, Janus, Jitsi). Congestion control and packet rewriting are years of work.

## Workflow

1. **Model traffic.** Room egress is subscribers × streams each displays × layer bitrate. For 10 people, each viewing nine 150 kbit/s thumbnails plus one 1.5 Mbit/s speaker, that is 28.5 Mbit/s of egress against about 21.5 Mbit/s of ingress with the three layers below. Egress normally determines cost.
2. **Publish layers**, ordered from lowest to highest quality:

   ```javascript
   pc.addTransceiver(track, {
     direction: "sendonly",
     sendEncodings: [
       { rid: "q", scaleResolutionDownBy: 4, maxBitrate: 150_000 },
       { rid: "h", scaleResolutionDownBy: 2, maxBitrate: 500_000 },
       { rid: "f", maxBitrate: 1_500_000 }
     ]
   });
   ```

3. **Subscribe by what is on screen.** Clients report tile size and visibility. Pause off-screen video and request the layer that fits the tile. This saves more than codec tuning.
4. **Allocate per receiver.** Estimate downlink with transport-wide congestion control, then assign in priority order: audio, screen share, active speaker, then thumbnails. Drop a layer promptly, and move up only after several stable seconds, or quality oscillates.
5. **Pause layers no one watches.** Signal the publisher to disable them (`setParameters` with `active: false`), saving its uplink and CPU.
6. **Control keyframes.** A receiver can switch layers only on a keyframe. Merge requests (PLI) per stream and limit them to about one per second. A crowd joining at once otherwise triggers a keyframe storm that collapses the publisher's bitrate.
7. **Forward only the loudest few audio streams** using the audio level header extension, and enable Opus DTX and in-band FEC.
8. **Scale out.** Place a room on one node until it is full. Then cascade: each user connects to a nearby node and nodes exchange each stream once. Drain nodes by refusing new rooms, since live calls last for hours.

## Pitfalls

- **The top layer often never appears for small captures.** Browsers reduce the number of simulcast layers at low input resolution, so a 640×360 camera may produce only one or two.
- **CPU limits look like network limits.** Check `qualityLimitationReason` in outbound statistics: `cpu` needs fewer pixels, `bandwidth` a lower layer.
- **Bandwidth estimates begin low.** Without probing or padding, a receiver stays on the thumbnail layer for many seconds after joining.
- **UDP receive buffers and packet rate** saturate before the network card does. Watch packets per second and socket drops on each node.
- **"End-to-end encrypted" is false by default.** The SFU ends SRTP and can read media. Frame encryption (SFrame) is needed, and it rules out server-side recording and mixing.
- **Recording inside the SFU process** competes with forwarding. Subscribe a separate recorder as a hidden participant.

## Verify

- Load test with synthetic publishers sending real encoded video, until p95 packet forwarding delay or loss degrades. Set the per-node limit at about 70% of that.
- Limit one receiver to 300 kbit/s with `tc` (or Network Link Conditioner on macOS). It drops to low layers with audio intact, and the other participants' statistics do not change.
- Have 20 clients join within a second, and check that publisher bitrate dips briefly only.
- Kill a node: clients rejoin elsewhere within your target.
- Collect `freezeCount`, `totalFreezesDuration`, jitter buffer delay and audio concealment from real clients, by region.

## References

- [RFC 7667: RTP topologies](https://www.rfc-editor.org/rfc/rfc7667.html)
- [RFC 8853: Simulcast in SDP and RTP](https://www.rfc-editor.org/rfc/rfc8853.html)
- [mediasoup scalability](https://mediasoup.org/documentation/v3/scalability/)
- [WebRTC scalable video coding](https://www.w3.org/TR/webrtc-svc/)
