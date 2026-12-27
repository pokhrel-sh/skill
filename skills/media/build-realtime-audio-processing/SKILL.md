---
name: build-realtime-audio-processing
description: Write audio callbacks, plugins or AudioWorklet processors that never miss their deadline, with safe communication to the rest of the app. Use when audio crackles, pops or drops out under load, when glitches appear only on battery or slower machines, when moving DSP into AudioWorklet or WebAssembly, or when round-trip latency is too high for monitoring.
license: MIT
metadata:
  subcategory: audio
  technologies: cpp, webaudio, webassembly, coreaudio, wasapi, aaudio
  stage: implement
  level: senior
  environment: desktop, mobile, browser
  tools: realtimesanitizer, profiler, audio loopback
  outputs: real-time safe processor, latency measurement, underrun counters
  related: implement-lock-free-queues, build-shared-memory-ring-buffers, use-atomics-and-memory-ordering, implement-game-audio-with-middleware, compile-libraries-to-webassembly
  version: '1.0'
  provenance: original
---

# Build realtime audio processing

The deadline is the buffer length: 128 frames at 48 kHz gives 2.67 ms, every time. What matters is the worst callback in an hour, not the average one.

## Workflow

1. **Write down the budget**: frames divided by sample rate. Plan to use at most about half of it on the slowest supported machine, because other plugins, the driver and frequency scaling share the rest.
2. **Ban unbounded work from the callback.** No allocation or free, locks, file or network I/O, logging, Objective-C or Swift runtime calls that may lock, and no first-touch page faults. Allocate and touch everything in the prepare step.
3. **Cross threads one way at a time.**
   - Parameters: one atomic per value, smoothed inside the callback over 10 to 50 ms, or every slider move clicks.
   - Events and samples: a single-producer single-consumer ring buffer, power-of-two size.
   - Large state (impulse responses, presets): build it on another thread, publish a pointer atomically, and hand the old object back through a queue to be freed elsewhere.
4. **Accept any block size.** Hosts and operating systems change it mid-stream, and requested sizes are only hints. Process in internal chunks if an algorithm needs a fixed size, and report that delay as latency.
5. **Set flush-to-zero** at callback entry on x86 (`_MM_SET_FLUSH_ZERO_MODE`, `_MM_SET_DENORMALS_ZERO_MODE`). Decaying reverb and filter tails otherwise fall into denormals, and CPU use climbs during silence.
6. **Degrade on purpose.** On an underrun output silence with a short fade, count it, and never block to catch up.

## Browser specifics

- `AudioWorkletProcessor.process()` gets 128 frames by default. Read the length from the array instead of hard-coding it.
- `postMessage` allocates on both sides. For steady traffic use a `SharedArrayBuffer` ring buffer, which requires the page to be cross-origin isolated (COOP and COEP headers).
- Garbage from the worklet's own code causes periodic dropouts: allocate typed arrays in the constructor, and avoid closures and destructuring inside `process()`.
- An `AudioContext` starts suspended until a user gesture. Silence at start-up is usually this, not your DSP.

## Pitfalls

- **`try_lock` looks safe, but unlocking may make a system call** to wake a waiter. Prefer the atomic or queue patterns.
- **Debug builds** can miss deadlines that release builds meet comfortably. Diagnose crackle in an optimised build.
- **Priority inversion** appears only when the machine is busy, so a quiet developer laptop never shows it.
- **Sample rates change** when headphones are plugged in: recompute coefficients and delay lengths off the audio thread.

## Verify

- Build with Clang 20 or later using `-fsanitize=realtime` and mark the callback `[[clang::nonblocking]]`. Any allocation or lock inside it aborts with a stack trace.
- Record the maximum and 99.9th percentile callback time against the budget over 30 minutes, with the UI animating and the CPU loaded.
- Feed silence after a loud signal for a minute; CPU time stays flat.
- Measure round-trip latency with a physical or virtual loopback and an impulse. Reported latency figures often omit converter and driver buffers.
- Automate a parameter from 0 to 1 on a sine and check the spectrogram for vertical click lines.

## References

- [Clang RealtimeSanitizer](https://clang.llvm.org/docs/RealtimeSanitizer.html)
- [MDN: AudioWorkletProcessor.process](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorkletProcessor/process)
- [Android: AAudio](https://developer.android.com/ndk/guides/audio/aaudio/aaudio)
