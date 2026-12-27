---
name: design-digital-filters
description: Specify and design FIR and IIR filters that meet passband, stopband and delay requirements and stay numerically stable. Use when a scipy filter output explodes or returns NaN, a filter delays or smears events, high-order Butterworth coefficients misbehave at low cutoffs, or offline results do not match the real-time version. Not for changing sample rate; see resample-signals-correctly.
license: MIT
metadata:
  subcategory: signal-processing
  technologies: dsp, python, scipy
  stage: design
  level: mid
  environment: any
  tools: scipy
  outputs: filter specification, sos or fir coefficients, response plots
  related: analyze-spectra-with-fft, implement-fixed-point-dsp, resample-signals-correctly, ensure-numerical-stability
  version: '1.0'
  provenance: original
---

# Design digital filters

End state: a filter that meets a written specification, checked on its actual coefficients and in the form in which it will run.

## Workflow

1. **Write the specification as numbers**: sample rate, passband edge and ripple, stopband edge and attenuation, permitted delay, and whether waveform shape matters. "Low-pass at 20 Hz" is not one; the transition width sets the cost.
2. **Look at the signal's spectrum first** to confirm that wanted and unwanted content are separable by frequency. Impulsive noise needs a median filter instead.
3. **Pick the family** from the table below and compute the order: `kaiserord` for FIR, `buttord` or `ellipord` for IIR.
4. **Design IIR filters as second-order sections** with `output="sos"`. The transfer-function form loses precision at high order or low relative cutoff. An 8th-order Butterworth at 20 Hz with a 48 kHz sample rate has poles rounded outside the unit circle in `b, a` form, and the output overflows; the same design in sections is fine.

   ```python
   from scipy import signal

   sos = signal.butter(8, 20, "lowpass", fs=48_000, output="sos")
   state = signal.sosfilt_zi(sos)

   def process(block, state, first):
       if first:
           state = state * block[0]
       return signal.sosfilt(sos, block, zi=state)
   ```

5. **Carry the filter state between blocks.** Restarting from zero at every buffer produces a click or step at the block rate.
6. **Check magnitude, phase and group delay** with `sosfreqz` or `freqz` using the coefficients after any rounding.

## Decisions

| Need | Choose |
|---|---|
| Waveform shape preserved, delay acceptable | Linear-phase FIR; delay is (N-1)/2 samples |
| Lowest latency or CPU | IIR |
| Flat passband | Butterworth |
| Sharpest transition for the order | Elliptic, with ripple in both bands |
| Best step response, little overshoot | Bessel, using `norm="mag"` if you need the -3 dB point at the cutoff |
| Offline, no phase shift | `sosfiltfilt` |
| Remove mains hum | `iirnotch`, plus its harmonics |

## Pitfalls

- **`filtfilt` applies the filter twice.** Attenuation doubles in dB, so the cutoff is -6 dB rather than -3 dB, and the effective order doubles. It is also non-causal: events influence samples before they happen, which leaks the future into features for prediction.
- A real-time port of an offline `filtfilt` pipeline cannot match it. Compare against `sosfilt`.
- `kaiserord` estimates; it does not guarantee. Measure ripple and add taps if short.
- Very narrow FIR filters at high rates need thousands of taps. Decimate, filter, then interpolate.
- Without `fs=`, SciPy expects frequencies normalised to Nyquist, not to the sample rate. Mixing them shifts the cutoff by a factor of two.
- Edge transients last about the impulse-response length. Mark or discard that part instead of analysing it.
- NaN in one input sample poisons an IIR filter permanently. Interpolate gaps before filtering.

## Verify

- Measured passband ripple and stopband attenuation meet the specification at the edges, not only at the centre.
- Feed a sine at the passband edge and another at the stopband edge, and measure their output levels.
- Filtering in blocks of 64 equals filtering the whole array to within rounding.
- All pole magnitudes are below 1 after coefficient quantisation.

## References

- [SciPy signal processing reference](https://docs.scipy.org/doc/scipy/reference/signal.html)
- [scipy.signal.butter notes on sos](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.butter.html)
- [Julius O. Smith, Introduction to Digital Filters](https://ccrma.stanford.edu/~jos/filters/)
