---
name: use-atomics-and-memory-ordering
description: Choose relaxed, acquire, release or seq_cst for C, C++ and Rust atomics from the happens-before edge you need, and check the choice with a model checker. Use when reviewing lock-free code, porting x86 code to ARM, seeing stale data behind a ready flag, or arguing whether relaxed is safe. Not for complete queue designs; see implement-lock-free-queues.
license: MIT
metadata:
  subcategory: concurrency
  technologies: c++, c, rust
  stage: implement
  level: senior
  environment: any
  tools: herd7, genmc, loom, threadsanitizer
  outputs: annotated atomics, litmus tests
  related: implement-lock-free-queues, choose-synchronization-primitives, debug-data-races, test-concurrent-code-systematically, audit-rust-unsafe-code-with-miri
  version: '1.0'
  provenance: original
---

# Use atomics and memory ordering

End state: every atomic operation carries a comment naming the operation it pairs with, and any ordering weaker than `seq_cst` has a litmus test or a proof sketch behind it.

## Decisions

Ask what *other* memory the reader relies on after seeing the value.

| Need | Ordering |
|---|---|
| Only the value itself: statistics, unique ids | `relaxed` |
| Reader uses data written before the flag was set | `release` store, `acquire` load that reads that store |
| Read-modify-write that both consumes and publishes | `acq_rel` |
| Each thread stores to X, then loads Y, and both must not miss each other | `seq_cst` on **all four** operations, or `seq_cst` fences between each store and load |
| Reference count | increment `relaxed`; decrement `release`; `acquire` before destroying |

Default to `seq_cst`. On x86 a `seq_cst` load costs the same as a plain load, and only the store pays (`xchg`). On AArch64 both map to `ldar`/`stlr`. Weaken only where a profile shows the operation.

## The case that acquire/release does not cover

```cpp
// Thread 1                          // Thread 2
x.store(1, std::memory_order_release); y.store(1, std::memory_order_release);
r1 = y.load(std::memory_order_acquire); r2 = x.load(std::memory_order_acquire);
```

`r1 == 0 && r2 == 0` is allowed, and **happens on x86 too**, because stores wait in a store buffer. It appears in real code as "set sleeping flag, re-check the queue" against "push, check sleeping flag", and shows up as a lost wake-up. It needs `seq_cst`.

## Workflow

1. Draw the edge: which store, read by which load, makes which non-atomic writes visible. No edge drawn means no weakening.
2. Write it with explicit orders and pair comments, for example `// pairs with acquire in pop()`.
3. For compare-exchange pass both orders. The failure order applies to a load, so it cannot be `release` or `acq_rel`. Use `weak` in loops, `strong` when a spurious failure would need extra recovery.
4. Reduce the algorithm to a litmus test of two or three threads and check it:
   - `herd7` for small C11, AArch64 or x86 tests
   - GenMC for real C/C++ fragments
   - `loom` for Rust, by swapping `std::sync::atomic` in test builds
5. Compile for ARM and read the instructions: `ldar`/`ldapr` for acquire, `stlr` for release, and plain `ldr`/`str` where you wrote relaxed.

## Pitfalls

- An acquire load creates an edge only if it **reads the value** the release store wrote, or one from its release sequence. Loading an old value synchronises with nothing.
- Since C++20 a later plain store by the releasing thread no longer continues the release sequence; only read-modify-writes do. Code that writes `flag=1` (release) and then `flag=2` (relaxed) loses its edge.
- `memory_order_consume` was never implemented as intended. Compilers treat it as acquire, and C++26 deprecates it.
- Relaxed read-modify-writes are still atomic: counters never lose increments. What they lose is order relative to other variables.
- Mixing `seq_cst` with weaker operations on the same variable drops the total-order guarantee for the weak ones.
- `volatile` is not atomic in C or C++. In Java it is close to `seq_cst`, a common source of bad ports.
- `std::atomic<T>` of 16 bytes may take a hidden lock; check `is_always_lock_free` before using it in signal handlers or shared memory.
- Passing on x86 proves little. Its hardware reorders only store-then-load, so missing acquire or release shows up on ARM or after a compiler upgrade.

## Verify

- The model checker explores the test exhaustively and reports no bad state. Then weaken one ordering on purpose: it must fail, or the test does not exercise the edge.
- Stress on ARM hardware with more threads than cores. Emulated ARM on an x86 host does not reproduce weak ordering.
- Keep a `seq_cst` build switch. If a field bug disappears with it, the ordering is the suspect.

## References

- [cppreference: std::memory_order](https://en.cppreference.com/w/cpp/atomic/memory_order)
- [C/C++11 mappings to processors](https://www.cl.cam.ac.uk/~pes20/cpp/cpp0xmappings.html)
- [Rust Atomics and Locks: memory ordering](https://marabos.nl/atomics/memory-ordering.html)
