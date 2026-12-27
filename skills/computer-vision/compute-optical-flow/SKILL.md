---
name: compute-optical-flow
description: Compute and check sparse or dense optical flow for stabilisation, motion cues, warping and tracking with Lucas-Kanade, DIS or RAFT. Use when flow points the wrong way, warped frames tear, RAFT rejects the image size, vectors are too small after resizing, or static scenes show motion.
license: MIT
metadata:
  subcategory: video
  technologies: opencv, torchvision, raft
  stage: implement
  level: mid
  environment: gpu, any
  tools: opencv, python
  outputs: flow module, validity mask, warp-error report
  related: implement-visual-odometry, track-multiple-objects, recognize-actions-in-video, match-features-and-estimate-homography
  version: '1.0'
  provenance: original
---

# Compute optical flow

End state: a flow field with defined direction and pixel unit, plus a mask that marks where it must not be used.

## Decisions

| Need | Method |
|---|---|
| Follow a few hundred corners | Pyramidal Lucas-Kanade (`calcOpticalFlowPyrLK`) |
| Dense, CPU, real time | DIS (`cv2.DISOpticalFlow_create`) |
| Accuracy on large or fine motion, GPU | RAFT in torchvision, or SEA-RAFT (BSD-3-Clause) |
| Points followed through long occlusions | Point trackers; CoTracker is CC BY-NC 4.0, so not for products |
| Camera motion only | A homography from sparse points; dense flow is wasteful |

## Workflow

1. **Write down the convention**: `flow[y, x] = (dx, dy)` moves a pixel of frame 1 to its place in frame 2.
2. **Compute both directions**, and build the validity mask from their disagreement.
3. **Warp backwards.** To rebuild frame 1, sample frame 2 at `x + flow`:

   ```python
   import cv2
   import numpy as np

   dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)

   def sample(image, flow):
       h, w = flow.shape[:2]
       gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
       return cv2.remap(image, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR)

   def flow_with_mask(gray1, gray2):
       fwd, bwd = dis.calc(gray1, gray2, None), dis.calc(gray2, gray1, None)
       round_trip = fwd + sample(bwd, fwd)
       size = np.sum(fwd ** 2, -1) + np.sum(sample(bwd, fwd) ** 2, -1)
       return fwd, np.sum(round_trip ** 2, -1) < 0.01 * size + 0.5
   ```

4. **Rescale properly.** After computing at half resolution, enlarge the field and multiply the vectors by 2.
5. **Remove global motion** when only object motion matters: fit a homography to the flow and subtract it.

## Pitfalls

- **Smearing at object edges is occlusion**, not an error of the method. Background that becomes hidden has no match. Use the mask and fill from another frame.
- **Using forward flow with `remap` in the wrong direction** still looks half right for small motion. The error doubles instead of vanishing.
- **RAFT needs height and width divisible by 8** and inputs in [-1, 1]. Pad, do not resize, and remove the padding from the output. Torchvision's weights contain the transform.
- **RAFT returns a list of refinements.** The last one is the result.
- **Brightness changes break the basic assumption.** Lights, exposure steps and shadows create motion in static scenes. Normalise locally, or use learned models.
- **Lucas-Kanade status 1 does not mean correct.** Add a forward-backward check with a limit near 1 px, and seed new corners when they run out.
- **Blank areas** yield smooth, invented values, because the regulariser fills them in.
- **KITTI stores flow in 16-bit PNG** as `(value - 32768) / 64`, with a validity channel. Reading as 8-bit destroys it.

## Verify

- Shift an image by a known sub-pixel amount and check sign, axis and size.
- Report the mean difference between frame 1 and the warped frame 2 inside the mask, next to the unwarped difference. The first must be clearly smaller.
- On labelled data, report endpoint error for all pixels, for fast ones, and for occluded ones.
- Show flow as colours over a static clip. Anything other than white is noise that later stages will take for motion.

## References

- [torchvision: RAFT](https://docs.pytorch.org/vision/stable/models/raft.html)
- [OpenCV: optical flow tutorial](https://docs.opencv.org/4.x/d4/dee/tutorial_optical_flow.html)
- [KITTI: flow evaluation](https://www.cvlibs.net/datasets/kitti/eval_scene_flow.php)
