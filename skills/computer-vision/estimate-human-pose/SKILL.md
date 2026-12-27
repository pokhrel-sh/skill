---
name: estimate-human-pose
description: Estimate 2D or 3D human keypoints from images and video with suitable model type, evaluation and temporal filtering. Use when left and right limbs swap, skeletons jitter, joint angles are unreliable, people overlap, keypoints are mirrored after flip augmentation, or a 3D pose looks fine from the front only. Not for rigid objects; see estimate-object-6dof-pose.
license: MIT
metadata:
  subcategory: recognition
  technologies: mmpose, vitpose, mediapipe, pytorch
  stage: implement
  level: mid
  environment: gpu, mobile
  tools: python, pycocotools
  outputs: pose pipeline, OKS report, filtered trajectories
  related: recognize-actions-in-video, estimate-object-6dof-pose, track-multiple-objects, process-motion-sensor-data, evaluate-vision-models
  version: '1.0'
  provenance: original
---

# Estimate human pose

End state: keypoints with usable confidences, smoothed without visible lag, and an error stated in the unit of the application, such as degrees at the knee.

## Decisions

| Situation | Choice |
|---|---|
| Few people, quality first | Top-down: person detector, then pose per crop |
| Crowds, constant run time | One-stage or bottom-up |
| One person on a phone | MediaPipe Pose or a small real-time model |
| Joint angles for coaching | 2D from a fixed side view, or several cameras; single-view depth is the weakest axis |
| Clinical use | Marker-based validation, and regulatory review |

Code and weights differ in terms: ViTPose code is Apache-2.0, YOLO pose models are AGPL-3.0, and MMPose is Apache-2.0 with its last release in July 2024.

## Workflow

1. **Choose the keypoint set first.** COCO's 17 points have no feet, hands or spine. Ankle angle or heel lift needs whole-body or foot sets.
2. **Fix the detector.** In top-down systems a crop that cuts off a foot cannot be repaired; enlarge boxes by about 25% and keep the crop's aspect ratio equal to the model's (3:4 is common).
3. **Track people**, then keep one filter state per person and joint.
4. **Smooth with the One Euro filter**: it filters strongly at low speed and weakly at high speed. A moving average delays exactly the fast movements of interest.
5. **Compute angles from filtered points only when all three joints exceed the confidence limit**; otherwise return "unknown".

```python
import numpy as np

COCO_FLIP = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15]

def flip_keypoints(kpts, width):          # kpts: (17, 3) x, y, visibility
    out = kpts[COCO_FLIP].copy()
    seen = out[:, 2] > 0
    out[seen, 0] = width - 1 - out[seen, 0]
    return out
```

## Pitfalls

- **Mirroring without swapping indices** trains the model to confuse sides. Loss still falls; left/right errors near 50% on back views give it away.
- **Visibility has three values** in COCO: 0 not labelled, 1 labelled but hidden, 2 visible. Points with 0 have coordinates (0, 0), which must not enter the loss.
- **Heatmap `argmax` is quantised** to the heatmap grid, normally a quarter of the input, so joints snap by 4 pixels. Decode with sub-pixel refinement or use a coordinate-classification head.
- **OKS uses joint-specific tolerance.** Hips have a sigma of 0.107 and eyes 0.025, so an average OKS of 0.75 permits large hip errors. COCO's constants do not carry over to custom keypoints.
- **Confidence is not visibility.** Hidden joints are often guessed with high scores from body symmetry.
- **3D from one view is relative to the root and ambiguous in scale.** Check it from a side view; errors lie mostly along the camera axis.
- **Clothing, side views and floor exercises** are rare in the training sets. People lying down fail first.

## Verify

- Label 300 frames from the real camera setup and report OKS AP plus the median angle error for the joints you use.
- Hold a static pose for 10 s and measure jitter; then a quick movement, and measure the delay added by the filter.
- Count left/right swaps per minute, separately for front, side and back views.
- Play the skeleton over the video at half speed. Swaps and stuck points are clear to the eye and hidden in averages.

## References

- [COCO: keypoint evaluation](https://cocodataset.org/#keypoints-eval)
- [ViTPose in Transformers](https://huggingface.co/docs/transformers/model_doc/vitpose)
- [One Euro filter](https://gery.casiez.net/1euro/)
- [MMPose documentation](https://mmpose.readthedocs.io/en/latest/)
