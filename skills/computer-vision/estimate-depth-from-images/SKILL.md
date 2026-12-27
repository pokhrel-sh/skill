---
name: estimate-depth-from-images
description: Get depth from stereo pairs or a single image, keeping relative, metric and disparity outputs apart and licences clean. Use when a depth map looks right but distances are wrong, StereoSGBM values are 16 times too big, monocular depth flickers in video, or you must decide between stereo, Depth Anything, Depth Pro and a depth sensor.
license: MIT
metadata:
  subcategory: geometry
  technologies: opencv, depth-anything, pytorch
  stage: design
  level: mid
  environment: gpu, any
  tools: python, opencv
  outputs: depth method decision, metric depth pipeline, error by distance report
  related: calibrate-cameras, reconstruct-3d-with-structure-from-motion, validate-robot-sensor-fusion, use-foundation-vision-models
  version: '1.0'
  provenance: original
---

# Estimate depth from images

End state: it is documented whether values are metric depth, relative depth or disparity, and the error is known at each working distance.

## Decisions

| Need | Method |
|---|---|
| Distances you will act on, up to roughly 10 to 20 m | Calibrated stereo or an active sensor |
| Ordering, blur effects, segmentation cue | Relative monocular model |
| Rough metric depth from one camera | Metric monocular model with the true focal length, then a scale check |
| Static scene, moving camera | Multi-view reconstruction |

Licences at the end of 2026: Depth Anything V2 Small is Apache-2.0, while its Base, Large and Giant weights are CC BY-NC 4.0. In Depth Anything 3, Small, Base and the `DA3METRIC-LARGE` and `DA3MONO-LARGE` weights are Apache-2.0, and DA3-Large and Giant are non-commercial. Check the card of the exact checkpoint.

## Workflow

1. **Set the error budget.** For stereo, depth error grows with the square of distance: `dZ = Z^2 / (f * B) * dd`. With f = 800 px, B = 0.12 m and a matching error of 0.25 px, that is about 0.26 cm per metre squared: 1 cm at 2 m, 26 cm at 10 m.
2. **Rectify and match** (stereo):

   ```python
   import cv2
   import numpy as np

   block, channels = 5, 1
   sgbm = cv2.StereoSGBM_create(
       minDisparity=0, numDisparities=128, blockSize=block,
       P1=8 * channels * block ** 2, P2=32 * channels * block ** 2,
       disp12MaxDiff=1, uniquenessRatio=10, speckleWindowSize=100, speckleRange=2)

   def stereo_depth(left, right, focal_px, baseline_m):
       disparity = sgbm.compute(left, right).astype(np.float32) / 16.0
       return np.where(disparity > 0, focal_px * baseline_m / np.maximum(disparity, 1e-6), np.nan)
   ```

3. **Align a relative model.** Many predict inverse depth up to an unknown scale and shift. Fit `1/Z = a * prediction + b` on a few known points, per image, robustly.
4. **Mask what cannot be known**: sky, mirrors, glass, saturated areas, occlusion borders.
5. **For video**, use a model with temporal consistency, or carry scale and shift over time.

## Pitfalls

- **StereoSGBM returns 16-bit fixed point with 4 fractional bits.** Forgetting to divide by 16 gives depth 16 times too small.
- **`numDisparities` sets the nearest distance.** At 128 with the figures above, nothing closer than 0.75 m can be matched. It must be a multiple of 16, and leaves an empty strip at the left border.
- **Inverse depth plotted as depth** looks plausible, with near and far reversed. Check with one near and one far object.
- **Metric models assume a camera.** Cropping or zooming changes the apparent focal length, and predictions scale with it. Pass the intrinsics if the model accepts them.
- **Fitting scale on the test image flatters a model.** Published relative results are aligned to ground truth per image, which production cannot do.
- **Flat posters and screens get depth.** A single-image model reports the scene in the picture.
- **Blending at borders makes flying points** between foreground and background. Filter by depth gradient before building a point cloud.
- **Repeated patterns and blank walls** give confident but wrong stereo matches; a left-right check removes most of them.

## Verify

- Measure a flat board at 1, 2, 5 and 10 m with a laser meter, and plot bias and spread against distance.
- Turn depth into a point cloud and view it from the side. Bent walls and tilted floors do not show in a coloured depth map.
- Report absolute relative error with and without per-image alignment.
- Test on your own hard cases: night, rain, glass doors, repeated shelves.

## References

- [OpenCV: StereoSGBM](https://docs.opencv.org/4.x/d2/d85/classcv_1_1StereoSGBM.html)
- [Depth Anything 3: model cards and licences](https://github.com/ByteDance-Seed/Depth-Anything-3#readme)
- [Depth Anything V2](https://github.com/DepthAnything/Depth-Anything-V2#readme)
