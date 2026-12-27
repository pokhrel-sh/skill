---
name: establish-webrtc-connections
description: Build WebRTC signalling and peer connection setup that survives simultaneous offers, late candidates and network changes. Use when iceConnectionState stays at "checking" or goes to "failed", when setRemoteDescription throws InvalidStateError, when audio is one-way, when calls work on the same Wi-Fi but not elsewhere, or when renegotiating tracks. Not for running relay servers; see traverse-nats-with-stun-and-turn.
license: MIT
metadata:
  subcategory: realtime
  technologies: webrtc, javascript, sdp
  stage: implement
  level: mid
  environment: browser
  tools: chrome://webrtc-internals, getStats
  outputs: signalling protocol, negotiation handler, connection diagnostics
  related: traverse-nats-with-stun-and-turn, scale-video-conferencing-with-sfu, build-peer-to-peer-networks, scale-websocket-servers, build-realtime-audio-processing
  version: '1.0'
  provenance: original
---

# Establish WebRTC connections

End state: two peers connect from different networks, either may add or remove media at any time, and a change of network recovers without a page reload.

## Workflow

1. **Build signalling first.** WebRTC does not define it. You need an ordered, reliable channel (a WebSocket is enough) that carries `{description}` and `{candidate}` between exactly two peers, with room membership authorised by the server.
2. **Create the connection with ICE servers**, including TURN with short-lived credentials from your backend. STUN alone leaves out users behind restrictive NATs and firewalls.
3. **Register handlers before adding tracks**, then use the perfect negotiation pattern. One peer is assigned `polite` by the server, for example the second to join.

   ```javascript
   let makingOffer = false, ignoreOffer = false;
   pc.onnegotiationneeded = async () => {
     try {
       makingOffer = true;
       await pc.setLocalDescription();
       send({ description: pc.localDescription });
     } finally { makingOffer = false; }
   };
   pc.onicecandidate = ({ candidate }) => send({ candidate });
   pc.ontrack = ({ track, streams }) => attach(track, streams[0]);

   async function onSignal({ description, candidate }) {
     if (description) {
       const collision = description.type === "offer" &&
         (makingOffer || pc.signalingState !== "stable");
       ignoreOffer = !polite && collision;
       if (ignoreOffer) return;
       await pc.setRemoteDescription(description);   // rolls back implicitly when polite
       if (description.type === "offer") {
         await pc.setLocalDescription();
         send({ description: pc.localDescription });
       }
     } else {
       try { await pc.addIceCandidate(candidate); }
       catch (e) { if (!ignoreOffer) throw e; }
     }
   }
   ```

   Process signals one at a time through a queue. Awaits otherwise interleave, and a candidate is applied before its description.
4. **Handle state.** On `disconnected`, wait a few seconds, since it often heals. On `failed`, call `pc.restartIce()`, which triggers negotiation with new credentials. Listen for `online` and network change events to restart sooner.
5. **Switch media without renegotiating**: `sender.replaceTrack(newTrack)` for camera changes, and `transceiver.direction` for mute at the protocol level.
6. **Clean up**: stop tracks and close the connection when leaving. Browsers limit the number of live peer connections, and leaked ones keep the camera light on.

## Decisions

Look at `chrome://webrtc-internals` (`about:webrtc` in Firefox) and find the failing stage:

| Stage reached | Likely fault |
|---|---|
| No remote candidates | Signalling loses or misroutes them |
| Only `host` candidates | STUN or TURN unreachable, or a wrong URL |
| Pairs checked, none succeeds | NAT or firewall: force `iceTransportPolicy: "relay"` to test TURN by itself |
| ICE connected, `connectionState` failed | DTLS: altered SDP or mismatched fingerprint |
| Connected, no picture | Autoplay policy, unattached track, codec, or missing keyframe |

## Pitfalls

- **`getUserMedia` is undefined on plain HTTP** except on localhost. This is why a phone opening `http://192.168.x.x` fails while the laptop works.
- **Host candidates ending in `.local`** are mDNS names that hide local addresses until camera or microphone permission is granted. On networks that filter multicast, two LAN peers cannot connect directly.
- **Autoplay:** iOS needs `playsinline`, and unmuted audio needs a user gesture. "Audio is broken" is often a rejected `play()` promise.
- **Editing SDP strings** breaks with browser updates. Use `setCodecPreferences`, `sender.setParameters` and transceivers.
- **SDP is private data.** It contains IP addresses and the DTLS fingerprint. A signalling server that can alter it can intercept media, so authenticate that channel.
- **Two tabs on one machine prove little,** as no NAT is involved.

## Verify

- Connect a phone on mobile data to a laptop on corporate or guest Wi-Fi, in both call directions.
- Have both sides add a track at the same moment, 50 times. No exceptions, and all tracks arrive.
- Switch the phone from Wi-Fi to mobile data during a call. Media resumes within a few seconds.
- With `iceTransportPolicy: "relay"` the call still works, and `getStats()` shows a selected candidate pair of type `relay`.
- Log time to connected and the final candidate type for real calls.

## References

- [WebRTC specification](https://www.w3.org/TR/webrtc/)
- [MDN: Perfect negotiation](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Perfect_negotiation)
- [WebRTC statistics identifiers](https://www.w3.org/TR/webrtc-stats/)
- [RFC 8445: ICE](https://www.rfc-editor.org/rfc/rfc8445.html)
