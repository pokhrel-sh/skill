---
name: structure-jax-training-code
description: Structure JAX training around a pure, jitted step with explicit state, key handling, buffer donation, recompilation control and async-safe timing. Use when hitting TracerBoolConversionError, KeyReuseError, "Array has been deleted", repeated compilation, side effects that vanish under jit, or a GPU that looks 75% full at start. Not for PyTorch projects; see structure-pytorch-training-code.
license: MIT
metadata:
  subcategory: training
  technologies: jax, optax, flax, orbax
  stage: implement
  level: senior
  environment: gpu or tpu
  tools: python, jax
  outputs: pure train step, state pytree, recompile guard, resume test
  related: structure-pytorch-training-code, debug-neural-network-training, fix-gpu-underutilization-in-training, manage-random-streams-reproducibly, make-scientific-code-reproducible
  version: '1.0'
  provenance: original
---

# Structure JAX training code

End state: one pure `train_step(state, batch)` that compiles once, owns all its state through its arguments, and whose timing and randomness you can account for.

## Workflow

1. **Put all mutable things in one pytree**: parameters, optimiser state, step, base key, and any running statistics. Nothing is read from a global or from `self`.
2. **Derive keys, do not carry them.** `fold_in(base_key, step)` makes step 5,000 reproducible after a resume without replaying 4,999 splits.
3. **Jit the outermost step only** and donate the state, so old and new parameters do not coexist in memory.

   ```python
   from functools import partial
   import jax
   import optax

   tx = optax.chain(optax.clip_by_global_norm(1.0), optax.adamw(3e-4))

   @partial(jax.jit, donate_argnums=0)
   def train_step(state, batch):
       key = jax.random.fold_in(state["key"], state["step"])
       loss, grads = jax.value_and_grad(loss_fn)(state["params"], batch, key)
       updates, opt = tx.update(grads, state["opt"], state["params"])
       params = optax.apply_updates(state["params"], updates)
       metrics = {"loss": loss, "grad_norm": optax.global_norm(grads)}
       return {**state, "params": params, "opt": opt, "step": state["step"] + 1}, metrics
   ```

4. **Fix the shapes**: drop or pad the last batch, bucket sequence lengths.
5. **Fetch metrics every N steps.** Dispatch is asynchronous, and converting a metric to a float waits for the device.
6. **Checkpoint the pytree** with Orbax, together with the data iterator position. Restore into an abstract tree from `jax.eval_shape`, so shapes, dtypes and shardings are checked.
7. **Go parallel by sharding data, not by rewriting the step**: create a mesh, place batch and state with shardings, and let `jit` partition.

## Error to cause

| Message | Cause |
|---|---|
| `TracerBoolConversionError` | Python `if` on a traced value; use `lax.cond`, `jnp.where`, or mark it static |
| `ConcretizationTypeError`, or "Shapes must be 1D sequences of concrete values" | A shape depends on data |
| "Non-hashable static arguments" | Array or list passed through `static_argnums` |
| "Array has been deleted" | A donated buffer was used again; rebind `state` |

## Pitfalls

- **A Python int where the jitted step expects an array causes a second compile**, since weak and strong types differ. Restoring `step` as `3` rather than an `int32` array is the typical case.
- **`jax.jit(lambda ...)` or `jit(partial(...))` inside a loop** builds a new function every pass, so the cache never hits.
- **Out-of-bounds indexing does not raise.** Reads clamp to the last element, writes are dropped. A label equal to `num_classes` trains happily on the wrong class.
- **`print` runs once, at trace time.** Use `jax.debug.print("{x}", x=x)`; f-strings do not work there.
- **Default precision is 32-bit**; a requested float64 is truncated unless `jax_enable_x64` is set at start-up.
- **Memory appears full.** JAX reserves 75% of the GPU on first use, and current releases may grow beyond that. For shared GPUs set `XLA_CLIENT_MEM_FRACTION`, or `XLA_PYTHON_CLIENT_PREALLOCATE=false`.
- **Timing without `block_until_ready()`** measures dispatch only.

## Verify

- With `jax_log_compiles` on, exactly one compile of the step appears after warm-up over 100 steps.
- Run a short job with `jax_debug_key_reuse` enabled, and another with `jax_debug_nans`. Both are clean.
- `jax.transfer_guard("log")` around the hot loop reports no unexpected host transfers.
- Save at step 50, restore, continue: step 100 matches an uninterrupted run.

## References

- [JAX: just-in-time compilation](https://docs.jax.dev/en/latest/201/jit.html)
- [JAX: errors](https://docs.jax.dev/en/latest/101/errors.html)
- [JAX: GPU memory allocation](https://docs.jax.dev/en/latest/201/gpu-memory.html)
- [JAX: common gotchas](https://docs.jax.dev/en/latest/notebooks/Common_Gotchas_in_JAX.html)
