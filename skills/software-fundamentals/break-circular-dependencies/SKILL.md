---
name: break-circular-dependencies
description: Find import, package, build and runtime cycles, pick the edge that is cheapest to cut, and keep the graph acyclic in CI. Use for "Cannot access before initialization", an import that is undefined at startup, "partially initialized module", "import cycle not allowed", Spring bean cycle errors, or a monorepo build order that cannot be resolved. Not for general coupling; see refactor-tightly-coupled-modules.
license: MIT
metadata:
  subcategory: refactoring
  technologies: javascript, typescript, python, go, java
  stage: debug
  level: mid
  environment: any
  tools: madge, dependency-cruiser, import-linter
  outputs: cycle list, cut edges, acyclic check in CI
  related: refactor-tightly-coupled-modules, prevent-python-import-and-circularity-problems, structure-javascript-monorepos, structure-modular-monolith
  version: '1.0'
  provenance: original
---

# Break circular dependencies

End state: the module graph has no runtime cycles, the build proves it, and no lazy import remains as a workaround without a reason.

## Recognise the symptom

| Message or behaviour | What happened |
|---|---|
| `ReferenceError: Cannot access 'x' before initialization` | ES module cycle; the binding is not evaluated yet |
| Import is `undefined` or `{}` at load and fine later | CommonJS returned the unfinished `exports` object |
| `cannot import name 'x' from 'a'`, `partially initialized module` | Python `from a import x` ran before `a` reached `x` |
| `Class extends value undefined` | Base class module sits later in the cycle |
| Passes in the app, fails in one test file | The test enters the cycle from a different module |
| `import cycle not allowed` | Go refuses it at compile time |

## Workflow

1. **List cycles with a tool**, separating type-only ones, which vanish at runtime:

   ```bash
   npx madge --circular --extensions ts,tsx src
   npx depcruise --init && npx depcruise src     # the generated rules include no-circular
   python -X importtime -c "import app" 2> import.log
   ```

   Madge counts `import type` unless `skipTypeImports` is set under `detectiveOptions.ts`.
2. **Reduce to strongly connected groups.** Fifty reported cycles often share two or three edges; cut the ones appearing in most cycles.
3. **Choose the cut** by asking what the edge is for:

   - *A type or constant only*: move it to a leaf module that imports nothing.
   - *One function that belongs elsewhere*: move the function to its data.
   - *Low level calls high level* (model calls service): invert it. The low-level module accepts a callback or interface; wiring happens at the entry point.
   - *Notification*: publish an event or let the caller invoke both.
   - *Both directions are heavy*: they are one module. Merge them.
4. **Remove barrel files from inside the package.** An `index.ts` that re-exports everything makes each internal `import { x } from "."` a cycle through all siblings. Import siblings directly; keep the barrel for outsiders.
5. **Gate it.** Fail CI on new cycles, with the current ones baselined if there are too many to fix now.

## Pitfalls

- **Lazy import as the fix.** Moving an import into a function hides the cycle, moves the failure to first call and slows that request. Accept it only as a dated stopgap or for a truly optional dependency.
- **Reordering imports** makes the crash disappear until a formatter sorts them again.
- **Bundlers mask or create the failure.** Scope hoisting and chunk splitting change evaluation order, so development works and production throws.
- **`TYPE_CHECKING` imports** solve annotations, but frameworks that evaluate annotations at runtime, such as Pydantic and FastAPI, still need the real name.
- **Spring Boot forbids bean cycles by default since 2.6.** Setting `spring.main.allow-circular-references=true` restores them along with half-initialised beans. Restructure instead; constructor injection reveals the cycle honestly.
- **Database and service cycles** pass every import checker. Two services that call each other can deadlock their thread pools and cannot be deployed in order.

## Verify

- Import each module alone in a fresh process; every one must load:

  ```bash
  for f in $(git ls-files 'app/*.py' | sed 's/\.py$//; s/\/__init__$//; s/\//./g'); do
    python -c "import $f" || echo "FAIL $f"
  done
  ```

- Run the production bundle, not just the development server.
- Reintroduce a cycle in a scratch branch and watch CI reject it.

## References

- [Node.js: module cycles](https://nodejs.org/api/modules.html#cycles)
- [Madge](https://github.com/pahen/madge)
- [Python FAQ: imports and cycles](https://docs.python.org/3/faq/programming.html#what-are-the-best-practices-for-using-import-in-a-module)
- [Spring Boot 2.6 release notes: circular references](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-2.6-Release-Notes)
