---
name: resample-signals-correctly
description: Convert sample rates without aliasing, imaging, clicks or timing drift, for offline arrays, streams and mismatched clocks. Use when audio plays at the wrong pitch, downsampled sensor data shows slow false oscillations, chunked resampling clicks at block edges, or two devices slowly drift apart. Not for general filtering; see design-digital-filters.
license: MIT
metadata:
  subcategory: signal-processing
  technologies: dsp, python, scipy, audio
  stage: implement
  level: mid
  environment: any
  tools: scipy, soxr or ffmpeg
  outputs: resampling stage, alias measurement, latency figure
  related: design-digital-filters, analyze-spectra-with-fft, fix-audio-video-sync, build-realtime-audio-processing
  version: '1.0'
  provenance: original
---

# Resample signals correctly

End state: output at the new rate whose aliases and images are below a stated level, with length and delay accounted for.

## Workflow

1. **Write the ratio as integers.** 44.1 to 48 kHz is 160/147. If the ratio is not rational, or it drifts, go to the asynchronous case.
2. **Set the anti-alias filter by the lower of the two rates.** Content above half the output rate must be removed before decimation. After it, aliases are indistinguishable from signal and cannot be filtered out.
3. **Select the method:**

   | Situation | Method |
   |---|---|
   | Offline, rational ratio | `scipy.signal.resample_poly(x, up, down)` |
   | Audio quality or streaming | soxr or libsamplerate, keeping one resampler object alive |
   | Large integer decimation | Several stages, for example 100 as 10 x 10 |
   | Periodic data of exact length | `scipy.signal.resample`, an FFT method |
   | Non-uniform timestamps | Interpolate to a finer uniform grid, then low-pass and decimate |
   | Labels, counts, states | Do not filter; use last value, sum or majority per window |

4. **Keep the state in streams.** Create the resampler once and feed blocks to it. A new object for each block restarts the filter with zeros and clicks at every edge.
5. **Compensate for delay.** A linear-phase filter shifts events by half its length. Record that latency so timestamps can be corrected.
6. **For two free-running clocks**, measure the fill level of a buffer between them and steer an asynchronous resampler's ratio slowly. Crystal errors of 50 ppm accumulate 180 ms per hour.

## Pitfalls

- `x[::10]` and pandas `.resample().first()` perform no filtering. That is the usual origin of false slow oscillations.
- `scipy.signal.decimate` defaults to an 8th-order Chebyshev IIR filter with `zero_phase=True`. It is non-causal, and SciPy recommends splitting factors above 13 into several calls.
- FFT resampling assumes the data is periodic, so a start value that differs from the end value rings at both ends.
- `resample_poly` pads with zeros by default. A signal with a large offset shows a droop at both ends; use `padtype="line"` or remove the mean.
- Integer input: convert to float and scale first. Overshoot near full scale clips when written back to int16, so leave about 1 dB or apply a limiter.
- Linear interpolation is a poor low-pass filter. In audio its images are audible, whereas for slowly varying sensor data oversampled many times it is fine.
- Output length is `ceil(n*up/down)`, so repeated conversion of segments accumulates samples. Convert the whole file, or track the fractional position.
- Changing the rate in a file header is not resampling. It alters pitch and duration.

## Verify

- Sweep a sine from zero to half the input rate and view the spectrogram of the output. Lines that reflect downwards are aliases; measure their level.
- A tone just above the new half rate is attenuated by at least the target, for example 80 dB.
- An impulse at a known time appears at the matching time after delay correction.
- Processing in random block sizes gives the same output as one pass.
- Over a one-hour stream, the output sample count matches the expected ratio to within one block.

## References

- [scipy.signal.resample_poly](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.resample_poly.html)
- [scipy.signal.decimate](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.decimate.html)
- [Digital audio resampling, Julius O. Smith](https://ccrma.stanford.edu/~jos/resample/)
