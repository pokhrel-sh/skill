---
name: estimate-object-6dof-pose
description: Recover rigid object position and orientation from markers, CAD models or RGB-D, with ambiguity, symmetry and frame conventions handled. Use when a marker pose flips between two orientations, a rendered overlay is mirrored, solvePnP jumps between frames, or a robot grasp is a few centimetres off. Not for human joints; see estimate-human-pose.
license: MIT
metadata:
  subcategory: geometry
  technologies: opencv, python, foundationpose
  stage: implement
  level: senior
  environment: any
  tools: opencv, bop toolkit
  outputs: pose estimator, frame convention record, error report in mm and degrees
  related: calibrate-cameras, calibrate-robot-sensors, manage-robot-transforms-with-tf2, estimate-human-pose, match-features-and-estimate-homography
  version: '1.0'
  provenance: original
---

# Estimate object 6DoF pose

End state: a transform with named source and target frames, an uncertainty or rejection rule, and an accuracy measured on physical references.

## Decisions

| Situation | Approach |
|---|---|
| You may attach something to the object | Fiducial markers; several on different planes, or a ChArUco patch |
| Known CAD model, textured | Feature matches to 3D points, then PnP |
| Known CAD model, no texture, or new objects each week | Render-and-compare methods such as FoundationPose or MegaPose |
| Depth available | Initial pose from any method above, then point-to-plane ICP |
| Symmetric part | Decide which symmetries are equivalent before training or scoring |

FoundationPose is published for non-commercial use only. Clear the licence before prototyping a product on it.

## Workflow

1. **Calibrate first.** One percent error in focal length is one percent error in distance.
2. **Name every transform by both frames**, for example `T_cam_obj`, which maps object coordinates into the camera. Fix the unit (metres) and the quaternion order in one file.
3. **For a flat target, get both solutions** and choose with evidence:

   ```python
   import cv2

   def marker_pose(obj_pts, img_pts, K, dist, min_ratio=2.0):
       n, rvecs, tvecs, errs = cv2.solvePnPGeneric(
           obj_pts, img_pts, K, dist, flags=cv2.SOLVEPNP_IPPE_SQUARE)
       errs = errs.ravel()
       if n == 0 or (n > 1 and errs[1] < min_ratio * errs[0]):
           return None  # ambiguous: use a previous pose, depth or more markers
       return rvecs[0], tvecs[0], errs[0]
   ```

4. **For general points**, use `solvePnPRansac` with `SOLVEPNP_SQPNP` or EPnP, then `solvePnPRefineLM` on the inliers.
5. **Filter in time on the rotation manifold** (slerp or an error-state filter), with outlier rejection. Averaging Euler angles or raw quaternions with mixed signs produces rotations that never occurred.

## Pitfalls

- **A small, frontal planar target has two almost equally good poses.** The flip is geometric, not noise, and smoothing averages two wrong answers. Tilt the target, enlarge it or use non-coplanar points.
- **`SOLVEPNP_IPPE_SQUARE` needs a strict corner order**: top left, top right, bottom right, bottom left, with y up in the object frame. Another order returns a wrong pose without an error.
- **Marker corners are not refined by default.** Set `cornerRefinementMethod` to `CORNER_REFINE_SUBPIX`, or expect noise of several millimetres at a metre.
- **OpenCV and OpenGL cameras disagree.** OpenCV looks along +z with y down, OpenGL along -z with y up. Converting flips y and z of the camera frame; flipping only one mirrors the object.
- **CAD units are often millimetres.** A pose 1,000 times too far away passes the reprojection test perfectly.
- **Low reprojection error says little about depth.** Uncertainty along the optical axis is several times the sideways one.
- **Symmetric objects make losses contradictory.** Use ADD-S or symmetry-aware errors, otherwise training averages the equivalent poses.
- **Hand-eye calibration needs rotation about at least two axes.** Pure translations leave it undetermined.

## Verify

- Place the object at measured offsets on a stage or a grid, and report relative errors in mm and degrees; no absolute ground truth is needed.
- Draw the model outline over the image at full resolution, for near, far and tilted views.
- Leave the object still for 60 s. Report the standard deviation for each axis, and any flips.
- For benchmarks use the BOP error functions (VSD, MSSD, MSPD), so that symmetries are treated correctly.

## References

- [OpenCV: perspective-n-point](https://docs.opencv.org/4.x/d5/d1f/calib3d_solvePnP.html)
- [BOP benchmark](https://bop.felk.cvut.cz/challenges/)
- [FoundationPose repository and licence](https://github.com/NVlabs/FoundationPose)
