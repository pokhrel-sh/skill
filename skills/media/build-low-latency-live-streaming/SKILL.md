---
name: build-low-latency-live-streaming
description: Design a live pipeline to a stated glass-to-glass latency by choosing WebRTC, LL-HLS or plain HLS and budgeting each stage. Use when stream delay is 20 to 30 seconds and must fall, when chat reacts before viewers see the event, when latency grows during a broadcast, or when configuring SRT ingest, zero-latency encoding or WHIP. Not for conferencing topology; see scale-video-conferencing-with-sfu.
license: MIT
metadata:
  subcategory: realtime
  technologies: webrtc, ll-hls, srt, ffmpeg, h264
  stage: design
  level: senior
  environment: cloud, browser
  tools: ffmpeg, webrtc-internals, curl
  outputs: latency budget, protocol choice, encoder and player settings, measured latency
  related: deliver-hls-and-dash-streams, scale-video-conferencing-with-sfu, establish-webrtc-connections, encode-adaptive-bitrate-ladders, use-hardware-video-encoding
  version: '1.0'
  provenance: original
---

# Build low-latency live streaming

Choose the slowest protocol that meets the product need. Each step down in delay costs money, scale or picture stability.

## Decisions

| Glass-to-glass target | Protocol | Accept |
|---|---|---|
| Under 0.5 s (bidding, two-way talk) | WebRTC, ingest by WHIP | Media servers per region; quality drops before latency rises |
| 2 to 5 s (sport, watch-along, chat) | LL-HLS or LL-DASH | A CDN and packager with explicit support |
| 6 to 12 s | HLS with 2 s segments | Little new infrastructure |
| 15 s and up | HLS with 6 s segments | Cheapest and most stable |

If only fairness matters (nobody bids on stale information), delaying the interactive event to match the video may be cheaper than speeding up the video.

## Workflow

1. **Measure first.** Point the camera at a millisecond clock and photograph clock and player together. Do this at the encoder output, the origin and the player, so you know which stage owns the delay.
2. **Write the budget** for capture, encode, uplink, transcode, packaging, CDN and player buffer. In segmented protocols the player buffer dominates, usually three segments or parts.
3. **Encode without reordering or lookahead**:

   ```bash
   ffmpeg -i "$SOURCE" -c:v libx264 -preset veryfast -tune zerolatency \
     -g 50 -keyint_min 50 -sc_threshold 0 -b:v 3M -maxrate 3M -bufsize 1M \
     -c:a aac -b:a 128k -f mpegts "$INGEST_URL"
   ```

   The small `bufsize` caps the burst that a keyframe adds to the uplink queue.
4. **Contribute over SRT on lossy links** with a latency of about four times the round-trip time. In ffmpeg URLs `latency` is in **microseconds**, while most SRT tools and hardware use milliseconds.
5. **LL-HLS specifics.** The playlist's `PART-HOLD-BACK` must be at least three part durations, so 0.33 s parts already mean one second of hold-back. Blocking playlist reload (`_HLS_msn`, `_HLS_part`) requires the CDN to key on those query strings and hold the request.
6. **Set the player's target and catch-up**: nudge playback speed by a few percent to recover, and jump to live only when far behind. Otherwise each stall permanently adds to the delay.

## Pitfalls

- **Latency creep.** A stream that starts at 3 s and ends at 12 s has a player with no catch-up, or a queue on the encoder side growing because the uplink is slightly too slow.
- **ffmpeg does not write Apple LL-HLS.** The DASH muxer's experimental `-lhls` adds an older prefetch tag. Use a packager that supports parts.
- **B-frames in WebRTC** cause jerky or failed playback in browsers. Baseline or constrained High with `-bf 0`.
- **Short segments without short GOPs** do nothing. A segment cannot begin until the next keyframe.
- **Tuning for the office network.** Buffers sized on wired connections stall on mobile, where jitter reaches hundreds of milliseconds.

## Verify

- Photograph the clock 20 times over an hour. Report median and worst case, not one good reading.
- Impair the uplink with 2% loss and 100 ms jitter using `tc netem`. Latency returns to target within a minute after the impairment ends.
- For WebRTC, `chrome://webrtc-internals` shows jitter buffer delay, freezes and round-trip time.
- Load the edge with the expected audience. The rebuffer ratio is recorded beside latency, because lowering one normally raises the other.
- Restart the encoder mid-stream and confirm that players resume without a page reload.

## References

- [HLS second edition draft: low-latency extensions](https://datatracker.ietf.org/doc/html/draft-pantos-hls-rfc8216bis)
- [RFC 9725: WHIP](https://www.rfc-editor.org/rfc/rfc9725.html)
- [FFmpeg protocols: srt](https://ffmpeg.org/ffmpeg-protocols.html#srt)
