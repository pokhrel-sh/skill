---
name: train-semantic-segmentation
description: Train per-pixel classifiers for scenes, medical, industrial or aerial images with correct masks, losses and metrics. Use when loss turns NaN with ignore labels, mIoU disagrees between tools, thin structures vanish, borders between tiles show seams, or the model predicts only background. Not for separating individual objects; see train-instance-segmentation.
license: MIT
metadata:
  subcategory: recognition
  technologies: pytorch, torchvision, transformers
  stage: implement
  level: mid
  environment: gpu
  tools: python
  outputs: mask specification, trained model, confusion matrix, stitched inference
  related: train-instance-segmentation, process-satellite-imagery, evaluate-vision-models, preprocess-images-without-artifacts, use-foundation-vision-models
  version: '1.0'
  provenance: original
---

# Train semantic segmentation

End state: masks have one documented encoding, metrics come from one confusion matrix over the full test set, and large images are predicted without visible seams.

## Workflow

1. **Specify the mask**: integer class map, value for "ignore" (255 by convention), rules for borders and mixed pixels. Check `np.unique` of every mask file.
2. **Transform image and mask together**, with nearest neighbour for masks. torchvision v2 does this when the mask is wrapped in `tv_tensors.Mask`.
3. **Sample crops that contain rare classes.** With 1% road pixels, most random crops teach nothing about roads.
4. **Start with cross-entropy plus Dice**, then change one thing at a time.
5. **Predict large images with overlapping windows**, and blend logits using weights that fall towards the window edge.

```python
import torch

def confusion(pred, target, n, ignore=255):
    keep = target != ignore
    idx = target[keep].long() * n + pred[keep].long()
    return torch.bincount(idx, minlength=n * n).reshape(n, n)

def iou_per_class(cm):
    tp = cm.diag().double()
    union = cm.sum(0) + cm.sum(1) - tp
    return torch.where(union > 0, tp / union, torch.nan)  # sum cm over the whole set first
```

## Decisions

| Situation | Choice |
|---|---|
| Few hundred images, regular structure | U-Net type with a pretrained encoder |
| Varied natural scenes | Transformer such as EoMT or Mask2Former on pretrained features |
| Severe imbalance | Crop sampling first, Dice or focal loss second, class weights last |
| Thin lines: cracks, vessels, roads | Higher output resolution, plus a topology-aware loss such as clDice |
| Batch of 1 to 4 per GPU | GroupNorm, or synchronised or frozen batch normalisation |

Check licences as well: NVIDIA's SegFormer code and weights are restricted to non-commercial use, while EoMT and Mask2Former code is MIT.

## Pitfalls

- **Averaging IoU per image is a different metric** from IoU over accumulated counts. Images without a class yield 0/0, which some tools count as 1 and others skip. State the variant.
- **Mean-reduced cross-entropy returns NaN when a batch has only ignored pixels.** One such crop destroys the weights; skip it or guard the division.
- **Pixel accuracy is meaningless under imbalance.** Predicting background everywhere can give 97%.
- **Saving masks as JPEG** creates new values along borders. Use PNG or TIFF, and beware of palettes that viewers rewrite.
- **Predictions come out at a quarter of the resolution** in many models. Upsample logits before `argmax`, not the class map after it.
- **Class weights by inverse frequency** overshoot: rare classes bleed into neighbours. Cap them, or use the square root.
- **Annotators disagree by 1 to 3 pixels on borders.** For small objects this alone limits IoU to perhaps 0.8. Measure agreement between people before setting targets, and consider boundary F-score with tolerance.
- **Hard Dice on empty targets** punishes a single false pixel fully. Add smoothing, or skip empty classes.

## Verify

- Overlay predictions on images at full resolution, and look specifically at borders, thin parts and window joins.
- Evaluate on a held-out region or patient group and show the confusion matrix, not only the mean.
- Predict one large image with two window offsets; disagreement shows remaining context and seam problems.
- Convert to the business quantity, such as road length or lesion area, and report its error too.

## References

- [torchvision: tv_tensors](https://docs.pytorch.org/vision/stable/tv_tensors.html)
- [PyTorch: CrossEntropyLoss](https://docs.pytorch.org/docs/stable/generated/torch.nn.CrossEntropyLoss.html)
- [EoMT in Transformers](https://huggingface.co/docs/transformers/model_doc/eomt)
- [clDice, a topology-preserving loss](https://arxiv.org/abs/2003.07311)
