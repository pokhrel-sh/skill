---
name: model-protocols-with-tla-plus
description: Specify a concurrent or distributed protocol in TLA+ and check it with TLC or Apalache to find interleavings that tests miss. Use when designing leases, replication, failover or a queue handoff, when a rare production race cannot be reproduced, or when TLC reports deadlock, state explosion or a violated temporal property. Not for static structure and permissions; see model-designs-with-alloy.
license: MIT
metadata:
  subcategory: formal-methods
  technologies: tla+, tlc, apalache
  stage: design
  level: senior
  environment: any
  tools: tla2tools, java
  outputs: tla+ module, tlc configuration, invariant and trace findings
  related: model-designs-with-alloy, prove-code-with-dafny-or-verus, design-distributed-locks-with-fencing, model-state-machines-explicitly, implement-transactional-outbox-with-kafka
  version: '1.0'
  provenance: original
---

# Model protocols with TLA+

End state: a specification of roughly 50 to 200 lines, invariants checked over all interleavings at small constants, and a design changed or confirmed because of it.

## Workflow

1. **Model the part you are worried about.** Leave out payloads, retry timers and serialisation. If the action list exceeds about ten, you are probably modelling code.
2. **Write the properties before the actions**, in plain words, then as formulas. An example is "a later token's write is never overwritten by an earlier one".
3. **One action per atomic step in reality.** A read followed by a write over the network is two actions. Merging them hides the bug you seek.
4. **Model failures as ordinary actions**: a message lost or duplicated, a crash that clears volatile variables, a lease that expires at any moment. Do not model clock values unless the protocol compares them.

   ```text
   ---- MODULE Lease ----
   EXTENDS Naturals
   CONSTANT Clients
   VARIABLES holder, token, next, stored
   vars == <<holder, token, next, stored>>

   Init == /\ holder = "none" /\ next = 1 /\ stored = 0
           /\ token = [c \in Clients |-> 0]
   Acquire(c) == /\ holder = "none" /\ holder' = c
                 /\ token' = [token EXCEPT ![c] = next]
                 /\ next' = next + 1 /\ UNCHANGED stored
   Expire == holder # "none" /\ holder' = "none" /\ UNCHANGED <<token, next, stored>>
   Write(c) == /\ token[c] > 0 /\ stored' = token[c]
               /\ UNCHANGED <<holder, token, next>>
   Next == Expire \/ \E c \in Clients : Acquire(c) \/ Write(c)
   Spec == Init /\ [][Next]_vars

   NoLostWrite == [][stored' >= stored]_stored
   Small == next < 5
   ====
   ```

   The configuration names `SPECIFICATION Spec`, `CONSTANT Clients = {c1, c2}`, `CONSTRAINT Small` and `PROPERTY NoLostWrite`. TLC finds the paused-client overwrite in five steps. Adding `token[c] >= stored` to `Write`, the fencing check, makes it pass.
5. **Run it**:

   ```bash
   java -XX:+UseParallelGC -jar tla2tools.jar -workers auto -coverage 1 -config Lease.cfg Lease.tla
   ```

6. **Start with two nodes and two values**, then three. Grow only while a run takes minutes.
7. **Add liveness last**, with explicit fairness (`WF_vars(Action)`). Without fairness, "eventually" is violated by a system that simply stops.

## Decisions

- State count too large: remove a variable, bound message sets, declare a symmetry set, or use `-simulate` for random deep traces.
- Unbounded integers or large sets: Apalache checks symbolically, but only up to `--length` steps, 10 by default. For all lengths, prove an inductive invariant with it.
- TLC's `-deadlock` flag switches the deadlock check **off**. Use it for protocols that legitimately terminate.

## Pitfalls

- A passing check may be vacuous. In `-coverage` output, an action with zero count was never enabled.
- Symmetry reduction is unsound with liveness properties, and TLC may then miss violations.
- A state constraint cuts off behaviours and can hide liveness errors at the boundary.
- `=` with an unprimed variable in an action is a condition, not an assignment. Forgetting `UNCHANGED` makes TLC complain that the successor state is not completely specified.
- The model says nothing about whether the code follows it. Record traces from the implementation and check them against the specification, or map each action to a function in review.

## Verify

- Break the protocol on purpose, for example by removing the fencing check. TLC must yield a counterexample.
- `TypeOK` and the safety properties hold for at least three nodes.
- For each design assumption, such as "storage compares tokens atomically", name the component that ensures it.

## References

- [TLC command-line usage](https://docs.tlapl.us/using:tlc:start)
- [Specifying Systems, Leslie Lamport](https://lamport.azurewebsites.net/tla/book.html)
- [Apalache: running the tool](https://apalache-mc.org/docs/apalache/running.html)
- [Learn TLA+](https://learntla.com/)
