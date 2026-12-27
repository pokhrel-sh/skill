---
name: record-media-in-browsers
description: Capture camera, microphone or screen with MediaRecorder and get a complete, seekable file to the server. Use when recorded WebM files have no duration or cannot be scrubbed, when only the first chunk plays, when recordings fail on Safari, when long sessions crash the tab, or when the last seconds are missing. Not for frame-level encoding; see use-webcodecs-and-media-source.
license: MIT
metadata:
  subcategory: realtime
  technologies: mediarecorder, getusermedia, webm, mp4, javascript
  stage: implement
  level: mid
  environment: browser
  tools: browser devtools, ffmpeg
  outputs: recorder module, chunk upload, server remux step
  related: use-webcodecs-and-media-source, implement-resumable-file-uploads, fix-audio-video-sync, establish-webrtc-connections
  version: '1.0'
  provenance: original
---

# Record media in browsers

The browser produces a live stream dumped into a file, so plan for three jobs: choose a supported format, get chunks off the device as they arrive, and finish the file on the server.

## Workflow

1. **Ask for what you need and read what you got.** `track.getSettings()` returns the actual resolution and sample rate; constraints without `exact` are wishes. For music or recorded lessons turn off `echoCancellation`, `noiseSuppression` and `autoGainControl`, which are designed for calls and mangle instruments.
2. **Probe formats instead of sniffing the browser**:

   ```js
   const types = ['video/mp4;codecs=avc1.42E01F,mp4a.40.2', 'video/webm;codecs=vp9,opus',
                  'video/webm;codecs=vp8,opus', 'video/webm'];
   const mimeType = types.find((t) => MediaRecorder.isTypeSupported(t));
   const recorder = new MediaRecorder(stream, { mimeType, videoBitsPerSecond: 2_500_000 });
   ```

   Store `recorder.mimeType` with the upload. The server must not assume WebM.
3. **Start with a timeslice** (`recorder.start(5000)`) and upload each `dataavailable` blob with a sequence number. Recording for an hour into one in-memory blob is what kills tabs on phones.
4. **Finish in order.** `stop()` fires a last `dataavailable` and then `stop`. Complete the upload in the `stop` handler, then stop the tracks so the camera light goes off.
5. **Concatenate bytes on the server, then remux**:

   ```bash
   cat part_*.webm > raw.webm
   ffmpeg -i raw.webm -c copy fixed.webm
   ```

   ffprobe shows `N/A` as the duration of a streamed WebM. The copy writes duration and a seek index without re-encoding. Keep `raw.webm` until the result is checked.
6. **Handle endings you did not start**: `track.onended` fires when the user clicks the browser's "Stop sharing" bar, unplugs a device or revokes permission.

## Pitfalls

- **Chunks are not files.** Only the first holds the header. Blobs 2 and later cannot be played, thumbnailed or transcoded alone; for independent pieces, stop and start a new recorder and accept a small gap.
- **Zero-padded names or a sort by number.** `part_10` sorts before `part_2`, and the file corrupts at that point.
- **Screen capture audio** depends on browser, operating system and whether a tab, window or screen is chosen. To combine it with a microphone, mix both in an `AudioContext` through a `MediaStreamAudioDestinationNode`; most recorders keep only one audio track.
- **Background tabs** throttle canvas-based composition to about one frame per second. Move drawing to a worker.
- **Variable frame rate** is normal in the output. Convert to constant before editing.
- **`getUserMedia` is undefined** on plain HTTP except localhost, and in iframes without `allow="camera; microphone"`.

## Verify

- Record 30 minutes on a mid-range phone while watching memory. It stays flat, because chunks leave.
- Kill the tab at minute ten. The server can still build a playable ten-minute file from the parts received.
- `ffprobe` on the final file gives a numeric duration within a second of wall-clock time; seeking to 90% works in Chrome and Safari.
- Clap at the start and the end; picture and sound agree at both.
- Deny permission, unplug the microphone and stop sharing mid-recording. Each shows a specific message and keeps earlier data.

## References

- [MDN: MediaRecorder](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder)
- [W3C MediaStream Recording](https://www.w3.org/TR/mediastream-recording/)
- [MDN: getDisplayMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getDisplayMedia)
