---
name: match-features-and-estimate-homography
description: Match keypoints between images and estimate homographies or fundamental matrices robustly for stitching, registration and planar localisation. Use when findHomography returns None or a warped mess, matches look fine but alignment drifts, repeated patterns break matching, or you must choose between SIFT, ORB and LightGlue.
license: MIT
metadata:
  subcategory: geometry
  technologies: opencv, lightglue, python
  stage: implement
  level: mid
  environment: any
  tools: opencv, python
  outputs: matching pipeline, geometric acceptance test, registration error report
  related: reconstruct-3d-with-structure-from-motion, implement-visual-odometry, estimate-object-6dof-pose, calibrate-cameras, compute-optical-flow
  version: '1.0'
  provenance: original
---

# Match features and estimate a homography

End state: each image pair yields a transform that passed geometric checks, or an explicit "no match", never a silently wrong warp.

## Decisions

**Which model fits the scene?**

| Scene | Model |
|---|---|
| Flat object, or camera that only rotates | Homography, 8 degrees of freedom |
| Flat scan or map with no perspective | `estimateAffinePartial2D` (4) or affine (6); fewer parameters, much more stable |
| Scene with depth and a moving camera | Fundamental or essential matrix; a homography fits only one plane |
| Deforming paper or parallax | Local warps or dense flow after a global fit |

**Which features?** SIFT with a ratio test is a strong default, and its patent has expired. ORB suits tight budgets. Learned matchers (LightGlue with DISK or ALIKED) win with large viewpoint and light changes. LightGlue is Apache-2.0, but the SuperPoint weights it is often paired with carry a restrictive licence. OpenCV 5 includes DISK, ALIKED and a LightGlue matcher that load ONNX files.

## Workflow

1. Undistort if the lens is wide, or straight lines bend and no homography fits.
2. Detect with an even spread over the image. Points clustered in one corner give a transform that is right there and wild elsewhere.
3. Match, filter and estimate:

   ```python
   import cv2
   import numpy as np

   def register(gray_a, gray_b, ratio=0.75, px=3.0):
       sift = cv2.SIFT_create(nfeatures=4000)
       ka, da = sift.detectAndCompute(gray_a, None)
       kb, db = sift.detectAndCompute(gray_b, None)
       if da is None or db is None or len(kb) < 2:
           return None
       pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(da, db, k=2)
       good = [m for m, n in pairs if m.distance < ratio * n.distance]
       if len(good) < 15:
           return None
       src = np.float32([ka[m.queryIdx].pt for m in good])
       dst = np.float32([kb[m.trainIdx].pt for m in good])
       H, mask = cv2.findHomography(src, dst, cv2.USAC_MAGSAC, px, maxIters=10000, confidence=0.999)
       if H is None or mask.sum() < 15 or mask.mean() < 0.25:
           return None
       return H
   ```

4. **Reject impossible geometry**: map the four corners, require a convex quadrilateral in the same orientation, a plausible area ratio, and a positive third coordinate for all corners.
5. **Refine** with ECC (`findTransformECC`) or on inliers only, if sub-pixel accuracy is needed.

## Pitfalls

- **ORB descriptors are binary.** They need `NORM_HAMMING`; with `NORM_L2` matching runs and gives rubbish. ORB also stops at 500 features by default.
- **Cross-check and `knnMatch(k=2)` cannot be combined** in `BFMatcher`. Choose the ratio test or cross-check.
- **Points are (x, y), array shapes are (height, width).** `warpPerspective` takes the output size as (width, height).
- **The inlier threshold is in pixels of the image you pass.** After resizing by a half, 3 px means 6 px in the original. Scale H back as well.
- **Repeated patterns** such as windows and tiles fail the ratio test and leave few matches, or agree on a shift by one period. Restrict the search with a prior position.
- **Many inliers on one line or in one small patch** support endless homographies. Check their spread, not only their number.
- **Multiplying homographies along a sequence** accumulates drift; use bundle adjustment for panoramas (`cv2.Stitcher` does).

## Verify

- Mark 10 points by hand in 20 pairs and report the median and the maximum transfer error in pixels.
- Include pairs that do not belong together. Every one must be rejected.
- Blink between the reference and the warped image; ghosting in the corners shows a poor point spread.
- Estimate A to B and B to A, and confirm that the product is close to identity after normalising by the last element.

## References

- [OpenCV: findHomography and USAC](https://docs.opencv.org/4.x/de/d3e/tutorial_usac.html)
- [LightGlue](https://github.com/cvg/LightGlue#readme)
- [MAGSAC++](https://arxiv.org/abs/1912.05909)
