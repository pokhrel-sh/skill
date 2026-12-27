---
name: train-image-classifiers
description: Fine-tune image classifiers with honest splits, suitable augmentation, resolution and decision thresholds. Use when validation accuracy is 99% but the field result is poor, rare classes are ignored, augmentation flips the label, or the model looks at the background. Not for generic freezing and learning-rate schedules; see train-transfer-learning-models.
license: MIT
metadata:
  subcategory: recognition
  technologies: pytorch, torchvision, timm
  stage: implement
  level: mid
  environment: gpu
  tools: python
  outputs: split manifest, trained checkpoint, per-class report, operating thresholds
  related: train-transfer-learning-models, split-data-for-honest-evaluation, preprocess-images-without-artifacts, use-foundation-vision-models, evaluate-vision-models
  version: '1.0'
  provenance: original
---

# Train image classifiers

End state: performance is measured on sources the model never saw, errors per class are acceptable at a chosen threshold, and unfamiliar images can be refused.

## Workflow

1. **Split by origin.** Group by patient, plant, camera, site or video, never by single image. Then search near-duplicates with embeddings across the splits.
2. **Set a baseline in an hour**: frozen foundation features plus logistic regression. If fine-tuning cannot beat it clearly, the limit is the data.
3. **Choose resolution by the size of the evidence.** If lesions are 10 pixels wide at full size, a 224-pixel input erases them. Crop to the object first, then raise resolution.
4. **Choose augmentation by asking a domain expert "does the label survive?"** Flips break text, laterality in X-rays and direction signs. Hue shifts break ripeness and rust. Heavy random crops remove small findings.
5. **Train** with the pretrained weights' own mean, standard deviation and interpolation, and select by the metric you need, such as macro F1 or recall at fixed precision.
6. **Set thresholds** per class on a validation set with realistic class frequencies.

```python
import torch
from torchvision.transforms import v2

train_tf = v2.Compose([
    v2.RandomResizedCrop(384, scale=(0.6, 1.0), antialias=True),
    v2.RandomHorizontalFlip(),
    v2.ColorJitter(brightness=0.3, contrast=0.3),
    v2.ToImage(),
    v2.ToDtype(torch.float32, scale=True),
    v2.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])
```

## Decisions

| Situation | Choice |
|---|---|
| Under about 1,000 images | Linear probe or kNN on frozen features |
| Fine-grained classes | Higher resolution and object crops before a larger model |
| Several labels per image | Sigmoid per class with binary loss, not softmax |
| Imbalance under 1:20 | Plain loss with tuned thresholds |
| Imbalance beyond that | Balanced sampling or logit adjustment, then recalibrate |

## Pitfalls

- **Backgrounds give away the class.** One disease was photographed at one farm, or malignant lesions next to a ruler. Test by masking the object: if accuracy stays high, the model reads the context.
- **`RandomResizedCrop` defaults to a scale down to 0.08.** With small evidence, many training crops show none of it while keeping the label.
- **Evaluation at a slightly higher resolution than training** often helps, because random crops enlarge objects in training. Treat resolution as a parameter to tune after training.
- **`ImageFolder` sorts class names alphabetically**, so adding a class shifts all following indices. Save the mapping inside the checkpoint.
- **Softmax confidence is high on nonsense.** A photo of a shoe gets a plant disease. Add a reject class with varied negatives, or a distance check on features.
- **`model.eval()` forgotten** makes results depend on batch content through batch normalisation.
- **Label noise limits the score.** Have two people relabel 200 validation errors before trying another architecture.
- **Pretrained weights inherit terms from their datasets.** Check that the licence covers your use, not only the library's code licence.

## Verify

- Report per-class precision and recall with counts, on a held-out site or device.
- Look at the 50 most confident errors; they show label problems and shortcuts sooner than averages do.
- Test with production preprocessing and real phone files, including rotated and heavily compressed ones.
- Compare three seeds before claiming that a change of under one point is an improvement.

## References

- [torchvision: transforms v2](https://docs.pytorch.org/vision/stable/transforms.html)
- [timm documentation](https://huggingface.co/docs/timm/index)
- [Fixing the train-test resolution discrepancy](https://arxiv.org/abs/1906.06423)
