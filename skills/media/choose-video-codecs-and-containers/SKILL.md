---
name: choose-video-codecs-and-containers
description: Pick video codec, profile, pixel format and container for a delivery, archive, editing or alpha-channel use case, with a fallback plan. Use when deciding between H.264, HEVC, VP9 and AV1, when a browser reports an unsupported codec string, when recordings are lost after a crash, or when transparent video fails in Safari. Not for bitrates per rendition; see encode-adaptive-bitrate-ladders.
license: MIT
metadata:
  subcategory: video
  technologies: h264, hevc, av1, vp9, prores, ffv1, mp4, webm, mkv
  stage: design
  level: mid
  environment: any
  tools: ffmpeg, ffprobe, browser
  outputs: codec and container decision, fallback order, codec strings
  related: transcode-video-with-ffmpeg, encode-adaptive-bitrate-ladders, use-hardware-video-encoding, choose-audio-codecs, use-webcodecs-and-media-source
  version: '1.0'
  provenance: original
---

# Choose video codecs and containers

The answer is a short table for your product: one codec per audience segment, one container per job, and what happens on a device that cannot decode the first choice.

## Decisions

Decide the codec from who decodes and how often each encode is watched. Encoding cost is paid once per title; bandwidth is paid per view.

| Situation | Choose | Because |
|---|---|---|
| Unknown devices, or few views per file | H.264 High, 8-bit 4:2:0 | Decoded in hardware practically everywhere |
| Many views per title, modern clients | AV1 first, H.264 fallback | The bitrate saving repays slow encoding only at volume |
| Apple devices, 4K or HDR | HEVC Main 10, `hvc1` tag | Hardware decode on that platform |
| Transparency on the web | VP9 with alpha in WebM, plus HEVC with alpha for Safari | No single file covers both |
| Editing intermediate | ProRes 422 HQ or DNxHR | Every frame is a keyframe, so scrubbing is fast |
| Archive master | FFV1 version 3 in Matroska | Lossless with per-slice checksums |

Containers are a separate choice:

- **MP4** for delivery. A crash during writing loses the whole file, because the index is written last.
- **Matroska or fragmented MP4** for recording. Both stay readable up to the point of failure.
- **WebM** holds only VP8, VP9 or AV1 with Vorbis or Opus.
- **MPEG-TS** for lossy transport links and older HLS receivers.

## Workflow

1. Pull real client data: browser and OS shares, and which devices have hardware decode. Software AV1 decoding works on a laptop and drains a phone.
2. Ask the client, not a compatibility table. Resolution, frame rate and bit depth all change the answer:

   ```js
   const info = await navigator.mediaCapabilities.decodingInfo({
     type: 'file',
     video: { contentType: 'video/mp4; codecs="av01.0.08M.08"',
              width: 1920, height: 1080, bitrate: 4_000_000, framerate: 30 },
   });
   // use it only if info.supported && info.smooth && info.powerEfficient
   ```

3. Encode the three or four hardest titles you own (grain, sport, screen capture) in each candidate and compare at equal VMAF. Published savings are averages over other people's footage.
4. List fallbacks in `<source>` from most to least efficient, each with a full `codecs` string. Browsers take the first they claim to support.
5. For archives, prove losslessness by comparing `-f framemd5` output of source and copy, not file sizes.
6. Have counsel review HEVC and AV1 patent-pool exposure for commercial products. Terms differ by pool, use and country.

## Pitfalls

- **`canPlayType` returning "maybe"** for a bare `video/mp4` says nothing about the codec inside.
- **10-bit H.264** is not a cheap HDR route. Consumer hardware decoders generally reject High 10; use HEVC or AV1 for 10-bit.
- **The VP9 alpha plane is invisible to ffprobe by default.** It reports `yuv420p`, and the native decoder drops the alpha. Look for the `alpha_mode=1` tag and decode with `-c:v libvpx-vp9`.
- **"Lossless" H.264 with CRF 0 after a pixel-format change** is not lossless: the 4:4:4 or RGB to 4:2:0 conversion already discarded chroma.

## Verify

- Play each output on the oldest supported phone with the battery graph or thermal state in view, for at least ten minutes.
- In Chrome, `chrome://media-internals` names the decoder in use. A software decoder name such as `Dav1dVideoDecoder` on a target you assumed was accelerated fails the decision.
- Kill a recorder mid-write and confirm that the chosen recording container opens.
- Record measured bitrate at equal quality per codec, with the clip names, next to the decision.

## References

- [MDN: web video codec guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Video_codecs)
- [MDN: MediaCapabilities.decodingInfo](https://developer.mozilla.org/en-US/docs/Web/API/MediaCapabilities/decodingInfo)
- [RFC 9043: FFV1](https://www.rfc-editor.org/rfc/rfc9043.html)
