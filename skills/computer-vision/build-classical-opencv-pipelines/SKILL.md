---
name: build-classical-opencv-pipelines
description: Solve controlled-scene vision tasks such as measuring, counting, defect finding and template location with OpenCV instead of training a network. Use when lighting and geometry can be fixed, no labels exist, thresholds break between shifts, touching parts count as one, or code fails after moving to OpenCV 5.
license: MIT
metadata:
  subcategory: foundations
  technologies: opencv, python, c++
  stage: implement
  level: mid
  environment: any
  tools: opencv
  outputs: inspection pipeline, parameter file, labelled regression images
  related: calibrate-cameras, enhance-degraded-images, match-features-and-estimate-homography, preprocess-images-without-artifacts, train-object-detectors
  version: '1.0'
  provenance: original
---

# Build classical OpenCV pipelines

End state: the scene does most of the work, each stage can be viewed, parameters live in one file in physical units, and a set of labelled images guards against regressions.

## Decisions

| Situation | Approach |
|---|---|
| Fixed camera, controllable light, clear contrast | Classical, as below |
| Appearance varies: background, viewpoint, deformable objects | Learned detector |
| Texture defects without defect samples | Reference comparison, or anomaly detection |
| Mixed | Classical localisation and measurement, small classifier for the final decision |

## Workflow

1. **Fix the optics first.** Backlight for silhouettes, diffuse dome for shiny parts, low angle for scratches. Lock exposure, gain, white balance and focus. An afternoon here removes weeks of threshold tuning.
2. **Remove the background**, by flat-field division or a reference frame, before thresholding.
3. **Threshold**: Otsu when the histogram has two peaks, `adaptiveThreshold` under uneven light with a block larger than the object's stroke width.
4. **Clean with morphology**, with kernel sizes derived from millimetres per pixel.
5. **Separate and measure:**

   ```python
   import cv2
   import numpy as np

   def parts(mask, min_area):
       dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
       cores = np.uint8(dist > 0.5 * dist.max()) * 255
       n, _, stats, centers = cv2.connectedComponentsWithStats(cores, connectivity=8)
       keep = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= min_area]
       return [centers[i] for i in keep]
   ```

   For real separation boundaries, pass such cores as markers to `cv2.watershed`.
6. **Return a measurement and a reason**, including "cannot judge" when focus or brightness is out of range.

## Pitfalls

- **Label 0 is the background.** Component counts are one too high if it is included.
- **`contourArea` is not a pixel count.** It follows pixel centres: a filled 11 by 11 square gives 100, not 121. For small parts the bias is large; use `countNonZero` or a calibrated correction.
- **Hue runs from 0 to 179 in 8-bit images**, and red wraps around, so it needs two ranges. Hue is noise where saturation is low.
- **Derivatives in `CV_8U` lose half the edges.** Negative gradients are cut to zero; compute in `CV_16S` or `CV_32F`, then `convertScaleAbs`.
- **A threshold relative to the maximum changes meaning** when a larger part enters the frame. Prefer absolute distances in pixels once scale is known.
- **`matchTemplate` tolerates neither rotation nor scale.** Beyond a few degrees use features or shape matching. With `TM_SQDIFF` the best match is the minimum.
- **`minAreaRect` angles changed meaning between versions**, and width and height swap. Derive orientation from the longer side of `boxPoints`.
- **OpenCV 5 moved modules.** Haar cascades, HOG and `cv2.ml` need the contrib build, Caffe and Darknet loaders are gone, and unsupported capture properties return -1 where version 4 returned 0.

## Verify

- Keep at least 200 images covering shifts, batches, dirt and lamp ageing. Report false accepts and false rejects separately; they rarely cost the same.
- Measure one part 30 times with replacement, and check that spread is well below the tolerance, commonly a tenth of it.
- Vary exposure by 20% in both directions and list which parameters fail first.
- Show intermediate images side by side for each failure; a pipeline that shows only its final mask cannot be debugged.

## References

- [OpenCV: image thresholding](https://docs.opencv.org/4.x/d7/d4d/tutorial_py_thresholding.html)
- [OpenCV: watershed segmentation](https://docs.opencv.org/4.x/d3/db4/tutorial_py_watershed.html)
- [OpenCV 4 to 5 migration](https://github.com/opencv/opencv/wiki/OpenCV-4-to-5-migration)
