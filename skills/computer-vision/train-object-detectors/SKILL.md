---
name: train-object-detectors
description: Train and select object detectors, from annotation rules and licence choice to thresholds and export. Use when mAP is good but production misses objects, boxes are shifted, a YOLO licence blocks shipping, loss falls while mAP stays at 0, or duplicates remain after inference. Not for tiny objects; see detect-small-and-dense-objects.
license: MIT
metadata:
  subcategory: recognition
  technologies: pytorch, rf-detr, ultralytics, coco
  stage: implement
  level: mid
  environment: gpu
  tools: python, pycocotools
  outputs: annotation guide, dataset checks, trained detector, threshold table
  related: detect-small-and-dense-objects, train-instance-segmentation, evaluate-vision-models, build-labeling-pipelines, deploy-vision-models-to-edge
  version: '1.0'
  provenance: original
---

# Train object detectors

End state: a detector whose licence permits the product, trained on data that passed visual checks, with a threshold per class set from the cost of misses and false alarms.

## Decisions

Settle the licence before the first training run, since weights cannot be relicensed later. State at the end of 2026; read the current file before relying on it.

| Family | Terms |
|---|---|
| Ultralytics YOLO (v8, 11, 26) | AGPL-3.0, also for network use, or a paid enterprise licence |
| RF-DETR Nano to Large, and its segmentation models | Apache-2.0; the `rfdetr[plus]` models use a platform licence |
| D-FINE, DEIM, YOLOX, Detectron2 | Apache-2.0 |
| MMDetection | Apache-2.0, but last released in January 2024; expect dependency work |

Weights can carry separate terms from their training data.

## Workflow

1. **Write annotation rules with pictures**: occluded objects, reflections, groups, truncation, minimum size. Inconsistent rules cap mAP more than architecture does.
2. **Render 100 random labels before training**, after the loader and augmentation. This finds shifted boxes, swapped axes and wrong class ids in minutes.
3. **Split by camera and day.** Consecutive video frames in different splits make mAP meaningless.
4. **Overfit 20 images first.** If mAP does not approach 1, the pipeline is broken; more data will not help.
5. **Train from COCO-pretrained weights** at the production aspect ratio and resolution, with images that contain no objects included as negatives.
6. **Choose thresholds** from precision-recall curves per class on production-like frames.

## Pitfalls

- **Box formats look alike.** COCO is `[x, y, width, height]` from the top-left corner in pixels; YOLO text is centre x, centre y, width, height normalised; Pascal VOC is two corners. A mix-up trains without errors.
- **COCO category ids are arbitrary and may have gaps**, while model outputs are contiguous. mAP of 0 with sensible pictures usually means a missing id mapping.
- **Unlabelled objects are treated as background.** Merging datasets with different class lists teaches the model to suppress classes that one of them left out.
- **EXIF rotation**: the labelling tool rotated the image, the training loader did not. Only phone photos fail.
- **Default thresholds differ by mode.** Ultralytics uses confidence 0.001 for validation and 0.25 for prediction, so validation metrics do not describe the shipped behaviour.
- **NMS settings are part of the model.** YOLO26 uses NMS by default and offers an NMS-free head through `nms=False`; DETR-type models need none. An exported graph may or may not contain it, so duplicates after export are often a missing step.
- **Mosaic distorts the scene statistics.** It is normally turned off for the last epochs (`close_mosaic`, 10 by default in Ultralytics); very short runs may never see plain images.
- **Horizontal flips** are wrong for text, arrows and left/right classes.

## Verify

- Report AP per class and per size on an unseen camera, plus false alarms per hour on empty footage, which is what users notice.
- Inspect missed objects sorted by size, occlusion and brightness; decide on the next labelling batch from this.
- Compare detections from the training framework and from the exported model on 100 images by matched IoU and score.
- Rerun the best setup with another seed before crediting small gains.

## References

- [RF-DETR: README and licence table](https://github.com/roboflow/rf-detr#license)
- [Ultralytics: licence](https://www.ultralytics.com/license)
- [COCO: data format](https://cocodataset.org/#format-data)
- [D-FINE](https://github.com/Peterande/D-FINE)
