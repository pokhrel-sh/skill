---
name: port-matlab-code-to-python
description: Port MATLAB code to NumPy and SciPy with numerically verified equivalence, covering defaults that differ silently such as std, percentiles, rounding, windows and array order. Use when translated code runs but results are slightly off, loadmat fails on v7.3 files, filtfilt output differs at the edges, or licences force a move away from MATLAB. Not for speeding up existing NumPy.
license: MIT
metadata:
  subcategory: numeric
  technologies: matlab, python, numpy, scipy
  stage: migrate
  level: mid
  environment: any
  tools: matlab, numpy, scipy, pytest
  outputs: ported functions, golden test data, documented numerical differences
  related: ensure-numerical-stability, benchmark-numerical-kernels-rigorously, characterize-legacy-code-before-change, build-reproducible-r-analysis-packages
  version: '1.0'
  provenance: original
---

# Port MATLAB code to Python

End state: each ported function reproduces recorded MATLAB outputs within a stated tolerance, and every intentional difference is documented.

## Workflow

1. **Record golden data while you still have a licence.** For each function save inputs, outputs *and intermediate values* with `save('case1.mat', '-v7')`. Include odd and even lengths, a row and a column vector, one empty input and one with NaN.
2. **Load it faithfully.** `scipy.io.loadmat(path, squeeze_me=True, struct_as_record=False)` reads up to v7. Files in v7.3 are HDF5: `loadmat` raises `NotImplementedError`, and `h5py` returns arrays with the dimensions **reversed**, so transpose them.
3. **Fix the shape convention once.** MATLAB vectors are 2-D; NumPy's `A[:, 0]` drops to 1-D. Decide that vectors are 1-D throughout, and reshape only at the boundaries.
4. **Port from the leaves up**, comparing at each function. Debugging a whole translated script from its final plot takes far longer.
5. **Work through the table below** in each file before running anything.
6. **Only then make it idiomatic.** Vectorise and rename after the tests are green.

## Differences that raise no error

| MATLAB | Naive Python | Correct |
|---|---|---|
| `std(x)`, `var(x)` | `np.std(x)` divides by N | `ddof=1` |
| `prctile(x, 25)` | `np.percentile(x, 25)` | `method='hazen'` |
| `round(2.5)` is 3 | `np.round(2.5)` is 2 | `np.floor(np.abs(x) + 0.5) * np.sign(x)` |
| `A(:)`, `reshape` | row-major order | `order='F'` |
| `A'` on complex data | `A.T` | `A.conj().T` |
| `sum(A)`, `max(A)`, `mean(A)` | reduce over everything | `axis=0` |
| `uint8(200) + uint8(100)` is 255 | wraps to 44 | clip in a wider type |
| `uint8(2.7)` is 3 | `astype` truncates to 2 | round first |
| `interp1` outside the range gives NaN | `np.interp` repeats the end value | `left=np.nan, right=np.nan` |
| `hann(n)` symmetric | `get_window('hann', n)` is periodic | `scipy.signal.windows.hann(n)` |
| `filtfilt(b, a, x)` | different default padding | `padlen=3*(max(len(a), len(b)) - 1)` |
| `datenum` | day 0 differs | subtract 719529 for days since 1970-01-01 |

## Pitfalls

- **Views share memory.** `b = a[:, 0]; b[0] = 9` changes `a`, whereas MATLAB copies on write. Functions that modify their arguments now affect the caller. Copy at the entry of any function that writes.
- **`A\b` is not always `np.linalg.solve`.** For non-square systems use `lstsq`, and for rank-deficient ones expect a different, equally valid solution: MATLAB returns a basic one, NumPy the minimum-norm one. Compare residuals, not the vectors.
- **Eigenvectors and SVD vectors** may differ in sign, order or scale. Compare reconstructions.
- **Random numbers.** `rand` after `rng(s)` matches `np.random.RandomState(s).random_sample` for a non-zero seed; seed 0 corresponds to 5489. `randn` and `randi` do not match, so save the draws.
- **`length(x)`** is the longest dimension, not the first.
- **End-inclusive ranges.** `x(2:5)` is `x[1:5]`, and `0:0.1:1` includes 1. Use `linspace` for the latter.
- **Automated converters** reproduce the syntax and miss every row in the table.

## Verify

- Parametrise pytest over the golden cases with `np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-12)`. Loosen the tolerance per function with a reason, not globally.
- Compare intermediate arrays first. The earliest mismatch is the bug, and later ones are its consequences.
- Plot the difference of signals rather than overlaying them. Errors at the edges mean padding or windowing; a constant ratio means normalisation.

## References

- [NumPy for MATLAB users](https://numpy.org/doc/stable/user/numpy-for-matlab-users.html)
- [numpy.percentile methods](https://numpy.org/doc/stable/reference/generated/numpy.percentile.html)
- [scipy.signal.filtfilt](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.filtfilt.html)
- [scipy.io.loadmat](https://docs.scipy.org/doc/scipy/reference/generated/scipy.io.loadmat.html)
