---
name: implement-visual-odometry
description: Build or select camera-based ego-motion estimation with keyframes, scale handling, inertial data and correct trajectory evaluation. Use when the path drifts or shrinks at turns, translation always has length 1, tracking is lost on fast rotation, or ATE looks great only after alignment. Not for tuning full SLAM stacks and maps; see tune-lidar-and-visual-slam.
license: MIT
metadata:
  subcategory: geometry
  technologies: opencv, evo, orb-slam3, openvins
  stage: implement
  level: senior
  environment: linux, robotics
  tools: evo, opencv
  outputs: odometry front end and back end, drift report, failure detection
  related: tune-lidar-and-visual-slam, calibrate-cameras, implement-extended-kalman-filters, match-features-and-estimate-homography, compute-optical-flow
  version: '1.0'
  provenance: original
---

# Implement visual odometry

End state: motion with a stated drift per distance, an honest treatment of scale, and a signal for "tracking is not trustworthy".

## Decisions

| Sensors | Scale | Choose when |
|---|---|---|
| One camera | Unknown and drifting | Only relative shape matters |
| Stereo or RGB-D | Known within useful range | Range is under about 40 times the baseline |
| Camera and IMU | Observable once there is acceleration | Drones, handhelds, fast motion |
| Camera and wheel speed | Known on flat ground | Ground vehicles |

Check licences before building on an existing system: ORB-SLAM3, VINS-Fusion and OpenVINS are GPL-3.0; DPVO is MIT and DROID-SLAM BSD-3-Clause.

## Workflow

1. **Calibrate** intrinsics and, with an IMU, camera-to-IMU rotation and time offset. An offset of 5 ms at 100 degrees per second is half a degree.
2. **Front end**: detect corners in a grid for even spread, track with pyramidal Lucas-Kanade, verify by tracking backwards, reject outliers against an essential matrix.
3. **Initialise with enough parallax.** Wait until the median parallax is above about 1 degree, then triangulate.
4. **Track against 3D points with PnP**, not frame to frame. Chaining essential matrices adds a unit step each time.

   ```python
   import cv2

   def two_view(p0, p1, K):
       E, inliers = cv2.findEssentialMat(p0, p1, K, method=cv2.RANSAC, prob=0.999, threshold=1.0)
       good, R, t, _ = cv2.recoverPose(E, p0, p1, K, mask=inliers)
       return R, t, good  # t has length 1: direction only, no distance
   ```

5. **Choose keyframes** by parallax and by share of lost points, not by time.
6. **Optimise a sliding window** of keyframes and points with a robust loss, and marginalise old states.
7. **Report health**: number of inliers, spread, parallax and the condition of the last optimisation.

## Pitfalls

- **`recoverPose` returns a unit translation.** Its length carries no information, and adding such steps gives a path of equal strides.
- **Pure rotation breaks the essential matrix.** The translation direction becomes random while inliers remain high. Test a homography or rotation-only model alongside, and do not triangulate then.
- **Scale drifts at turns** in monocular systems, since old points leave the view at once. The map shrinks or grows from there on.
- **`findEssentialMat` has one focal length in its short form.** Pass the full matrix, or normalised points and a threshold divided by the focal length.
- **Rolling shutter** acts like a wrong calibration that depends on speed. Use global shutter, or model it.
- **Automatic exposure and frame drops** cause sudden losses. Use capture timestamps from the sensor, not arrival times.
- **Moving vehicles that fill the view** become the reference, and a stationary robot "moves". Compare with IMU or wheels.

## Verify

- Evaluate with `evo` on several recorded runs: `evo_ape tum ref.txt est.txt -a` for global error, `evo_rpe tum ref.txt est.txt --delta 10 --delta_unit m` for local drift.
- **State the alignment.** `-a` aligns rotation and translation; adding `-s` also corrects scale and hides exactly the error a monocular system has. TUM files store quaternions with w last.
- Walk a closed loop, and report the end gap as a share of the distance.
- Test standing still, rotating on the spot, a dark corridor and a lens covered for 2 s. The health signal must react in each.
- Run every sequence five times. Multi-threaded systems vary, and a single best run is not a result.

## References

- [evo: evaluation of odometry and SLAM](https://github.com/MichaelGrupp/evo#readme)
- [ORB-SLAM3](https://arxiv.org/abs/2007.11898)
- [OpenVINS documentation](https://docs.openvins.com/)
