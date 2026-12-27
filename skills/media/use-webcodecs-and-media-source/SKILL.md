---
name: use-webcodecs-and-media-source
description: Decode, process and encode frames in the browser with WebCodecs, and feed custom players through Media Source Extensions. Use when VideoDecoder throws "A key frame is required", when decoding stalls after a few frames, when appendBuffer raises InvalidStateError or QuotaExceededError, or when building a web editor, frame-accurate scrubber or custom player. Not for simple capture; see record-media-in-browsers.
license: MIT
metadata:
  subcategory: realtime
  technologies: webcodecs, mse, javascript, h264, av1
  stage: implement
  level: senior
  environment: browser
  tools: browser devtools, chrome media-internals
  outputs: decode or encode pipeline, buffer management, error handling
  related: record-media-in-browsers, deliver-hls-and-dash-streams, choose-video-codecs-and-containers, build-webgpu-renderer
  version: '1.0'
  provenance: original
---

# Use WebCodecs and Media Source Extensions

Working pipelines have one property in common: every queue is bounded and every frame has exactly one owner that closes it.

## Decisions

- **Playing a stream with your own buffering or ABR**: MSE. The browser handles sync, decoding and output.
- **Touching pixels, exact seeking, transcoding or export**: WebCodecs. You take on demuxing, audio sync and muxing, for which it has no API. Use a maintained library for MP4 and WebM.
- **One thumbnail**: a hidden `<video>` with `requestVideoFrameCallback` is less work.

## Workflow

### WebCodecs

1. Check first with `VideoDecoder.isConfigSupported(config)`, using a full codec string such as `avc1.640028`.
2. **Match the bitstream format to the config.** H.264 from MP4 is length-prefixed and needs `description` set to the bytes of the `avcC` box. Without `description` the decoder expects Annex B start codes. The wrong combination fails with a generic decode error.
3. **Feed under back-pressure and close frames at once**:

   ```js
   const decoder = new VideoDecoder({
     output(frame) { try { draw(frame); } finally { frame.close(); } },
     error(e) { restartFromKeyframe(e); },
   });
   for await (const chunk of chunks) {
     while (decoder.decodeQueueSize > 8)
       await new Promise((r) => decoder.addEventListener('dequeue', r, { once: true }));
     decoder.decode(chunk);
   }
   await decoder.flush();
   ```

4. **Seek** by calling `reset()`, `configure()` again, decoding from the preceding keyframe, and discarding output before the target.
5. Timestamps are **microseconds**. Use the audio clock as master and drop late video.

### Media Source Extensions

1. Wait for `sourceopen`, add a `SourceBuffer`, and append the init segment before any media.
2. Serialise operations. `appendBuffer` and `remove` throw `InvalidStateError` while `updating` is true, so run a promise queue driven by `updateend`.
3. Evict proactively: remove everything more than about 30 s behind `currentTime`. On `QuotaExceededError`, evict and retry the same segment.
4. On iPhone there is no plain `MediaSource`. Use `ManagedMediaSource` (Safari 17.1 and later), obey its `startstreaming` and `endstreaming` events, and either offer an AirPlay source or set `disableRemotePlayback`.

## Pitfalls

- **The freeze after about ten frames** is frames not closed. Decoders have a small fixed pool of output surfaces, and garbage collection will not return them in time. Copies made with `clone()` need closing too.
- **"A key frame is required after configure() or flush()"**: the first chunk after either must be `type: 'key'`. Calling `flush()` periodically to force output therefore breaks delta decoding.
- **Output is in presentation order, input in decode order.** Pass chunks as demuxed; sorting them by timestamp corrupts streams with B-frames.
- **A tiny gap in `buffered`** at a segment join stalls playback silently, with `readyState` 2. Step `currentTime` over gaps shorter than about 0.1 s.
- **Codecs may be reclaimed** in background tabs. The error callback receives `QuotaExceededError`; rebuild instead of showing a failure.

## Verify

- Decode a ten-minute file end to end. The count of output frames equals the demuxer's sample count, and GPU memory stays flat.
- Seek to 100 random timestamps in a clip with burned-in frame numbers and compare the number drawn with the one requested.
- Block the main thread for two seconds: queues stay bounded, and playback recovers in sync.
- Play for an hour in MSE with a watch on `buffered` length; it stays within your window.
- Test one device with hardware decoding disabled, since pool size and speed change.

## References

- [W3C WebCodecs](https://www.w3.org/TR/webcodecs/)
- [W3C Media Source Extensions](https://www.w3.org/TR/media-source-2/)
- [Chrome: video processing with WebCodecs](https://developer.chrome.com/docs/web-platform/best-practices/webcodecs)
- [WebKit: ManagedMediaSource in Safari 17.1](https://webkit.org/blog/14735/webkit-features-in-safari-17-1/)
