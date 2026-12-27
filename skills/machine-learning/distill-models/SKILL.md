---
name: distill-models
description: Train a smaller student from a teacher with soft targets, unlabelled transfer data and correct loss scaling, and prove it beats the same student trained alone. Use when a large or ensemble model is too slow to serve, when a distilled model is no better than training from scratch, or when labels are scarce but raw inputs are plentiful. Not for low-bit weights; see quantize-neural-networks.
license: MIT
metadata:
  subcategory: production
  technologies: pytorch
  stage: optimize
  level: senior
  environment: gpu
  tools: python, pytorch
  outputs: student model, ablation against label-only training, teacher agreement report
  related: quantize-neural-networks, prune-neural-networks, serve-models-at-low-latency, calibrate-predicted-probabilities, train-transfer-learning-models
  version: '1.0'
  provenance: original
---

# Distil models

End state: a student that meets the latency budget and beats an identically sized network trained on the labels alone with the same tuning effort.

## Workflow

1. **Choose the student from the latency budget**, measured on the device at batch size 1. Parameter count predicts latency badly.
2. **Train the label-only control first**, with equal augmentation, schedule and search budget. Without it, any gain may come merely from longer training.
3. **Check the teacher on the transfer data.** Its errors are inherited. Where labels exist and the teacher is confidently wrong, keep the label.
4. **Collect transfer data in volume.** Unlabelled, production-like inputs are the main advantage: the teacher labels them for nothing. This generally does more than any change to the loss.
5. **Cache logits, not probabilities**, in float16 at least. If augmentation is random, run the teacher on the *same augmented view* instead.
6. **Train with a mixed loss:**

   ```python
   import torch.nn.functional as F

   def distillation_loss(student, teacher, labels, T=3.0, alpha=0.7):
       soft = F.kl_div(
           F.log_softmax(student / T, dim=-1), F.log_softmax(teacher / T, dim=-1),
           log_target=True, reduction="batchmean",
       ) * (T * T)
       return alpha * soft + (1 - alpha) * F.cross_entropy(student, labels)
   ```

7. **Search T in 1-10 and alpha in 0.3-1.0** on validation. Then train for longer than feels necessary, since students usually keep improving.

## Decisions

| Situation | Signal to transfer |
|---|---|
| Classification with many related classes | Softened logits |
| Two classes | Little similarity structure to transfer; the gain comes from extra unlabelled data |
| Regression | Teacher predictions, with a bound that ignores a teacher worse than the label |
| Same architecture family, matching stages | Add feature matching through a learned projection |
| Embedding or retrieval models | Similarity matrices or score margins, not raw vectors |
| Boosted-tree ensemble as teacher | Small network or shallow booster on many perturbed inputs |

## Pitfalls

- **`F.kl_div` expects the student first, in log space**, which is the reverse of the usual notation. Swapped arguments still give a falling loss.
- **`reduction="mean"` divides by the number of elements too**, shrinking the soft term by the number of classes. Use `batchmean`.
- **Without the `T * T` factor**, soft gradients fade as T grows, and a temperature search looks as if low values win.
- **Dropout active in the teacher** makes the targets noisy. Put it in `eval()` under `inference_mode`.
- **An overconfident teacher** gives nearly one-hot targets that add nothing beyond labels. Raise T, or use an ensemble.
- **Teacher and evaluation overlap.** If the teacher saw the test rows during training, its soft labels carry them into the student.
- **Licence terms.** Some hosted models forbid using their outputs to train other models. Check before generating targets.

## Verify

- Report three rows over several seeds: teacher, label-only student, distilled student. The third must beat the second by more than seed noise.
- Track agreement with the teacher separately from accuracy. High agreement with flat accuracy means that the teacher is the ceiling.
- Recheck calibration and the rare slices, where compression tends to do the most harm.

## References

- [Hinton et al.: Distilling the knowledge in a neural network](https://arxiv.org/abs/1503.02531)
- [Beyer et al.: A good teacher is patient and consistent](https://arxiv.org/abs/2106.05237)
- [PyTorch: KLDivLoss](https://docs.pytorch.org/docs/stable/generated/torch.nn.KLDivLoss.html)
