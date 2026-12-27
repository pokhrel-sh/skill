---
name: evaluate-vision-models
description: Measure detectors, segmenters and classifiers with correct COCO settings, slices, confidence intervals and operating-point metrics. Use when mAP differs between tools, pycocotools prints -1 or all zeros, a better mAP performs worse in the field, or a release decision hangs on half a point. Not for tabular metric choice; see choose-ml-evaluation-metrics.
license: MIT
metadata:
  subcategory: deployment
  technologies: pycocotools, faster-coco-eval, python
  stage: test
  level: mid
  environment: any
  tools: pycocotools, python
  outputs: evaluation script, slice report, release gate
  related: analyze-model-errors-by-slice, compare-models-statistically, choose-ml-evaluation-metrics, train-object-detectors, detect-small-and-dense-objects
  version: '1.0'
  provenance: original
---

# Evaluate vision models

End state: one versioned script gives the numbers, the released threshold has its own metrics, and a change counts as better only when its confidence interval says so.

## Workflow

1. **Freeze the test set** by content hash. Take it from sources outside training, and include images without objects.
2. **Freeze the protocol**: input size, resize rule, confidence floor, suppression, maximum detections, treatment of crowd and ignore regions.
3. **Compute the curve metric with a very low confidence floor**, such as 0.001. A floor of 0.25 cuts off the tail of the curve and lowers AP.

   ```python
   from pycocotools.coco import COCO
   from pycocotools.cocoeval import COCOeval

   gt = COCO("test.json")
   dt = gt.loadRes("detections.json")     # bbox is [x, y, w, h] in original pixels
   ev = COCOeval(gt, dt, "bbox")
   ev.evaluate()
   ev.accumulate()
   ev.summarize()

   precision = ev.eval["precision"][:, :, :, 0, 2]  # IoU, recall, class; all sizes, 100 detections
   per_class = {c: precision[:, :, k][precision[:, :, k] > -1].mean()
                for k, c in enumerate(ev.params.catIds)}
   ```

4. **Evaluate the operating point** separately: precision, recall and false alarms per image or per hour at the thresholds that ship.
5. **Slice** by camera, light, size, occlusion and site, with the number of objects in each slice.
6. **Compare models in pairs**, by bootstrap over videos or sites, not over boxes.

## Decisions

| Question | Metric |
|---|---|
| Which model ranks best overall? | AP averaged over IoU 0.50 to 0.95 |
| Is a rough location enough (counting, alarms)? | AP50 or recall at fixed false alarms |
| Do outlines or sizes matter? | AP75, mask AP, boundary measures |
| Does it work in use? | Event recall and false alarms per hour |

## Pitfalls

- **Tools differ legitimately.** Interpolation (101 points in COCO), score floor, maximum detections, crowd handling and resize all change AP by a point or more. Never compare numbers from two evaluators.
- **All zeros** is an id problem: category ids shifted by one, or string image ids. `Results do not correspond to current coco set` means unknown image ids.
- **-1 means no ground truth** in that class or size range, not a bad score. Do not average it in.
- **Images without detections still count.** If the script evaluates only images present in the results, misses disappear.
- **Boxes left in network coordinates** instead of original pixels give low, but not zero, AP, which is mistaken for a weak model.
- **Mean AP weights rare classes equally.** A gain of two points can come from one class with 12 objects. Always print counts.
- **Choosing the threshold on the test set** makes its precision optimistic. Use validation data.
- **Repeated use wears out a test set.** After dozens of comparisons the winner is partly luck. Hold a second set for release.
- **Label errors set a ceiling.** Check the most confident "false positives"; many are missing annotations.

## Verify

- Feed the ground truth as detections with score 1. AP must be 1.0; anything less is a fault in the script or duplicate labels.
- Shift all boxes sideways by 20% of their width, which gives IoU 0.67. AP50 must stay at 1.0 and AP75 must drop to 0, unless objects are packed closely.
- Score the same detections twice after shuffling them; results must agree, apart from ties in confidence.
- Give the 95% interval of the difference between old and new model with every release decision.

## References

- [COCO: detection evaluation](https://cocodataset.org/#detection-eval)
- [cocoeval source](https://github.com/cocodataset/cocoapi/blob/master/PythonAPI/pycocotools/cocoeval.py)
- [faster-coco-eval](https://github.com/MiXaiLL76/faster_coco_eval#readme)
- [TIDE: identifying detection errors](https://arxiv.org/abs/2008.08115)
