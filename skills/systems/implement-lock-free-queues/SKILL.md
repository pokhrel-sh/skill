---
name: implement-lock-free-queues
description: Choose and build SPSC, MPSC or bounded MPMC queues with correct publication, reclamation and blocking behaviour. Use when a mutex-guarded queue is a measured bottleneck, a real-time or audio thread must not block, or a homemade lock-free queue loses items, crashes on freed nodes or hits the ABA problem. Not for queues across processes; see build-shared-memory-ring-buffers.
license: MIT
metadata:
  subcategory: concurrency
  technologies: c++, c, rust
  stage: implement
  level: staff
  environment: any
  tools: threadsanitizer, relacy, loom, perf
  outputs: queue implementation or library choice, stress test, benchmark
  related: use-atomics-and-memory-ordering, build-shared-memory-ring-buffers, test-concurrent-code-systematically, optimize-cpp-cache-locality, choose-synchronization-primitives
  version: '1.0'
  provenance: original
---

# Implement lock-free queues

End state: the narrowest queue that fits the producer and consumer counts, with a stated full/empty policy, no unsafe reclamation, and a stress test that has caught a seeded bug.

## Decisions

| Producers / consumers | Build or take |
|---|---|
| 1 / 1 | Bounded ring with two indices. Simple enough to write; wait-free |
| Many / 1 | Vyukov MPSC linked queue, or one SPSC ring per producer polled by the consumer |
| Many / many, bounded | Vyukov ring with per-slot sequence numbers |
| Many / many, unbounded | Use a library (`moodycamel::ConcurrentQueue`, crossbeam). Safe memory reclamation is the hard part |
| Contention is low or items take over ~10 µs to process | A mutex and a deque |

Sharding into several SPSC rings usually beats a cleverer MPMC queue, because no index is shared by writers.

## Workflow

These steps are for the SPSC ring, the one design worth writing by hand.

1. Use free-running unsigned indices and a power-of-two capacity. Full is `head - tail == cap`, empty is `head == tail`, and no slot is wasted.
2. Publish with release, observe the other side with acquire, read your own index relaxed.
3. Keep a cached copy of the other side's index, and reload it only when the queue looks full or empty. This removes most coherence traffic and matters more than any ordering choice.

   ```cpp
   template <class T, std::size_t N> class Spsc {
     static_assert((N & (N - 1)) == 0);
     alignas(128) std::atomic<std::size_t> head_{0}; std::size_t tail_seen_ = 0;
     alignas(128) std::atomic<std::size_t> tail_{0}; std::size_t head_seen_ = 0;
     alignas(128) T buf_[N];
    public:
     bool push(const T& v) {                               // producer only
       auto h = head_.load(std::memory_order_relaxed);
       if (h - tail_seen_ == N) {
         tail_seen_ = tail_.load(std::memory_order_acquire);
         if (h - tail_seen_ == N) return false;
       }
       buf_[h & (N - 1)] = v;
       head_.store(h + 1, std::memory_order_release);      // publishes buf_
       return true;
     }
     bool pop(T& out) {                                    // consumer only
       auto t = tail_.load(std::memory_order_relaxed);
       if (t == head_seen_) {
         head_seen_ = head_.load(std::memory_order_acquire);
         if (t == head_seen_) return false;
       }
       out = buf_[t & (N - 1)];
       tail_.store(t + 1, std::memory_order_release);      // slot may be reused
       return true;
     }
   };
   ```

4. Choose what happens when full: drop newest, drop oldest (needs consumer cooperation, so not possible in plain SPSC), or back-pressure. State it in the API.
5. If the consumer must sleep, add the wait outside the queue. Producer: push, `seq_cst` fence, check the sleeping flag. Consumer: set the flag, `seq_cst` fence, re-check the queue, sleep. Without both fences a wake-up can be lost.

## Pitfalls

- **The Vyukov MPMC ring is not strictly lock-free.** A producer preempted between claiming a slot and publishing it blocks consumers at that slot, even if later slots are full. In a real-time consumer, treat this as "empty" and carry on.
- **ABA**: a compare-exchange on a node pointer succeeds after the node was freed and reallocated at the same address. Fix with hazard pointers, epochs, or an index plus generation counter in one 64-bit word. A 128-bit exchange needs `-mcx16` on x86-64, and GCC still routes it through libatomic.
- **Freeing a popped node at once** is a use-after-free if another thread has loaded the pointer and not yet dereferenced it. Tests rarely hit it; ASan with thousands of threads sometimes does.
- Epoch reclamation is unbounded when one reader stalls inside a critical section.
- `size()` is a guess by the time it returns. Never branch on it for correctness.
- Lock-free does not mean allocation-free: an unbounded queue that calls `malloc` breaks the audio thread anyway.

## Verify

- Model-check a queue of capacity 2 with 2 threads and 3 operations each (Relacy or GenMC for C++, `loom` for Rust). Then change one `release` to `relaxed` and check that the tool objects.
- Stress with sequence-stamped items: each consumer sees strictly increasing stamps *per producer*, and totals match. Run with capacity 2 to hit wrap-around and full constantly.
- Initialise the indices near `SIZE_MAX` in one test to cover overflow.
- Benchmark against a mutex queue at the real item cost and core count, and compare p99.9 as well as throughput.

## References

- [Dmitry Vyukov: bounded MPMC queue](https://www.1024cores.net/home/lock-free-algorithms/queues/bounded-mpmc-queue)
- [Michael and Scott: simple, fast, and practical concurrent queue algorithms](https://www.cs.rochester.edu/~scott/papers/1996_PODC_queues.pdf)
- [loom](https://docs.rs/loom/latest/loom/)
