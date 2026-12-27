---
name: train-instance-segmentation
description: Train models that return one mask per object, with correct polygon or RLE handling, mask resolution and evaluation. Use when touching objects merge, mask edges are blocky, box AP is high but mask AP low, COCO RLE decoding fails, or you must choose between Mask R-CNN, YOLO, RF-DETR and SAM-based approaches.
license: MIT
metadata:
  subcategory: recognition
  technologies: pytorch, coco, rf-detr, ultralytics
  stage: implement
  level: mid
  environment: gpu
  tools: python, pycocotools
  outputs: verified mask dataset, trained model, mask and boundary metrics
  related: train-object-detectors, train-semantic-segmentation, use-foundation-vision-models, evaluate-vision-models, build-labeling-pipelines
  version: '1.0'
  provenance: original
---

# Train instance segmentation

End state: every object has its own mask at the resolution the application needs, and quality is reported by mask and boundary, not only by box.

## Decisions

| Situation | Choice |
|---|---|
| Objects rarely touch, one class | Semantic segmentation plus connected components; simpler and often enough |
| Real-time, medium mask quality | One-stage models such as RF-DETR-Seg (Apache-2.0) or YOLO segmentation (AGPL-3.0) |
| High-quality outlines, offline | Mask2Former type, or a detector whose boxes prompt SAM 2 |
| Dense, roundish items such as cells | Flow or star-convex methods (Cellpose, StarDist) |
| Long, thin, crossing objects | Rotated boxes or keypoints; box-based masks fail where boxes nearly coincide |

## Workflow

1. **Define an instance**: is a fruit split by a branch one object? In COCO polygons it is one annotation with several polygons.
2. **Bootstrap masks** with a promptable model from boxes, then correct by hand. Track editing time and correction rate, since quietly accepted masks carry the model's bias.
3. **Check the encoding** by drawing decoded masks:

   ```python
   from pycocotools import mask as mask_utils

   def decode(segmentation, h, w):
       if isinstance(segmentation, list):          # polygons
           rle = mask_utils.merge(mask_utils.frPyObjects(segmentation, h, w))
       elif isinstance(segmentation["counts"], list):  # uncompressed RLE
           rle = mask_utils.frPyObjects(segmentation, h, w)
       else:
           rle = segmentation
       return mask_utils.decode(rle)
   ```

4. **Train at an input size where the smallest object spans at least about 30 pixels**, otherwise its mask has only a few output cells.
5. **Tune in order**: detection threshold, duplicate suppression, mask threshold.

## Pitfalls

- **Mask resolution is set by the head, not by the image.** Mask R-CNN predicts 28 by 28 per object; YOLO prototypes are a quarter of the input. Large objects therefore have the roughest outlines. Upsample before thresholding, or refine with a second model.
- **Training targets are reduced as well.** Ultralytics uses `mask_ratio=4`, and `overlap_mask=True` merges all masks into one image, so where masks overlap the smaller object is kept on top.
- **RLE is column-major**, and `size` is `[height, width]`. NumPy arrays must be Fortran-ordered `uint8` for `encode`. A transposed mask is the typical symptom.
- **RLE `counts` are bytes** in Python and break `json.dump`; decode them to ASCII first.
- **Polygons cannot represent holes** in COCO. A ring becomes a disc unless RLE is used.
- **NMS on boxes deletes real neighbours** when objects cross diagonally. Use mask IoU for suppression, or an end-to-end model.
- **Mask IoU saturates for large objects.** Errors of 20 pixels at the edge hardly change it. Add Boundary IoU when outlines matter.
- **Copy-paste augmentation** helps with rare classes, but hard seams become a cue; vary blending and scale.

## Verify

- Compare box AP with mask AP on the same detections. A wide gap points to mask resolution or annotation rules, not to detection.
- Count objects per image and plot against truth; merging and splitting show here first.
- Zoom to 100% on ten large and ten touching objects.
- Encode, decode and compare the entire dataset once: area must match within one or two pixels.

## References

- [COCO mask API](https://github.com/cocodataset/cocoapi/blob/master/PythonAPI/pycocotools/mask.py)
- [Mask R-CNN](https://arxiv.org/abs/1703.06870)
- [Boundary IoU](https://arxiv.org/abs/2103.16562)
- [Ultralytics: segmentation task](https://docs.ultralytics.com/tasks/segment/)
