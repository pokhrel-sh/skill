---
name: calibrate-cameras
description: Calibrate intrinsics, distortion and stereo extrinsics with ChArUco or checkerboards, and prove the result on held-out views. Use when RMS is low but measurements are wrong, focal length comes out absurd, undistorted edges bend, stereo rows do not align, or aruco calibration calls are missing in OpenCV 5. Not for lidar or IMU extrinsics; see calibrate-robot-sensors.
license: MIT
metadata:
  subcategory: geometry
  technologies: opencv, python
  stage: implement
  level: mid
  environment: any
  tools: opencv, printed or etched target
  outputs: calibration file with uncertainties, held-out error report, recalibration rule
  related: calibrate-robot-sensors, estimate-object-6dof-pose, estimate-depth-from-images, implement-visual-odometry
  version: '1.0'
  provenance: original
---

# Calibrate cameras

End state: intrinsics with uncertainties, stored together with resolution, lens and focus setting, and confirmed by measuring a known length that took no part in calibration.

## Workflow

1. **Freeze the optics.** Lock focus, zoom, aperture and digital stabilisation. Autofocus changes focal length ("breathing"), so a calibration made with it on describes no particular state.
2. **Use a rigid, flat target** mounted on glass or aluminium. Measure the printed squares with a calliper; printers rescale pages. ChArUco works when part of the board is outside the frame, which is how you get points into the corners.
3. **Take 20 to 40 sharp views with tilt.** Include angles of 20 to 45 degrees about both axes, several distances, and full coverage of edges and corners.
4. **Detect and solve:**

   ```python
   import cv2

   aruco = cv2.aruco
   board = aruco.CharucoBoard((11, 8), 0.030, 0.022, aruco.getPredefinedDictionary(aruco.DICT_5X5_100))
   detector = aruco.CharucoDetector(board)

   def observe(gray):
       corners, ids, _, _ = detector.detectBoard(gray)
       if ids is None or len(ids) < 12:
           return None
       return board.matchImagePoints(corners, ids)  # object points, image points

   def solve(views, size):
       obj, img = zip(*views)
       return cv2.calibrateCameraExtended(obj, img, size, None, None)
   ```

5. **Remove bad views** by per-view error, then solve again. Do this once; repeated pruning only lowers the number.
6. **For stereo**, calibrate each camera alone, then run `stereoCalibrate` with `CALIB_FIX_INTRINSIC`.

## Decisions

| Lens | Model |
|---|---|
| Normal, up to roughly 90 degrees | Standard 5 coefficients; fix k3 if its deviation exceeds its value |
| Wide, visible residual pattern at the border | `CALIB_RATIONAL_MODEL`, with enough points in the corners |
| Fisheye | `cv2.fisheye`; the standard polynomial diverges |

## Pitfalls

- **Low RMS does not mean a correct focal length.** With only frontal views, distance and focal length trade against each other. In a synthetic test with a true focal length of 800, frontal boards gave RMS 0.27 px and a focal length above 15,000, with a small reported deviation. Tilt is what removes the ambiguity.
- **More distortion coefficients always reduce RMS.** Outside the covered area they fold the image. Undistort a full frame and look at its corners.
- **Intrinsics belong to a resolution and crop.** Scale fx, fy, cx and cy on resize, and shift cx and cy on crop. Video modes often crop the sensor differently from photo modes.
- **Reversed corner order** on symmetric checkerboards corrupts stereo. Use boards with one odd and one even count, or ChArUco.
- **OpenCV 5 removed `calibrateCameraCharuco` and `estimatePoseCharucoBoard`.** Use `matchImagePoints` as above. Corner arrays also have shape (N, 2) there, against (N, 1, 2) in version 4.
- **Rolling shutter and hand-held boards** bend straight lines. Hold the board still for each picture.
- **Paper on cardboard warps** by a millimetre or more; `calibrateCameraRO` can estimate the board's shape in part.

## Verify

- Leave out five views, solve for their pose with the final intrinsics, and compare their error with that of the training views.
- Plot residual vectors over the image. Random directions are good; radial or swirling patterns mean the model is wrong.
- Repeat with a fresh set of pictures. Focal lengths should agree within about 0.5%, or three times the reported deviation.
- Measure a known length at three distances and near the image corner.
- For stereo, check that matching points have the same row within about 0.5 px after rectification.

## References

- [OpenCV: calibration with ChArUco](https://docs.opencv.org/4.x/da/d13/tutorial_aruco_calibration.html)
- [OpenCV: camera calibration functions](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html)
- [OpenCV 4 to 5 migration](https://github.com/opencv/opencv/wiki/OpenCV-4-to-5-migration)
