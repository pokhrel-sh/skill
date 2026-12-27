---
name: detect-small-and-dense-objects
description: Raise recall on tiny or tightly packed objects in aerial, retail, microscopy or surveillance images through resolution, tiling and matching evaluation. Use when a detector finds large things but misses objects under about 20 pixels, detections stop at 100 or 300 per image, or tiled inference gives duplicates at the seams.
license: MIT
metadata:
  subcategory: recognition
  technologies: sahi, supervision, pytorch, coco
  stage: optimize
  level: senior
  environment: gpu
  tools: sahi, pycocotools, python
  outputs: object-size analysis, tiling configuration, size-bucketed results
  related: train-object-detectors, evaluate-vision-models, process-satellite-imagery, deploy-vision-models-to-edge
  version: '1.0'
  provenance: original
---

# Detect small and dense objects

End state: object size at the network input is known, recall is reported per size, and the added compute is justified by the gain.

## Workflow

1. **Compute sizes after resizing.** An object 12 pixels wide in a 4,000-pixel image is 2 pixels wide in a 640-pixel input. No architecture recovers that.

   ```python
   import numpy as np

   def network_sizes(boxes_wh, image_wh, input_size):
       scale = input_size / np.max(image_wh, axis=1, keepdims=True)
       return np.sqrt(np.prod(boxes_wh * scale, axis=1))  # aim for a median above roughly 16 px
   ```

2. **Remove caps** before judging the model: maximum detections, query count, pre-NMS candidates and the evaluator's own limit.
3. **Raise effective resolution**: crop to the region of interest, then larger input, then tiling. Improve the optics if none is enough.
4. **Train on what you infer.** With tiles at inference, train on tiles of the same size and scale, and include empty tiles.
5. **Only then change the model**: a finer feature level (stride 4), or assignment rules that suit tiny boxes.
6. **Merge detections globally** with tile offsets added, then suppress duplicates once.

## Decisions

| Situation | Choice |
|---|---|
| Objects at 16 to 32 px at input, spread out | Input size 1.5 to 2 times larger |
| Large images, tiny objects | Tiles of 512 to 1,024 px; overlap larger than the largest small object |
| Big and tiny objects together | Tiles plus one pass on the full, reduced image |
| Mostly empty scenes | Cheap first stage proposes regions; detect only there |
| Packed identical objects, count only | Density or point-based counting instead of boxes |

`sahi` does this for several frameworks (`get_sliced_prediction` with `slice_height`, `overlap_height_ratio`). In `supervision`, `InferenceSlicer` defaults to 640-pixel slices, a fixed overlap of 100 pixels and one worker.

## Pitfalls

- **COCO evaluation reads only the top 100 detections per image.** With 400 objects, recall cannot exceed 25%, whatever the model does. Set `params.maxDets`, and note that `summarize()` expects 100 in its default printout.
- **"Small" means under 32 by 32 pixels in the annotated image**, not at the network input. AP-small between datasets of different resolution is not comparable.
- **IoU is harsh on tiny boxes.** A shift of 2 pixels in both directions on a 10-pixel box drops IoU to about 0.47, a miss at 0.5. Annotation jitter alone does this; report AP at 0.3 or centre distance as well.
- **NMS removes true neighbours in dense scenes.** Raise the IoU limit, use Soft-NMS, or an NMS-free model whose query count exceeds the peak object count.
- **Halves at tile borders survive IoU suppression**, because half and full box overlap little. Match by intersection over the smaller area, or drop boxes touching an inner tile edge.
- **False positives grow with tiles.** Each tile adds background, so thresholds chosen on full images are too low.
- **Mosaic and downscaling augmentation** reduce already tiny objects to nothing while keeping the label. Limit the scale range and filter boxes under about 3 pixels.

## Verify

- Plot recall against object size at the input, before and after, with the same number of false positives per image.
- Move the tile grid by half a tile and compare results; unstable counts point to seam handling.
- Count duplicates and halves within one overlap width of tile edges.
- Report seconds and memory per full image, not per tile.

## References

- [SAHI](https://github.com/obss/sahi#readme)
- [Slicing aided hyper inference](https://arxiv.org/abs/2202.06934)
- [pycocotools: evaluation parameters](https://github.com/cocodataset/cocoapi/blob/master/PythonAPI/pycocotools/cocoeval.py)
