---
name: analyze-spectra-with-fft
description: Compute spectra with correct amplitude and density scaling, suitable windows and averaging, and read them without artefacts. Use when FFT peak heights do not match the known signal level, a tone smears across bins, a noise floor moves when the FFT length changes, or an unexpected peak appears. Not for removing frequencies; see design-digital-filters.
license: MIT
metadata:
  subcategory: signal-processing
  technologies: dsp, python, scipy, numpy
  stage: implement
  level: mid
  environment: any
  tools: numpy, scipy
  outputs: calibrated spectrum or psd, window and averaging choice
  related: design-digital-filters, resample-signals-correctly, benchmark-numerical-kernels-rigorously, implement-fixed-point-dsp
  version: '1.0'
  provenance: original
---

# Analyze spectra with the FFT

End state: a plot with units on the vertical axis, checked by recovering a synthetic signal of known amplitude and a noise source of known density.

## Workflow

1. **Decide whether you are measuring tones or noise.** They need different scaling, and no single scaling is right for both.

   | Measuring | Scale | Units | Independent of length |
   |---|---|---|---|
   | Tone amplitude | `2*abs(X)/sum(w)` | V peak | Tone height |
   | Noise density | `2*abs(X)**2/(fs*sum(w**2))` | V^2/Hz | Noise floor |

   Do not double the DC bin, nor the Nyquist bin of an even-length transform.
2. **Set the record length from the required resolution**: `df = fs/N`. Two tones must be several bins apart after windowing. Zero-padding interpolates the plot and adds no resolution.
3. **Remove the mean and any trend** before windowing, or DC leaks into the low bins and hides slow content.
4. **Choose the window.**

   | Window | Worst-case amplitude error between bins | Noise bandwidth | Use |
   |---|---|---|---|
   | Hann | 1.42 dB | 1.5 bins | Default |
   | Flat top | 0.01 dB | 3.77 bins | Calibrating tone levels |
   | Blackman-Harris | 0.83 dB | 2.0 bins | Weak tone beside a strong one |
   | None | 3.92 dB | 1.0 bin | Only when an exact number of cycles fits |

5. **Average for noise.** A single periodogram's standard deviation equals its mean however long the record is. Use Welch's method with 50 percent overlap; the default in SciPy is `nperseg=256`, which is usually too short for low frequencies.

   ```python
   import numpy as np
   from scipy import signal

   fs = 1_000.0
   rng = np.random.default_rng(0)
   x = rng.normal(scale=2.0, size=200_000)
   f, pxx = signal.welch(x, fs=fs, nperseg=4096)
   assert abs(np.trapezoid(pxx, f) - 4.0) < 0.1
   ```

6. **Plot in dB with the reference stated** (dBV, dBFS), together with fs, N, window and number of averages.

## Diagnosing a suspicious peak

- Moves when the sample rate changes while the source is constant: an alias.
- Appears at multiples of fs/2^k: ADC interleaving or a fixed-point artefact.
- Sits at 50 or 60 Hz with odd harmonics: mains pickup.
- Harmonics appear only at a high input level: clipping.
- Skirts around a strong tone: leakage, or clock jitter if they remain with a better window.

## Pitfalls

- Noise level per bin falls by 3 dB each time N doubles in an amplitude spectrum. That is processing gain, not a quieter system.
- `scipy.signal.welch` uses `scaling="density"` by default; reading tone amplitude from it is wrong unless you switch to `"spectrum"`.
- Averaging complex spectra cancels signals with random phase. Average power.
- Timestamps with jitter or gaps break the uniform-sampling assumption. Use Lomb-Scargle, or resample after examining the gaps.
- FFT libraries differ in where they put the 1/N factor. Test a round trip when porting.

## Verify

- A sine of amplitude 1 placed half a bin off-centre reads 1 within the window's stated error.
- White noise of known variance: integrating the density returns that variance.
- Doubling N leaves the tone height (amplitude scale) or floor (density scale) unchanged.
- Parseval holds: the sum of squares in time equals the sum of squared magnitudes divided by N.

## References

- [scipy.signal.welch](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html)
- [NumPy FFT normalisation](https://numpy.org/doc/stable/reference/routines.fft.html)
- [Heinzel et al., spectrum and spectral density estimation by the DFT](https://holometer.fnal.gov/GH_FFT.pdf)
