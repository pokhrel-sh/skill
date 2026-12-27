---
name: test-with-model-based-state-machines
description: Test stateful components by generating random operation sequences and comparing them with a simple in-memory model, using Hypothesis RuleBasedStateMachine or fast-check commands. Use when bugs need a particular order of calls, a cache, cart, scheduler or storage layer passes its example tests but corrupts after long use, or a state machine test finds nothing. Not for pure functions; see write-property-based-tests.
license: MIT
metadata:
  subcategory: advanced
  technologies: python, hypothesis, typescript, fast-check
  stage: test
  level: senior
  environment: any
  tools: hypothesis, fast-check
  outputs: reference model, state machine test, minimal failing sequences as regression tests
  related: write-property-based-tests, test-concurrent-code-systematically, implement-idempotency-keys, design-cache-invalidation-strategy
  version: '1.0'
  provenance: original
---

# Test with model-based state machines

End state: random sequences of operations run against the real component and a model that is obviously right, and any disagreement shrinks to a handful of steps.

## Workflow

1. **Write the model first, as plainly as possible**: a dictionary, a list, a counter. It may be slow. If it resembles the implementation, both will contain the same bug.
2. **List the operations** with their preconditions, and what each returns. Include the ones people forget: repeat a call, delete something absent, close and reopen, expire, restart.
3. **Compare at every step**, both returned values and errors. Checking only at the end lets later operations repair the damage.

   ```python
   from hypothesis import settings, strategies as st
   from hypothesis.stateful import Bundle, RuleBasedStateMachine, invariant, rule

   class CacheMachine(RuleBasedStateMachine):
       keys = Bundle("keys")

       def __init__(self):
           super().__init__()
           self.real, self.model, self.order = LRU(2), {}, []

       @rule(target=keys, k=st.integers(0, 5))
       def new_key(self, k):
           return k

       @rule(k=keys, v=st.integers())
       def put(self, k, v):
           self.real.put(k, v)
           self.model[k] = v
           self.order = [x for x in self.order if x != k] + [k]
           while len(self.order) > 2:
               del self.model[self.order.pop(0)]

       @rule(k=keys)
       def get(self, k):
           assert self.real.get(k) == self.model.get(k)
           if k in self.model:
               self.order = [x for x in self.order if x != k] + [k]

       @invariant()
       def bounded(self):
           assert len(self.real) <= 2

   TestCache = CacheMachine.TestCase
   TestCache.settings = settings(max_examples=200, stateful_step_count=30)
   ```

   Given an LRU whose `get` forgets to refresh recency, this fails with a sequence of puts and gets that can be pasted into a normal test.
4. **Keep the value space small.** Six keys and capacity two collide constantly; random UUIDs never do, and eviction or overwrite goes untested.
5. **Use bundles for values produced by the system**, such as ids, and `consumes(bundle)` when an operation destroys one.
6. **Restrict with `@precondition`, not `assume`**, so that inapplicable rules are left out before being chosen. Preconditions and invariants cannot read bundles; keep that state on `self`.
7. **Add failure operations** once the basics hold: a crash between two writes, a dropped connection, a clock jump. The model says which outcomes are acceptable.

In fast-check each command has `check(model)` and `run(model, real)`. Generate with `fc.commands([...])` and execute with `fc.modelRun` or `fc.asyncModelRun` on a **fresh** pair every time.

## Decisions

- Real component slower than about 10 ms per step: use a fake for the exploration and replay the interesting sequences on the real one.
- Several results are legal (unordered queue, timeout with unknown effect): the model holds a *set* of possible states and removes those contradicted by each response.
- Concurrent callers: comparing step by step is wrong. Record a history and check linearizability instead.

## Pitfalls

- **State outside the machine** (a table, a temp directory) survives between examples. Create it in `__init__` and remove it in `teardown`.
- **Rules that return early** when they do not apply produce long sequences that do nothing. Look at the step mix with `event()`.
- **A model fixed to agree with the code** after each failure. Decide from the specification which one is wrong.
- **Increasing `max_examples` when only length matters.** Bugs needing 60 operations are not reached at the default of 50 steps; raise `stateful_step_count`.

## Verify

- Reintroduce a known ordering bug. It is found within the CI budget.
- Every rule ran in the statistics of a normal run.
- The shrunken failure reproduces as an ordinary test without the framework.

## References

- [Hypothesis stateful testing](https://hypothesis.readthedocs.io/en/latest/stateful.html)
- [fast-check model-based testing](https://fast-check.dev/docs/advanced/model-based-testing/)
