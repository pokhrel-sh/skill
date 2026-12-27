---
name: build-probabilistic-data-structures
description: Choose, size and operate Bloom and cuckoo filters, HyperLogLog, count-min and quantile sketches with known error bounds. Use when exact distinct counts or membership sets do not fit in memory, a Bloom filter answers yes to everything, distinct counts cannot be added across days, or averaged percentiles are wrong. Not for choosing ordinary containers; see select-data-structures-by-access-pattern.
license: MIT
metadata:
  subcategory: engines-and-science
  technologies: redis, datasketches, any
  stage: implement
  level: mid
  environment: any
  tools: datasketches or redis
  outputs: structure choice, sizing calculation, error test
  related: select-data-structures-by-access-pattern, control-metric-cardinality, build-web-crawler, build-log-structured-storage-engine, implement-lock-free-queues
  version: '1.0'
  provenance: original
---

# Build probabilistic data structures

End state: memory use is fixed in advance, the error is stated as a bound with a confidence, and saturation raises an alert before answers become useless.

## Decisions

| Question | Structure | Error | Mergeable |
|---|---|---|---|
| Have I seen this? | Bloom filter | False positives only | Yes, same size and hashes |
| Same, with deletion | Cuckoo filter | False positives; insertion can fail when nearly full | No, in general |
| How many distinct? | HyperLogLog | About 1.04 / sqrt(m) relative | Yes, lossless |
| How often did x occur? | Count-min | Overestimates, by about e/width of the total count | Yes |
| Which are most frequent? | Space-saving, or count-min plus a heap | Misses items near the threshold | Approximately |
| Which percentile? | KLL (rank error) or DDSketch (relative value error) | As configured | Yes |
| Distinct with intersections? | Theta sketch | Grows as the intersection shrinks | Yes |

If the exact answer fits in memory, use it. A roaring bitmap over dense integer IDs often does.

## Workflow

1. **Ask what a wrong answer costs.** A false positive that triggers an extra disk read is harmless. One that rejects a customer is not; confirm with the exact store.
2. **Size from the expected count.** A Bloom filter needs `m = -n ln(p) / (ln 2)^2` bits and `k = (m/n) ln 2` hashes: 9.6 bits per element and 7 hashes for 1 percent, whatever the element size.

   ```python
   import math

   def bloom(n: int, p: float) -> tuple[int, int]:
       bits = math.ceil(-n * math.log(p) / math.log(2) ** 2)
       return bits, max(1, round(bits / n * math.log(2)))

   def positions(h1: int, h2: int, k: int, bits: int) -> list[int]:
       return [(h1 + i * (h2 | 1)) % bits for i in range(k)]
   ```

3. **Hash once with a good 128-bit function** and derive k positions from its halves. Language built-in hashes are often the identity for integers, or are randomised per process, which makes saved filters unreadable.
4. **Use one shared configuration for all writers**: size, seed and byte encoding of keys. A different seed merges without error and gives nonsense.
5. **Store sketches per time slice and merge on read.** Monthly distinct visitors equal the union of daily HyperLogLogs. In Redis, `PFCOUNT` with several keys does this.
6. **Plan for growth**: rotate by time, chain filters of increasing size, or rebuild from the source.

## Pitfalls

- **A Bloom filter past its design size degrades silently.** At twice the planned count, a 1 percent filter exceeds 10 percent false positives. Track the fraction of set bits; at the design point it is about one half.
- Deleting an element from a cuckoo filter that was never inserted removes someone else's fingerprint, creating false negatives.
- Intersections by inclusion-exclusion on HyperLogLog have an error proportional to the union. For a small overlap of two big sets the result may be mostly noise, even negative.
- Averaging or taking the maximum of percentiles across hosts is invalid. Merge the sketches instead.
- Count-min errors hit rare items hardest: an item seen twice may report thousands. Use it for heavy hitters.
- An adversary who knows the hash can fill a filter or inflate a count. Use a keyed hash for untrusted input.
- For filters larger than the CPU cache, k probes are k cache misses. A blocked Bloom filter confines them to one line for slightly more space.

## Verify

- Insert n items and query 1 million absent ones; the observed rate lies near the target. Repeat at 2n and document it.
- Compare the merged daily sketches with one sketch of the whole period; the registers are identical.
- On a sampled day, compute exact counts and plot the relative error across repeated runs with different seeds.
- Serialise in one service and read in another language, then query known members.

## References

- [HyperLogLog in practice](https://research.google/pubs/hyperloglog-in-practice-algorithmic-engineering-of-a-state-of-the-art-cardinality-estimation-algorithm/)
- [Apache DataSketches KLL sketch](https://datasketches.apache.org/docs/KLL/KLLSketch.html)
- [Redis probabilistic data types](https://redis.io/docs/latest/develop/data-types/probabilistic/)
