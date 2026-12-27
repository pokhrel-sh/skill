---
name: build-arena-and-pool-allocators
description: Implement or adopt bump arenas, fixed-size pools and std::pmr resources for allocation-heavy code. Use when malloc and free dominate a profile, thousands of small objects die together per request or frame, or teardown of a tree takes longer than building it. Covers alignment, destructors, reset policy and keeping sanitizers useful. Not for swapping the global allocator; see choose-and-tune-malloc-implementations.
license: MIT
metadata:
  subcategory: memory
  technologies: c, c++
  stage: implement
  level: senior
  environment: any
  tools: address sanitizer, perf
  outputs: allocator implementation, lifetime tests, allocation profile
  related: choose-and-tune-malloc-implementations, reduce-allocation-rate, find-memory-bugs-with-sanitizers, design-c-ownership-and-cleanup-conventions, use-zig-allocators-and-comptime
  version: '1.0'
  provenance: original
---

# Build arena and pool allocators

End state: objects with a shared lifetime are allocated by pointer bump and released in one step, peak memory is bounded, and use-after-reset is caught in tests.

## Decisions

| Lifetime pattern | Use |
|---|---|
| Everything dies together (request, frame, compile unit) | Bump arena with reset |
| Same size, freed in any order | Fixed-size pool with an intrusive free list |
| Stack-like nesting | Arena with save and restore marks |
| Mixed sizes, arbitrary order | Keep `malloc`. A general free list you write will be slower and fragment more than jemalloc or mimalloc |

Check that lifetimes really match first. Log the age at free for one allocation site. One long-lived object pins a whole arena.

## Workflow

1. Count allocations per unit of work with `perf record -g -e probe_libc:malloc` (after `perf probe -x LIBC_PATH malloc`) or heaptrack, and pick the top site, not the whole program.
2. In C++17, try `std::pmr` before writing code. A stack buffer with `null_memory_resource()` upstream throws as soon as the buffer is too small, instead of falling back silently:

   ```cpp
   std::array<std::byte, 64 * 1024> buf;
   std::pmr::monotonic_buffer_resource arena(
       buf.data(), buf.size(), std::pmr::null_memory_resource());
   std::pmr::vector<std::pmr::string> names(&arena);
   ```

3. If you write your own, get three details right: align the *address* rather than the offset, check the overflow of `size + align - 1`, and give any request larger than a chunk its own chunk.

   ```cpp
   void* alloc(std::size_t n, std::size_t align) {
     auto p = reinterpret_cast<std::uintptr_t>(cur_);
     std::size_t pad = -p & (align - 1);           // align is a power of two
     if (std::size_t(end_ - cur_) < pad || std::size_t(end_ - cur_) - pad < n)
       return grow(n, align);
     char* out = cur_ + pad;
     cur_ = out + n;
     return out;
   }
   ```

4. Grow chunks geometrically up to a cap (for example 64 KiB doubling to 1 MiB). Doubling without a cap leaves the last chunk half empty at large sizes.
5. On reset keep one chunk and free the rest, or keep them up to a high-water limit. Keeping every chunk makes one oversized request a permanent footprint.
6. Settle destructors explicitly: static-assert `std::is_trivially_destructible_v<T>` in the arena's `make<T>()`, or register a cleanup list. Silently skipping them leaks file descriptors, not just memory.
7. Give each thread or request its own arena. A mutex or atomic bump pointer throws away most of the gain.

## Keep the sanitizers working

An arena hides use-after-reset and overflow from ASan, because the backing chunk stays allocated. Call `ASAN_POISON_MEMORY_REGION(ptr, size)` on reset and on unused tail space, and unpoison on allocation. Shadow granularity is 8 bytes, so leave a poisoned gap of at least 8 bytes between objects in sanitizer builds to catch small overflows.

## Pitfalls

- `monotonic_buffer_resource::deallocate` does nothing. A `pmr::vector` that grows inside it abandons every old buffer; `reserve` first.
- Copying a pmr container does **not** propagate its resource. The copy goes to the default resource, that is, the heap. Good for escaping the arena, bad when you expected it to be fast.
- `std::pmr::string` inside a plain `std::vector` ignores the arena. Every container level must be pmr so uses-allocator construction passes the resource down.
- An intrusive free list writes its pointer into freed objects, so a use-after-free write corrupts the list and crashes at a later, unrelated allocation.
- Handing arena pointers to a cache, a log queue or another thread is the usual production bug. Copy at that boundary.

## Verify

- The allocation counter for the unit of work drops to about the number of chunks.
- An ASan test that keeps a pointer across `reset()` fails with `use-after-poison`. If it passes, the poisoning is not wired up.
- Test alignments of 1, 16 and 64, a request larger than one chunk, and size 0.
- After one deliberately huge request, resident memory returns to the high-water limit you chose.

## References

- [cppreference: monotonic_buffer_resource](https://en.cppreference.com/w/cpp/memory/monotonic_buffer_resource)
- [AddressSanitizer manual poisoning](https://github.com/google/sanitizers/wiki/AddressSanitizerManualPoisoning)
