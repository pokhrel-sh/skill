---
name: write-property-based-tests
description: Find properties worth testing and write Hypothesis or fast-check tests whose generators reach interesting inputs, shrink well and really explore in CI. Use when example tests miss edge cases, a parser or serializer must round-trip, a property test never fails, Hypothesis raises FailedHealthCheck, Flaky or DeadlineExceeded, or CI always runs the same examples. Not for sequences of operations on stateful code; see test-with-model-based-state-machines.
license: MIT
metadata:
  subcategory: advanced
  technologies: python, hypothesis, typescript, fast-check
  stage: test
  level: mid
  environment: any
  tools: hypothesis, fast-check
  outputs: property tests, custom strategies, ci and nightly profiles
  related: test-with-model-based-state-machines, fuzz-test-parsers-and-apis, write-behavior-focused-unit-tests, run-mutation-testing
  version: '1.0'
  provenance: original
---

# Write property-based tests

End state: each property can fail for a realistic bug, the generated inputs are known to include the hard cases, and every found counterexample stays in the suite.

## Choosing a property

| Shape | Example | Strength |
|---|---|---|
| Compare with a simple or old implementation | Fast interval merge equals the quadratic one | Strongest; use it whenever an oracle exists |
| Round trip | `decode(encode(x)) == x` | Good, but blind to errors made symmetrically on both sides |
| Relation between two runs | Adding a filter never adds results; input order does not change the total | Good when the right answer is unknown |
| Invariant of the output | Sorted *and* a permutation of the input | Weak alone. "Sorted" is satisfied by an empty list |
| Does not crash | Any text parses or raises `ParseError` | Weakest, but cheap for input handling |

Do not restate the implementation. If the property contains the same formula, write examples instead.

## Workflow

1. **Generate valid data by construction**, not by filtering. Build a sorted pair with `st.tuples(a, a).map(sorted)`; do not call `assume(lo <= hi)`. Heavy filtering ends in `FailedHealthCheck: filter_too_much`.
2. **Check what was generated.** Label cases with `event("empty" if not xs else "many")` and run `pytest --hypothesis-show-statistics`. In fast-check use `fc.statistics`. If the branch you care about is reached in 1% of runs, bias the strategy with `st.one_of`.
3. **Pin each counterexample** with `@example(...)` beside the fix. Hypothesis's local database is a cache, not a regression suite.
4. **Fix the CI profile.** When Hypothesis detects CI it loads a built-in `ci` profile with `derandomize=True` and no database, so **every CI run tests the same inputs**. That suits pull requests, but nothing new is ever explored. Add a scheduled job:

   ```python
   from hypothesis import settings

   settings.register_profile("nightly", max_examples=5000, derandomize=False, deadline=None)
   ```

   Run it with `pytest --hypothesis-profile=nightly`.
5. **Replay failures** using the printed input. fast-check prints `seed` and `path`; pass both to `fc.assert(prop, { seed, path })`.

## Pitfalls

- **Function-scoped pytest fixtures are created once per test, not per example.** State accumulates between inputs. Hypothesis raises `function_scoped_fixture`; open the resource inside the test instead of suppressing the check.
- **`DeadlineExceeded` on the first example only** comes from imports or caches warming up. The default is 200 ms per example. Warm up beforehand or raise the limit; it is not evidence of a slow algorithm.
- **`Flaky` errors** mean that the same input gave two outcomes. Look for global state or real randomness before touching settings.
- **Floats**: `st.floats()` includes NaN and infinities, and NaN breaks equality. Exclude them only when the function's contract does.
- **Text in fast-check**: `fc.string()` yields printable ASCII by default. Use `unit: 'grapheme'` or `'binary'` to reach Unicode faults.
- **Catching the exception under test too widely** turns every bug into an "expected error".

## Verify

- Introduce an off-by-one error in the code. The property fails within the pull-request example budget, and the shrunken input is small enough to explain aloud.
- Statistics list every important class of input at 5% or more.
- The nightly job reports a different seed on each run.

## References

- [Hypothesis API and settings](https://hypothesis.readthedocs.io/en/latest/reference/api.html)
- [fast-check runners](https://fast-check.dev/docs/core-blocks/runners/)
