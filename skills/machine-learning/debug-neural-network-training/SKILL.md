---
name: debug-neural-network-training
description: Diagnose a network that does not learn, diverges, produces NaN or stalls, through an ordered set of checks from data to optimiser. Use when loss is flat, stuck at log(num_classes), spikes to NaN, falls while accuracy stays constant, or training works in one codebase and not another. Not for slow training; see fix-gpu-underutilization-in-training.
license: MIT
metadata:
  subcategory: training
  technologies: pytorch
  stage: debug
  level: mid
  environment: any
  tools: python, pytorch
  outputs: root cause, minimal failing batch, regression checks
  related: train-with-mixed-precision, structure-pytorch-training-code, tune-hyperparameters-efficiently, fix-gpu-underutilization-in-training, ensure-numerical-stability
  version: '1.0'
  provenance: original
---

# Debug neural network training

End state: a named cause shown by a test that fails before the fix and passes after it, not a learning rate that happens to work.

## Workflow

Run these in order. Each step assumes the ones above passed.

1. **Look at the actual batch**, decoded back from the tensor just before `model(x)`. Check the pairing of inputs and labels, value range, dtype and padding.
2. **Check the initial loss.** For balanced K-class cross-entropy it is `ln(K)`: 2.303 for 10, 6.908 for 1000. Higher means bad initialisation or scaling. *Staying* there means the output ignores the input.
3. **Zero the inputs and train.** If the loss is the same as with real data, information never reaches the head.
4. **Overfit one batch** of 8 to 32 examples with dropout, augmentation and weight decay off. Loss should approach zero in a few hundred steps. If it does not, stop looking at hyperparameters.
5. **Inspect gradients per layer** after one backward: `None` means detached or unused, exactly zero means dead or masked.
6. **Check the update ratio**, `(lr * grad).norm() / weight.norm()` for plain SGD, or the actual weight change for Adam. About 1e-3 is a healthy start; 1e-1 is about to diverge; 1e-6 is frozen.
7. **Then sweep the learning rate** over decades, and only then change the architecture.

## Reading symptoms

| Symptom | Look at |
|---|---|
| Constant at `ln(K)` | Labels shuffled against inputs, detached graph, optimiser holding other parameters |
| Loss falls, accuracy fixed | Metric bug, or imbalance with argmax |
| NaN at step 1 | Bad input, `log(0)`, division by a zero count |
| NaN after thousands of steps | Rare batch, float16 overflow, missing warm-up |
| Training fine, evaluation terrible | `model.eval()` missing, BatchNorm statistics, different preprocessing |
| Evaluation better than training | Dropout and augmentation; often normal |
| Sawtooth every epoch | Order repeats, or the last partial batch is tiny |

## Pitfalls

- **`CrossEntropyLoss` takes logits.** Applying softmax first still trains, slowly and to a worse plateau, so nothing looks broken.
- **Shape broadcasting in regression.** Prediction `(N, 1)` minus target `(N,)` gives an `(N, N)` matrix and a model that predicts the mean. PyTorch only warns.
- **Clipping hides the cause.** It turns an explosion into a stall. Log the norm *before* clipping, which is what `clip_grad_norm_` returns.
- **`sqrt` and `norm` have infinite or NaN gradients at zero**, and `torch.where` does not protect you: the unused branch still backpropagates NaN. Make the input safe before the operation.
- **`detect_anomaly` finds the backward operation, not the origin**, and is very slow. Save the first non-finite batch and replay it.

```python
loss = criterion(model(x), y)
if not torch.isfinite(loss):
    torch.save({"x": x, "y": y, "model": model.state_dict(), "step": step}, "bad_batch.pt")
    raise RuntimeError(f"non-finite loss at step {step}")
```

## Verify

- The one-batch overfit runs in CI on CPU in seconds.
- Reverting only the fix brings back the original symptom.
- Three seeds reach a similar loss at a fixed step.

## References

- [Karpathy: A recipe for training neural networks](https://karpathy.github.io/2019/04/25/recipe/)
- [PyTorch: autograd mechanics](https://docs.pytorch.org/docs/stable/notes/autograd.html)
- [Google: deep learning tuning playbook](https://github.com/google-research/tuning_playbook)
