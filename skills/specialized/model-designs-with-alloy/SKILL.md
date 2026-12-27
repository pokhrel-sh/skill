---
name: model-designs-with-alloy
description: Explore data models, permission schemes and configuration rules in Alloy 6 to find small counterexamples before coding. Use when access rules interact in unclear ways, a schema permits states nobody intended, a check passes suspiciously, or a refactoring must preserve a relational rule. Not for message ordering and fairness; see model-protocols-with-tla-plus.
license: MIT
metadata:
  subcategory: formal-methods
  technologies: alloy
  stage: design
  level: mid
  environment: any
  tools: alloy analyzer, java
  outputs: alloy model, counterexamples, revised rules
  related: model-protocols-with-tla-plus, model-rbac-and-abac-authorization, make-illegal-states-unrepresentable, design-security-boundaries-and-sandboxing
  version: '1.0'
  provenance: original
---

# Model designs with Alloy

End state: a one-page relational model, a few readable example instances, and assertions that either hold in a stated scope or gave a counterexample that changed the design.

## Workflow

1. **Name the nouns as signatures and the links as fields.** Add nothing that no question depends on.
2. **Look at instances before asserting anything.** Execute `run {} for 4` and look. Impossible-looking pictures expose missing rules faster than thinking does.
3. **Put a rule in a `fact` only if something enforces it**, such as a database constraint. Otherwise make it a predicate and test what happens without it.
4. **Write assertions as claims you expect to be true**, then `check`.

   ```text
   sig User {}
   sig Role { inherits: set Role, holders: set User }
   sig Doc { readers: set Role }

   fun effective[u: User]: set Role { (holders.u).*inherits }
   pred canRead[u: User, d: Doc] { some effective[u] & d.readers }

   fact acyclic { no r: Role | r in r.^inherits }

   run indirect { some u: User, d: Doc | canRead[u, d] and no holders.u & d.readers } for 4
   assert directOnly { all u: User, d: Doc | canRead[u, d] implies some holders.u & d.readers }
   check directOnly for 5
   ```

   Here the check yields a counterexample: access through an inherited role. That is either the feature or the leak, and now somebody has to say which.
5. **Raise the scope until it is slow.** Most design errors show up with three to five atoms per signature.
6. **For state changes** mark fields `var`, write actions with primed values, and use temporal operators: `always`, `eventually`, `after`.
7. **Convert each counterexample** into a unit test, a database constraint or an amended rule.

## Command line

Version 6.2 of the distribution jar can run headless, so a model can be a CI step:

```bash
java -jar org.alloytools.alloy.dist.jar exec -f -o out model.als
```

For a `check`, the word `SAT` means a counterexample was found and `UNSAT` means none exists in scope. Reading it as "satisfied" gets the result backwards.

## Pitfalls

- **Default scope is 3** for each top-level signature, and time defaults to 10 steps. "No counterexample found" is a statement about that scope only.
- Contradictory facts leave no instances, so every check passes. Keep one `run` that must be satisfiable next to the checks.
- Integers are tiny: `for 4 Int` covers -8 to 7. Instances that would overflow are excluded, which can hide a counterexample. Model ordering with `util/ordering` instead of numbers.
- `util/ordering` forces its signature to contain exactly the scope's number of atoms.
- `a.b` is a relational join, not field access. If `b` is empty the result is the empty set, not a null error, and `all x: none | ...` is true.
- `x != y` must be stated. Two quantified variables may denote the same atom, and the first counterexample is often that.
- `set` is not implied: a field declared `f: T` means exactly one. Write `lone` or `set` deliberately.

## Verify

- Every action or rule appears in at least one displayed instance.
- Remove each fact in turn. If no check changes, the fact is unnecessary or the assertion is too weak.
- Someone who did not write the model explains two instances using the domain's vocabulary.
- Assertions record the scope at which they were checked, in a comment or in CI.

## References

- [Alloy language reference](https://alloytools.org/spec.html)
- [Alloy 6, mutable state and temporal logic](https://alloytools.org/alloy6.html)
- [Practical Alloy](https://practicalalloy.github.io/)
