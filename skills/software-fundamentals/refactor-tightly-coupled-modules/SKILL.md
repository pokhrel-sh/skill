---
name: refactor-tightly-coupled-modules
description: Reduce coupling between modules by measuring co-change, choosing a seam, inverting or moving the dependency in releasable steps and enforcing the new boundary in CI. Use when a small change edits many directories, two modules read each other's tables or internals, or nothing can be tested alone. Not for import cycles specifically; see break-circular-dependencies.
license: MIT
metadata:
  subcategory: refactoring
  technologies: any
  stage: maintain
  level: senior
  environment: any
  tools: git, dependency-cruiser, import-linter
  outputs: coupling evidence, target boundary, staged change list, CI rule
  related: break-circular-dependencies, choose-composition-over-inheritance-refactors, structure-modular-monolith, characterize-legacy-code-before-change, decide-rewrite-versus-refactor
  version: '1.0'
  provenance: original
---

# Refactor tightly coupled modules

End state: the chosen change that used to touch several modules now touches one, and CI rejects a return of the removed dependency.

## Discover

Measure which directories change together; imports show only the visible half:

```bash
git log --since=1.year --no-merges --format='@%h' --name-only -- src \
  | awk '/^@/{for(a in s)for(b in s)if(a<b)c[a" "b]++; delete s; next}
         NF{split($0,p,"/"); s[p[1]"/"p[2]]=1}
         END{for(a in s)for(b in s)if(a<b)c[a" "b]++; for(k in c)print c[k],k}' \
  | sort -rn | head -15
```

A pair that changes together often but has no import between them shares something implicit: a table, a JSON shape, a string constant, or knowledge duplicated in both. That pair costs the most, since no tool warns you.

## Workflow

1. **Pick a target change**, a real upcoming one, and list the files it would touch. This is the metric. "Cleaner" is not.
2. **Name the coupling** for each edge, then apply its remedy:

   | Coupling | Remedy |
   |---|---|
   | Reaches into internals | Publish a narrow function; hide the rest |
   | Shared table | One owner writes; others go through its interface or a view |
   | Shared mutable object or global | Pass values; return results |
   | Control flag telling the callee how to behave | Split into two functions |
   | Call order must be A then B | One operation that does both, or a returned handle needed for B |
   | A only notifies B | A publishes an event; B subscribes |

3. **Create the seam first, without moving code.** Add the new interface next to the old path and delegate to the old implementation. Merge.
4. **Migrate callers in batches**, each a mergeable change. Keep the count of remaining callers visible in the pull request text.
5. **Move files in a commit containing only moves**, so rename detection keeps history followable.
6. **Forbid the old edge in CI**, listing present violations as exceptions that may only shrink:

   ```ini
   # .importlinter, checked by running lint-imports
   [importlinter]
   root_package = shop

   [importlinter:contract:billing]
   name = Billing must not reach into orders internals
   type = forbidden
   source_modules = shop.billing
   forbidden_modules = shop.orders.internal
   ```

   That is `import-linter` for Python. Use `dependency-cruiser` rules for JavaScript and TypeScript, ArchUnit for Java, and `internal/` packages in Go.
7. **Delete the old path** in the same week as the last migration.

## Decisions

- Two modules nearly always change together for one reason: merge them. The boundary is wrong, not the coupling.
- Dependency is stable (types, standard formats): leave it. Decoupling from things that never change is pure cost.
- An event would replace a call whose result the caller needs: keep the call. Events that wait for replies are worse calls.
- One side changes weekly, the other yearly: the volatile side should depend on the stable one.

## Pitfalls

- **An interface with one implementation and identical methods** adds a file, not independence. The seam must hide a decision.
- **A `common` or `shared` module** becomes the new hub. Everything depends on it, so each edit rebuilds and retests everything.
- **Transactions cross the seam.** Splitting a call into an event moves it out of the original commit. Find such places before, not after.
- **Test doubles freeze the old shape.** Heavily mocked tests pass while real wiring is broken; add one test through the actual composition root.
- **Long-lived refactoring branches** collide with feature work. If a step cannot merge within a day or two, cut it smaller.

## Verify

- Perform the target change and compare touched files with the initial list.
- The module's tests run with the other module's directory absent or stubbed at the published interface.
- Introduce the banned import on purpose; CI fails.
- Rerun the co-change query some months later and see whether the pair dropped.

## References

- [Import Linter contract types](https://import-linter.readthedocs.io/en/stable/)
- [dependency-cruiser rules](https://github.com/sverweij/dependency-cruiser/blob/main/doc/rules-tutorial.md)
- [Branch by abstraction](https://martinfowler.com/bliki/BranchByAbstraction.html)
