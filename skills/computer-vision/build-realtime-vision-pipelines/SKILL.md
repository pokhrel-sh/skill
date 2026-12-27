---
name: build-realtime-vision-pipelines
description: Process live camera streams with bounded latency through decode, batching, inference and output stages, including reconnects and frame dropping. Use when delay grows over minutes, RTSP feeds freeze without error, the GPU idles while the CPU is full, or a system for one camera fails at sixteen. Not for shrinking the model; see deploy-vision-models-to-edge.
license: MIT
metadata:
  subcategory: deployment
  technologies: gstreamer, deepstream, opencv, ffmpeg
  stage: implement
  level: senior
  environment: linux, gpu
  tools: gst-launch-1.0, ffprobe, nvidia-smi
  outputs: pipeline with drop policy, latency budget, capacity and soak test report
  related: deploy-vision-models-to-edge, track-multiple-objects, fix-gpu-underutilization-in-training, use-hardware-video-encoding, serve-models-at-low-latency
  version: '1.0'
  provenance: original
---

# Build real-time vision pipelines

End state: the age of each result is bounded and measured, overload drops frames on purpose, and a dead camera is noticed within seconds.

## Workflow

1. **Set the budget** from photons to action: exposure, encoder, network, jitter buffer, decode, preprocessing, inference, tracking, output. Camera encoder and jitter buffer often use more than the model.
2. **Decide the drop policy.** For monitoring, newest frame wins. For recording or counting, nothing may be lost, so capacity must exceed the input rate with a margin.
3. **Separate stages with bounded queues** of 1 to 2 frames.

   ```bash
   gst-launch-1.0 rtspsrc location="$RTSP_URL" protocols=tcp latency=100 ! \
     rtph264depay ! h264parse ! avdec_h264 ! \
     queue leaky=downstream max-size-buffers=1 max-size-bytes=0 max-size-time=0 ! \
     videoconvert ! video/x-raw,format=BGR ! fakesink sync=false
   ```

   In an application, end with `appsink drop=true max-buffers=1 sync=false`.
4. **Keep frames on the GPU** from hardware decode to inference. Copying decoded 4K frames through the CPU can cost more than inference.
5. **Batch across cameras, not across time**, with a deadline of a few milliseconds.
6. **Attach the capture timestamp** to the frame and carry it to the final event.
7. **Supervise each source**: a timeout on "no frame", reconnect with backoff, and tracker reset after a gap.

## Decisions

| Situation | Choice |
|---|---|
| Prototype, one or two cameras | A reader thread that keeps only the latest frame |
| Many streams on NVIDIA hardware | DeepStream, or GStreamer with NVDEC elements |
| Mixed hardware, custom logic | GStreamer or FFmpeg libraries with ONNX Runtime |
| Result needed at 5 fps from a 30 fps camera | Lower the camera's frame rate, or use a second low-rate stream; do not decode what you drop |

## Pitfalls

- **Growing delay means a queue without a limit.** `cv2.VideoCapture` buffers inside its backend, and `CAP_PROP_BUFFERSIZE` is ignored by some of them. OpenCV 5 returns -1 for unsupported properties, version 4 returned 0.
- **A default GStreamer `queue` blocks when full** (200 buffers, 10 MB or 1 s). Blocking moves back to the source, and the delay goes into the network buffers.
- **`read()` can hang for a long time** on a dead stream. Set `CAP_PROP_OPEN_TIMEOUT_MSEC` and `CAP_PROP_READ_TIMEOUT_MSEC`, and watch from another thread.
- **UDP transport shows as grey smears** and ghost detections after packet loss. Prefer TCP, unless the delay on lossy links is worse.
- **Skipping non-key frames before decoding** breaks H.264, because P-frames need their predecessors. Drop after decoding, or decode keyframes only.
- **Python threads share one interpreter lock** in standard builds. Decoding and inference release it, but NumPy-heavy preprocessing in Python does not scale.
- **Asynchronous GPU calls make timings lie.** Synchronise before stopping the clock.
- **Average fps hides stalls.** Report the 99th percentile of result age.

## Verify

- Film a running clock with the camera and photograph clock and output side by side. This gives the true end-to-end delay.
- Run at 1.5 times the planned number of streams for 24 h. Memory, delay and file descriptors must remain flat.
- Unplug a camera, corrupt a stream and restart the switch. Other streams must continue, and the lost one must return by itself.
- Compare drop counters for each stage with the policy.

## References

- [GStreamer: queue element](https://gstreamer.freedesktop.org/documentation/coreelements/queue.html)
- [GStreamer: appsink](https://gstreamer.freedesktop.org/documentation/app/appsink.html)
- [DeepStream: performance guide](https://docs.nvidia.com/metropolis/deepstream/dev-guide/text/DS_Performance.html)
