---
name: implement-work-stealing-schedulers
description: Build or repair a work-stealing task scheduler with correct deque memory ordering, blocking joins, parking and grain control. Use when fork-join tasks scale poorly, workers burn CPU while idle or sleep forever with work queued, nested waits deadlock the pool, or a Chase-Lev deque fails only on ARM. Not for general lock-free queues; see implement-lock-free-queues.
license: MIT
metadata:
  subcategory: shared-memory
  technologies: c++, rust, c11 atomics
  stage: implement
  level: staff
  environment: any
  tools: thread sanitizer, loom, perf
  outputs: scheduler, deque tests, overhead and scaling measurements
  related: implement-lock-free-queues, use-atomics-and-memory-ordering, parallelize-loops-with-openmp, test-concurrent-code-systematically, choose-synchronization-primitives
  version: '1.0'
  provenance: original
---

# Implement a work-stealing scheduler

End state: spawn cost low enough for your grain, no lost wakeups, no deadlock on nested joins, and idle workers that use no CPU.

## First, avoid it

oneTBB, Rayon, Taskflow or an OpenMP `taskloop` handle most needs. Build your own only for a constraint they cannot meet, such as fibers, a real-time priority rule or no allocation after start, and write that constraint down.

## Workflow

1. **One deque per worker**: the owner pushes and pops at the bottom (LIFO, cache-warm), thieves take from the top (FIFO, which in recursive splits are the biggest pieces). External submissions go to a separate injector queue.
2. **Use the published Chase-Lev algorithm with C11 orderings** (Lê et al., 2013) instead of deriving your own. The essential part is a sequentially consistent fence in `pop`, between writing `bottom` and reading `top`, with its partner in `steal`. Without it the owner and a thief can both take the last item. Under x86 the bug can hide behind other locked instructions; on ARM it shows.
3. **Make indexes signed 64-bit.** `pop` on an empty deque briefly computes `bottom - 1`, which wraps to a huge value if unsigned.
4. **Do not free the old buffer on growth** while a thief may still read it. Keep retired buffers until the deque dies; doubling bounds the waste at the size of the live buffer.
5. **A worker that waits must work.** `join` runs local tasks, then steals, until its child finishes. Blocking the thread deadlocks as soon as every worker waits.
6. **Park with a recheck.** Announce the intention to sleep, issue a full fence, scan all queues again, and only then wait. The submitter pushes, fences, then checks for sleepers. Omitting either fence is the classic "task runs only when another arrives" bug.
7. **Wake one thief at a time**, and let a successful thief wake the next. Waking everyone per spawn costs more than small tasks do.

## Grain

Measure the cost of spawning and joining an empty task, then choose leaf work of at least roughly 50 to 100 times that. Alternatively split lazily: divide a range only when the local deque is empty, which signals that thieves are hungry.

## Pitfalls

- **Stealing inside `join` runs unrelated tasks** on top of the current stack. A lock held across `join` can then be requested by the same thread, and stack depth can grow without bound. Forbid locks across joins.
- **Thieves always scanning from worker 0** hammer one deque. Start at a random victim.
- **`top` and `bottom` on one cache line** make each steal attempt slow the owner. Pad them apart.
- **Blocking I/O in tasks** removes workers silently. Provide a separate pool.
- **Exceptions**: capture in the task, rethrow at the join, and define what happens to the siblings.

## Verify

- Model-check the deque with a single element, one owner and two thieves (Loom for Rust, GenMC or Relacy for C++). Random stress misses this interleaving for hours.
- Stress: 10 million empty tasks from recursive splits, with each executed exactly once, counted by an atomic per task. Run it on an ARM machine too.
- Compare serial time, one worker and N workers. One worker against serial is the pure overhead; keep it within a few percent at the chosen grain.
- Leave the pool idle for a minute and read process CPU time. It should not advance.
- Submit one task at random intervals for an hour and record the maximum start latency. An outlier equal to the submission gap is a lost wakeup.

## References

- [Correct and Efficient Work-Stealing for Weak Memory Models](https://fzn.fr/readings/ppopp13.pdf)
- [oneTBB developer guide: how task scheduler works](https://uxlfoundation.github.io/oneTBB/main/tbb_userguide/How_Task_Scheduler_Works.html)
- [Rayon: ThreadPoolBuilder and join semantics](https://docs.rs/rayon/latest/rayon/fn.join.html)
