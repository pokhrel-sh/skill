---
name: select-data-structures-by-access-pattern
description: Choose in-memory collections from the operations, sizes and lifetimes the code actually has, including iteration order, memory overhead and mutation hazards. Use when lookups scan lists, when a queue uses pop(0) or shift(), when picking map versus sorted structure versus heap, or when a cache grows without bound. Not for database indexing or Redis types; see choose-redis-data-structures.
license: MIT
metadata:
  subcategory: design
  technologies: python, java, go, javascript, cpp, rust
  stage: design
  level: mid
  environment: any
  tools: profiler
  outputs: operation table, chosen structure with reason, benchmark at realistic size
  related: analyze-algorithmic-complexity-in-real-code, optimize-cpp-cache-locality, build-probabilistic-data-structures, choose-redis-data-structures
  version: '1.0'
  provenance: original
---

# Select data structures by access pattern

End state: the structure matches the most frequent operation at real sizes, its ordering and mutation behaviour are relied on only where guaranteed, and its size is bounded.

## Workflow

1. **Write the operation table**: each operation, calls per second or per run, and collection size at the 99th percentile. Usually one row dominates, and it decides.
2. **Match it** using the table below.
3. **Check memory** when there are more than about 100,000 entries. Boxed or node-based containers cost several times the payload; arrays of primitives do not.
4. **Bound it.** Any collection that lives as long as the process needs an eviction rule or a proven upper limit.
5. **Measure at p99 size with real keys**, then hide the choice behind a small type so callers cannot depend on its extras.

| Dominant operation | Structure | Watch for |
|---|---|---|
| Membership or lookup by key | Hash map or set | Mutable keys, hash quality |
| Range, nearest, min and max together | Sorted map, or a sorted array when reads dominate | Python has no built-in sorted map; `bisect` on a list inserts in O(n) |
| Repeated min only | Binary heap | Changing a priority needs lazy deletion: push again, skip stale entries on pop |
| FIFO | Ring buffer or deque | `list.pop(0)` in Python moves every element |
| Top k of n | Heap of size k | Sorting everything holds all n in memory |
| Iterate everything, few edits | Contiguous array | Beats linked lists by a wide margin because of caching |
| Dense integer keys | Array or bitset | Map overhead for no benefit |
| Lookup by two different keys | Two maps with one owner type | Updating one and forgetting the other |

Under roughly 50 small items a linear scan over an array is often as fast as hashing. Do not convert those without a profile.

## Ordering guarantees people get wrong

- **Go**: map iteration order is deliberately randomised, even between two loops over the same map.
- **JavaScript objects**: integer-like keys come first in ascending order, then strings in insertion order. `{b:1, 2:1, a:1, 1:1}` iterates `1, 2, b, a`. Use `Map` when keys are ids.
- **Python**: dicts keep insertion order since 3.7; sets do not, and string hashing varies per process unless `PYTHONHASHSEED` is fixed.
- **Java**: `HashMap` promises nothing; `LinkedHashMap` keeps insertion order; a `PriorityQueue` iterator is not sorted.

## Pitfalls

- **Key mutated after insertion.** The entry sits in the wrong bucket: it shows in iteration but `get` returns nothing.
- **`TreeMap` with an inconsistent comparator** silently drops entries that compare equal but are different.
- **C++ `unordered_map` rehash invalidates iterators** but not references; `vector` growth invalidates both.
- **Go slices sharing an array.** A small sub-slice keeps the whole backing array alive, and `append` through it can overwrite a neighbour's data. Use the three-index form `s[a:b:b]` or `slices.Clone`.
- **Type-equal keys**: in Python `1`, `1.0` and `True` are one dictionary key.
- **Concurrent maps protect single calls**, not check-then-act pairs; use `computeIfAbsent` or its equivalent.

## Verify

- Benchmark the dominant operation at p99 size and at ten times that; the growth should match the expected curve.
- Take a heap snapshot after a soak test and confirm the collection has reached a plateau.
- Shuffle insertion order in a test. A failure exposes a hidden ordering dependency.

## References

- [Python time complexity table](https://wiki.python.org/moin/TimeComplexity)
- [Go specification: for range over maps](https://go.dev/ref/spec#For_range)
- [Java HashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HashMap.html)
