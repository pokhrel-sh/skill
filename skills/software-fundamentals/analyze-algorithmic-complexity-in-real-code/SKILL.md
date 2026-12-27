---
name: analyze-algorithmic-complexity-in-real-code
description: Find accidental quadratic work, N+1 calls and hidden library costs in existing code and prove the growth rate by measurement. Use when a job is fine in tests but takes hours on a large customer, CPU rises faster than input, or an endpoint slows as an account grows. Not for constant-factor tuning or production CPU triage; see diagnose-high-cpu-in-production.
license: MIT
metadata:
  subcategory: design
  technologies: python, javascript, java, go, sql
  stage: optimize
  level: mid
  environment: any
  tools: profiler, benchmark harness
  outputs: measured growth exponent, offending call site, regression test on operation count
  related: select-data-structures-by-access-pattern, diagnose-high-cpu-in-production, optimize-django-orm-queries, write-property-based-tests
  version: '1.0'
  provenance: original
---

# Analyze algorithmic complexity in real code

End state: a measured growth exponent for the slow path, the line responsible, and a test that fails if the exponent returns.

## Workflow

1. **Measure the exponent before reading.** Run at n, 2n, 4n and 8n, and take the slope between the largest sizes:

   ```python
   import math, time
   def exponent(fn, make_input, n=2000):
       times = []
       for size in (n, 2 * n, 4 * n, 8 * n):
           data = make_input(size)
           t = time.perf_counter(); fn(data); times.append(time.perf_counter() - t)
       return [round(math.log2(b / a), 2) for a, b in zip(times, times[1:])]
   ```

   Doubling the input multiplies time by 2 raised to the exponent: about 1.0 to 1.1 is linear or n log n, 2.0 is quadratic. Small sizes are dominated by fixed cost, so read the last value.
2. **Use the shape that hurts.** Vary one dimension at a time: rows, distinct keys, duplicates per key, depth, string length. Code can be linear in rows and quadratic in rows per customer.
3. **Profile at the largest size that completes** and look at call counts, not only time. A function called n²/2 times is the answer even if each call is cheap.
4. **Fix by removing the inner search**: build an index once, sort and merge, batch the lookup, or stream.
5. **Lock it with a count, not a clock.** Assert the number of queries or comparisons for two sizes; wall-clock thresholds flake in CI.

## Where the hidden loop lives

| Looks constant or linear | Actually |
|---|---|
| `x in some_list`, `Array.includes`, `indexOf`, `List.contains` in a loop | O(n) each |
| `acc => ({...acc, [k]: v})` or `[...acc, x]` in `reduce` | Copies everything each step |
| String building with `+=` in a loop (Java, older engines) | Copies the prefix each time |
| `list.insert(0, x)`, `shift()` on big arrays, `remove(obj)` | Shifts or scans |
| Lazy ORM attribute inside a loop | One network round trip per row |
| `count()` or `len(queryset)` inside pagination | Full scan per page; `OFFSET k` also reads k rows |
| Regex such as `(a+)+$` on non-matching text | Exponential backtracking |
| `df.append`-style or `concat` per row | Recopies the frame |

## Decisions

- Quadratic with n capped by a business rule at a few hundred: leave it and write the cap in an assertion.
- Quadratic on user-controlled n: fix it or limit input, because it is a denial-of-service vector.
- Linear but slow: this is constant-factor or I/O work; switch to a profiler-led approach.
- Exponent near 1 in isolation but high in production: suspect memory pressure, garbage collection or lock contention, which also grow faster than n.

## Pitfalls

- **Random test data hides duplicates.** The bad case is often 100,000 rows sharing one key, or input already sorted.
- **Cache cliffs imitate bad complexity.** Time per element jumps when data outgrows L2 or L3, then becomes flat again. One steep segment is a cliff; steady steepness is the algorithm.
- **JIT warm-up inflates the small sizes** and can make the exponent look below 1. Discard first runs.
- **Moving the loop into SQL or a library** does not remove it. Check the query plan for a nested loop over an unindexed column.

## Verify

- Rerun the doubling test after the fix; the final exponent should drop to about 1.
- Outputs are identical on the original dataset, including order and duplicates.
- The count-based test fails when you reintroduce the old code.

## References

- [Python time complexity table](https://wiki.python.org/moin/TimeComplexity)
- [OWASP: regular expression denial of service](https://owasp.org/www-community/attacks/Regular_expression_Denial_of_Service_-_ReDoS)
