---
name: scale-training-with-ddp-and-fsdp
description: Move single-GPU PyTorch training to multiple GPUs or nodes with DDP or FSDP2, covering launch, samplers, accumulation, clipping, checkpoints and hangs. Use when a model no longer fits one GPU, when a multi-GPU job hangs or diverges from the single-GPU run, or when replacing the deprecated FullyShardedDataParallel. Not for GPU idle time on one device; see fix-gpu-underutilization-in-training.
license: MIT
metadata:
  subcategory: training
  technologies: pytorch, nccl
  stage: implement
  level: senior
  environment: gpu cluster
  tools: torchrun, python
  outputs: distributed entry point, sharded checkpoint, scaling measurements
  related: structure-pytorch-training-code, fix-gpu-underutilization-in-training, train-with-mixed-precision, write-slurm-job-scripts, debug-mpi-hangs
  version: '1.0'
  provenance: original
---

# Scale training with DDP and FSDP

End state: an N-GPU run whose loss curve matches the single-GPU run at equal global batch, with measured scaling efficiency and a checkpoint that loads on a different GPU count.

## Choose

| Condition | Use |
|---|---|
| Model, gradients and optimiser state fit on one GPU | DDP; it is simpler and communicates less |
| They do not fit, but one layer's parameters do | FSDP2 (`fully_shard`) |
| Barely over the limit | First try mixed precision, activation checkpointing and a smaller micro-batch, with DDP |
| A single layer is too large, or thousands of GPUs | Tensor or pipeline parallelism on top |

`FullyShardedDataParallel` (FSDP1) is deprecated. New code uses `fully_shard`.

## Workflow

1. **Launch with torchrun** and read `LOCAL_RANK` from the environment:

   ```bash
   torchrun --standalone --nproc-per-node=gpu train.py --config "$CONFIG"
   ```

2. **Shard the data.** Use `DistributedSampler` and call `sampler.set_epoch(epoch)` before each epoch's iterator; without it, every epoch has the same order.
3. **Wrap in the right order.**
   - DDP: move to device, convert to `SyncBatchNorm` if needed, wrap, *then* `torch.compile`, so that graph breaks align with the gradient buckets.
   - FSDP2: shard bottom-up (each block, then the root), *then* create the optimiser:

   ```python
   from torch.distributed.fsdp import MixedPrecisionPolicy, fully_shard

   policy = MixedPrecisionPolicy(param_dtype=torch.bfloat16, reduce_dtype=torch.float32)
   for block in model.layers:
       fully_shard(block, mp_policy=policy)
   fully_shard(model, mp_policy=policy)
   optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
   ```

4. **Skip synchronisation while accumulating.** DDP: `no_sync()` around both forward and backward. FSDP2: `model.set_requires_gradient_sync(False)` until the last micro-batch.
5. **Clip with `torch.nn.utils.clip_grad_norm_`.** It handles FSDP2's distributed tensors, and needs no special method.
6. **Checkpoint with `torch.distributed.checkpoint`** and `get_state_dict` / `set_state_dict`; every rank takes part.
7. **Re-tune the learning rate** if the global batch grew. Linear scaling with warm-up is a starting guess for SGD; Adam often prefers less.

## Pitfalls

- **`if rank == 0: model.state_dict()` hangs under FSDP** when a full state dict is gathered, because gathering is collective. All ranks call; rank 0 writes.
- **`fully_shard` on the root alone** makes one group, so the entire model is gathered at once and peak memory barely improves.
- **DDP averages over ranks.** If ranks hold different token counts, normalise by the global count, not the local mean.
- **`DistributedSampler` pads by repeating samples**, so distributed evaluation double-counts. Evaluate with an unpadded split and all-reduce sums and counts.
- **`find_unused_parameters=True`** silences an error at the cost of a graph walk each step. First ask why a parameter is unused.
- **Uneven batch counts** leave one rank waiting for ever. Set `drop_last=True`, or use DDP's `join()`.
- **Same seed on all ranks** gives identical dropout and augmentation. Offset it by rank after building the model.

## Diagnosing a hang

Set `TORCH_DISTRIBUTED_DEBUG=DETAIL` to report mismatched collectives, and `NCCL_DEBUG=INFO` to see interface selection. Then log the last completed step per rank: the odd one out holds the cause, and the others only wait.

## Verify

- At equal global batch, without dropout, loss for 50 steps on 1 and N GPUs agrees to a small tolerance.
- Report efficiency as `throughput_N / (N * throughput_1)` with a constant per-GPU batch.
- Save on N GPUs, load on another count, and obtain the same evaluation result.
- Kill a rank: the job ends or restarts through `--max-restarts` within a known time instead of hanging.

## References

- [PyTorch: getting started with FSDP2](https://docs.pytorch.org/tutorials/intermediate/FSDP_tutorial.html)
- [PyTorch: distributed data parallel notes](https://docs.pytorch.org/docs/stable/notes/ddp.html)
- [PyTorch: torchrun](https://docs.pytorch.org/docs/stable/elastic/run.html)
- [PyTorch: distributed checkpoint recipe](https://docs.pytorch.org/tutorials/recipes/distributed_checkpoint_recipe.html)
