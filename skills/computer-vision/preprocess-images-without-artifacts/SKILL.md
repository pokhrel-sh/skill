---
name: preprocess-images-without-artifacts
description: Load, resize, colour-convert and normalise images identically in training and serving, without aliasing, wrong channels or lost orientation. Use when accuracy drops after export, OpenCV and PIL give different results, thumbnails show moire, images arrive sideways, or 16-bit files turn white. Not for restoring bad captures; see enhance-degraded-images.
license: MIT
metadata:
  subcategory: foundations
  technologies: opencv, pillow, torchvision, numpy
  stage: implement
  level: mid
  environment: any
  tools: python
  outputs: single preprocessing function, golden tensors, parity test
  related: prevent-training-serving-skew, train-image-classifiers, manage-color-profiles-in-images, enhance-degraded-images, deploy-vision-models-to-edge
  version: '1.0'
  provenance: original
---

# Preprocess images without artifacts

End state: one written specification covers decode to tensor, each runtime reproduces it within a tolerance, and stored golden tensors prove it.

## Workflow

1. **Write the contract**: decoder, orientation, colour space, bit depth, resize filter with antialiasing, crop or pad rule, pad value, scale, mean and standard deviation, layout, dtype. Missing lines are where the skew hides.
2. **Take pretrained values from the weights**, not from memory. In torchvision, `weights.transforms()` returns the exact inference transform.
3. **Decode safely**: apply orientation, convert to the expected colour space, composite alpha on a known background, check for `None`.
4. **Resize once**, directly to the target size, with a filter that averages when shrinking.
5. **Store 10 golden inputs with their tensors** and compare every runtime against them.

```python
import cv2
import numpy as np

def letterbox(bgr, size=640, pad=114):
    h, w = bgr.shape[:2]
    scale = min(size / h, size / w)
    nh, nw = round(h * scale), round(w * scale)
    interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    canvas = np.full((size, size, 3), pad, np.uint8)
    top, left = (size - nh) // 2, (size - nw) // 2
    canvas[top:top + nh, left:left + nw] = cv2.resize(bgr, (nw, nh), interpolation=interp)
    return canvas, scale, (left, top)  # needed to map boxes back
```

## Decisions

| Operation | Filter |
|---|---|
| Shrinking photographs | Area, or a Pillow/torchvision filter with antialiasing |
| Enlarging | Bilinear or bicubic; `INTER_AREA` degenerates to nearest neighbour here |
| Label masks and depth with holes | Nearest neighbour only |
| Matching an existing model | Whatever it was trained with, even if it is worse |

## Pitfalls

- **`cv2.INTER_LINEAR` does not antialias.** Shrinking 5 times samples isolated pixels, whereas Pillow's bilinear widens its support. This is the most common cause of notebook versus C++ differences.
- **OpenCV reads BGR.** A swapped model still works, only somewhat worse, so nothing fails visibly. OpenCV 4.11+ and 5 offer `cv2.IMREAD_COLOR_RGB`.
- **Orientation handling differs.** `cv2.imread` applies the EXIF tag by default, but `IMREAD_UNCHANGED` does not, and Pillow never does without `ImageOps.exif_transpose`. Boxes annotated in one viewer then miss in another.
- **`Image.convert("L")` clips 16-bit data to 255** instead of scaling it. Medical, thermal and depth images turn white. Scale explicitly with fixed limits.
- **`convert("RGB")` drops alpha** and exposes hidden colours in transparent pixels.
- **Integer arithmetic wraps in NumPy and saturates in OpenCV.** `uint8` 250 + 10 gives 4 in one and 255 in the other.
- **Bilinear resizing of labels invents classes**: between 1 and 3 it writes 2, a valid but wrong id.
- **JPEG decoders differ by a level or two** per pixel. Allow for that in tests, and do not hash pixels.
- **OpenCV 5 changed results** of `INTER_NEAREST`, `warpAffine` and `remap` slightly. Regenerate golden files when upgrading, and look at the differences first.

## Verify

- Maximum absolute difference between runtimes stays under a stated limit, such as 2/255 before normalisation; then compare logits and top-1 agreement on 1,000 images.
- Feed an asymmetric test card (red corner top left, text, EXIF orientation 6) and view the final tensor converted back to an image.
- Shrink a fine checkerboard 4 times. A flat grey is right; stripes mean aliasing.
- Map predicted boxes back to original coordinates and draw them on non-square images.

## References

- [OpenCV: imread flags](https://docs.opencv.org/4.x/d8/d6a/group__imgcodecs__flags.html)
- [Pillow: concepts, filters](https://pillow.readthedocs.io/en/stable/handbook/concepts.html#filters)
- [torchvision: models and inference transforms](https://docs.pytorch.org/vision/stable/models.html)
