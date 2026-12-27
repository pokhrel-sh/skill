---
name: make-scientific-code-reproducible
description: Make a computational result regenerable by others, from pinned environment and data to controlled threading and BLAS paths, with a stated tolerance. Use when a paper's figure cannot be recreated, results differ between laptop and cluster or between CPU models, the last digits change with thread count, or a journal asks for an artifact. Not for byte-identical software builds, see make-builds-reproducible.
license: MIT
metadata:
  subcategory: rigor
  technologies: python, docker, any
  stage: maintain
  level: mid
  environment: any
  tools: uv, docker, git
  outputs: locked environment, one-command pipeline, provenance record, tolerance policy
  related: manage-random-streams-reproducibly, make-builds-reproducible, containerize-hpc-workloads, ensure-numerical-stability, build-computational-notebooks
  version: '1.0'
  provenance: original
---

# Make scientific code reproducible

End state: a stranger runs one command on a clean machine and gets every reported number within a tolerance you wrote down in advance.

## Workflow

1. **Declare the level you promise**, since cost rises steeply:

   | Level | Promise | Requires |
   |---|---|---|
   | Conclusions | Same findings, new seeds | Enough replications |
   | Tolerance | Same numbers within `rtol` | Locked versions, recorded seeds |
   | Bitwise, same machine type | Identical files | Fixed threads, instruction path and container |

   Bitwise results across CPU families are rarely worth pursuing. Choose the tolerance level by default.
2. **Lock the whole environment.** Commit a lockfile with hashes, install with a command that refuses to update it (`uv sync --locked`, `pip install --require-hashes`), and pin container bases by digest, `image@sha256:...`. Tags move.
3. **Freeze inputs.** Store a checksum per data file and verify it at the start. Query results from a live database need a snapshot.
4. **Build one entry point** from raw data to every figure and table. Anything pasted by hand into the paper will diverge.
5. **Record provenance in each output**: commit hash and a dirty-tree flag, command line, full configuration after defaults, seeds, library versions, CPU model, thread counts.
6. **Rehearse on another machine** with an empty cache and no credentials.

## Where the last digits come from

- **Threaded reductions.** Floating-point addition is not associative, so sums depend on how work is split. Run once with `OMP_NUM_THREADS=1`; if differences vanish, that is the cause. Fix the thread count, or reduce in a fixed block order.
- **CPU dispatch.** BLAS libraries and NumPy select kernels at run time, so an AVX2 and an AVX-512 machine differ with the same container. For diagnosis, set `MKL_CBWR=COMPATIBLE` with MKL, or `OPENBLAS_CORETYPE=Haswell` with a dynamic-architecture OpenBLAS. MKL's setting costs speed.
- **Iteration order.** `os.listdir` and `glob` return files in filesystem order; sets of strings are ordered by a per-process hash. Sort them. `PYTHONHASHSEED=0` is a diagnostic, not a repair.
- **Compiler flags.** `-ffast-math` and `-march=native` make the binary depend on the build host.
- **GPU atomics** accumulate in arbitrary order; framework deterministic modes exist but may be slower or incomplete.

## Pitfalls

- **Notebooks run out of order** hold variables whose cells were deleted. Execute from a fresh kernel in CI before trusting any number in them.
- **Hiding instability behind tolerance.** If last-digit changes grow into 5% changes, the calculation is chaotic or ill-conditioned; report ensemble statistics instead of a single trajectory.
- **A container without its recipe**, or a recipe without the image. The first cannot be modified, the second will not build in five years. Archive both with a DOI-issuing repository, because a Git host is not an archive.
- **Freezing only direct dependencies.** Transitive updates to SciPy or a BLAS change numerics.
- **Test values copied to 15 digits** fail on the next platform and get "updated" without thought.

## Verify

- Run twice on one machine and `diff` outputs. Then use a second CPU model and compare within the tolerance: `np.testing.assert_allclose(new, ref, rtol=1e-8)`.
- Conserved totals and an analytic benchmark run in the same pipeline, so a drifted environment that alters physics is caught even without the reference file.
- Delete all intermediate files and rebuild. Every figure in the paper is regenerated, with none left over from before.
- Change one input byte. The checksum step stops the run.
- Someone outside the project succeeds using only the README.

## References

- [uv: locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)
- [NumPy global state and environment variables](https://numpy.org/doc/stable/reference/global_state.html)
- [OpenBLAS runtime variables](https://github.com/OpenMathLib/OpenBLAS)
- [Docker pull by digest](https://docs.docker.com/reference/cli/docker/image/pull/)
