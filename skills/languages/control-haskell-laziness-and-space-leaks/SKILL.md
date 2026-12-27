---
name: control-haskell-laziness-and-space-leaks
description: Detect thunk build-up and unwanted retention in Haskell programs, find the source with heap profiles, and fix it with targeted strictness. Use when residency grows on a program that should run in constant space, "stack overflow" appears on large input, GC dominates the +RTS -s report, or a long-running service creeps upward. Not for optimising algorithmic cost.
license: MIT
metadata:
  subcategory: functional
  technologies: haskell, ghc
  stage: debug
  level: senior
  environment: any
  tools: ghc, eventlog2html, nothunks
  outputs: heap profile, strictness fix, constant-space test
  related: profile-heap-growth, diagnose-jvm-memory-with-heap-dumps, detect-performance-regressions-in-ci
  version: '1.0'
  provenance: original
---

# Control Haskell laziness and space leaks

End state: maximum residency is independent of input size where it should be, and a test with a small stack keeps it that way.

## Workflow

1. **Read the summary before changing code**: `./app +RTS -s`. "Maximum residency" is live data; total memory in use is at least about twice that, because the default collector copies. Productivity below about 80% points to too much live data or too much allocation.
2. **Make the leak fail fast.** The default stack limit is 80% of physical memory, so thunk chains appear as memory use, not as an error. Run with a tiny stack:

   ```bash
   ghc -O1 -rtsopts Main.hs -o app
   ./app +RTS -K100K -s
   ```

   A chain of deferred `+` nodes overflows at once. A few legitimate deep recursions (`mapM` in `IO` over a long list) do as well, so raise the limit for those only.
3. **Classify with a profile that needs no profiling build.**

   ```bash
   ghc -O1 -rtsopts -finfo-table-map -fdistinct-constructor-tables Main.hs -o app
   ./app +RTS -hi -l -RTS
   eventlog2html app.eventlog
   ```

   `-hi` (GHC 9.2 and later) attributes heap to source locations. `-hT` groups by closure type: a band of `THUNK` is deferred work, while a band of real constructors is data that something retains.
4. **Apply the smallest fix.**

   | Leak | Fix |
   |---|---|
   | `foldl`, or a tuple accumulator | `foldl'` with a strict record or bang patterns on the parts |
   | `modifyIORef`, `modifyTVar` | `modifyIORef'`, `modifyTVar'` |
   | Lazy `insertWith` as a counter | `Data.Map.Strict` |
   | `State` with `modify` | `Control.Monad.State.Strict` **and** `modify'` |
   | `Writer` accumulating | `State`, or the CPS writer |
   | Fields of long-lived records | `StrictData` in that module |

5. **For retention, find the root.** Usual ones: a top-level list (a CAF, never collected while referenced), a list used twice such as `sum xs / length xs`, and a small `ByteString` or `Text` slice pinning its entire buffer. Copy slices with `copy` before storing them.

## Pitfalls

- **Forcing goes only to weak head normal form.** `foldl'` over `(s, c)` evaluates the pair and leaves both sums as thunks. The same applies to `evaluate` and `seq`. `force` from `deepseq` goes all the way, but traverses the structure each time, so do not call it inside the loop.
- **`Data.Map.Strict` shares its type with the lazy map.** `fmap` and `traverse` come from the lazy `Functor` and `Traversable` instances even if you import the strict module. Use `Map.map` from it.
- **Optimisation hides leaks.** At `-O1` strictness analysis repairs `foldl (+) 0` and a strict-state `modify`, but not `modifyIORef` or lazy map values. Code that relies on this leaks in GHCi, in `-O0` tests, or after a refactoring blocks inlining.
- **The "strict" state monad** is strict in sequencing, not in the state value.
- **Strictness everywhere** breaks knot-tying, infinite structures and `where` bindings that are used in only one branch. Limit the `Strict` extension to numeric modules.
- **RSS does not equal residency.** The runtime returns memory slowly. Look at live bytes from the event log before calling it a leak.

## Verify

- Run on inputs of size N and 10N. Maximum residency stays the same.
- Add a CI job with `-O0` and `+RTS -K` at the smallest passing limit.
- In long-lived services, check state with `nothunks` in test builds after each transition. It reports the path to the first unexpected thunk.
- Export live bytes from `GHC.Stats` (requires `+RTS -T`) and alert on the trend.

## References

- [GHC user guide: profiling](https://downloads.haskell.org/ghc/latest/docs/users_guide/profiling.html)
- [GHC user guide: runtime system options](https://downloads.haskell.org/ghc/latest/docs/users_guide/runtime_control.html)
- [nothunks](https://hackage.haskell.org/package/nothunks)
- [Data.Map.Strict: strictness properties](https://hackage.haskell.org/package/containers/docs/Data-Map-Strict.html)
