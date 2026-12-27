---
name: test-renderers-with-image-diffs
description: Build automated golden-image tests for a renderer with deterministic frames, software rasterisers, perceptual metrics and reviewable failure output. Use when shader or engine changes break visuals unnoticed, image tests fail on each GPU driver, thresholds hide real bugs, or CI machines have no graphics card. For web page screenshots see test-visual-regressions.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: vulkan, direct3d 12, python, flip
  stage: test
  level: mid
  environment: ci
  tools: flip, lavapipe, warp
  outputs: test scenes, reference images, comparison step, review workflow
  related: test-visual-regressions, build-path-tracer, debug-frames-with-renderdoc, fix-flaky-tests, build-perceptual-hash-matching
  version: '1.0'
  provenance: original
---

# Test renderers with image diffs

End state: a visual change cannot merge without a person seeing it, unchanged code produces no failures, and each failure shows where and how the picture differs.

## Workflow

1. **Make frames deterministic.** Fix the time step, random seeds, jitter index, camera, resolution and window scale. Load all assets fully, wait for streaming and pipeline compilation, then render a fixed count of frames so that temporal effects settle.
2. **Prove it.** Render each scene twice on the same machine and require identical bytes. Remaining differences are uninitialised memory or a race, so fix them before adding thresholds.
3. **Write small scenes per feature**: one material grid, one shadow case, one transparent stack. When a full level changes, the cause is unclear; when "clearcoat spheres" changes, it is not.
4. **Choose the device for CI.** A software implementation removes driver variation and needs no GPU: Lavapipe for Vulkan, WARP for D3D12 through `EnumWarpAdapter`.

   ```bash
   VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.x86_64.json ./render_tests --out ./actual
   ```

   The file name varies by distribution. Add nightly runs on real GPUs, because software devices do not reveal vendor faults.
5. **Compare in two stages**: exact equality passes at once; otherwise compute a perceptual metric. NVIDIA's FLIP gives an error map and a mean from 0 to 1.

   ```bash
   pip install flip-evaluator
   flip -r expected/spheres.png -t actual/spheres.png
   ```

6. **Gate on the distribution, not only the mean.** A missing small object barely moves the average. Also limit the number of pixels above a visible error, or the maximum error in blocks.
7. **Publish evidence**: expected, actual, error map and the numbers, as an artefact on the pull request.
8. **Update references explicitly** in the same change, with a named reviewer. Store them in Git LFS or an object store, keyed by device type.

## Pitfalls

- One reference for all GPUs forces loose thresholds. Keep a set per device class, or test only on the software one.
- Comparing tone-mapped 8-bit output hides highlight errors. For lighting tests, store EXR and use the HDR mode.
- Resizing or JPEG-compressing references destroys the comparison.
- Automatic approval of all changes after a driver update can bake in a regression. Update the driver alone, in its own change.
- FLIP depends on an assumed viewing distance, expressed as pixels per degree. Keep it constant between runs.
- Tests that only check "not black" pass on almost any failure.

## Verify

- Introduce known faults: swap a normal channel, remove one light, shift by one pixel, delete one small mesh. Every one must fail with a clear error map.
- Run the unmodified suite 20 times. There should be no failures.
- Look at each new reference by eye next to concept art or a path-traced image before committing it. A golden image of a bug protects the bug.
- Track suite duration, and keep the pull request subset within a few minutes.

## References

- [FLIP: a tool for visualizing and communicating errors](https://github.com/NVlabs/flip)
- [Mesa Lavapipe and LLVMpipe](https://docs.mesa3d.org/drivers/llvmpipe.html)
- [Windows Advanced Rasterization Platform (WARP) guide](https://learn.microsoft.com/en-us/windows/win32/direct3darticles/directx-warp)
