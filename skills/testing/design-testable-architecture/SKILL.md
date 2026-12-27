---
name: design-testable-architecture
description: Restructure or design code so business rules can be tested without a network, database, clock or a wall of mocks, using a pure core, narrow ports and one composition root. Use when unit tests need ten mocks, constructors open connections, importing a module has side effects, or "it is impossible to unit test this class". Not for adding a first test around code you cannot yet restructure; see add-tests-to-untested-legacy-code.
license: MIT
metadata:
  subcategory: strategy
  technologies: any, python, java, typescript
  stage: design
  level: senior
  environment: any
  tools: import-linter, archunit, dependency-cruiser
  outputs: separated decision and effect code, ports with fakes, dependency rule enforced in ci
  related: implement-hexagonal-architecture, choose-mocks-fakes-and-stubs, add-tests-to-untested-legacy-code, test-time-and-randomness-deterministically
  version: '1.0'
  provenance: original
---

# Design testable architecture

End state: the decisions of the system run as plain function calls in milliseconds, effects sit in thin adapters with their own integration tests, and CI rejects an import that crosses the line.

## Discover

- Count mocks per test file: `grep -rcE "mock|patch|jest\.fn|Mockito" tests | sort -t: -k2 -rn | head`. The top files point at the units with mixed responsibilities.
- Import the domain package with the network off and no environment variables: `env -i PATH="$PATH" python -c "import shop.domain"`. A failure means import-time side effects, which make every test inherit configuration.
- Look for constructors that do work: opening sockets, reading files, starting threads.

## Workflow

1. **Split deciding from doing.** Change `cancel(order_id)` that loads, checks, saves and emails into `decide_cancel(order, now) -> list[Effect]` or `-> Cancelled | Refused`. The caller loads first and performs the returned effects afterwards. The decision needs no mocks because it receives data and returns data.
2. **Pass in ambient inputs**: current time, ids, random source, configuration, current user. Pass the *value* (`now`) where one is enough, and a clock object only when the code reads time repeatedly.
3. **Make ports in the caller's vocabulary.** `PaymentGateway.charge(order_id, money)` can be faked in ten lines. A port that mirrors the vendor SDK cannot, and it lets vendor types leak into the core.
4. **Keep constructors to assignment.** Move connecting into `start()` or the composition root, so a test can build the object and never start it.
5. **Assemble in one place** and write one test that calls the real composition root with test configuration. It catches missing bindings, which no isolated unit test sees.
6. **Enforce direction in CI.** With import-linter:

   ```toml
   [tool.importlinter]
   root_package = "shop"
   include_external_packages = true

   [[tool.importlinter.contracts]]
   name = "domain stays pure"
   type = "forbidden"
   source_modules = ["shop.domain"]
   forbidden_modules = ["sqlalchemy", "requests", "shop.adapters"]
   ```

   `include_external_packages` is required, or third-party names in `forbidden_modules` are not analysed. Use ArchUnit on the JVM and dependency-cruiser for JavaScript.

## Decisions

| Situation | Do |
|---|---|
| Logic interleaved with several reads | Load everything first, then decide. If a read depends on a decision, split into two decisions |
| Loading everything is too expensive | Pass a narrow query port and give it a fake |
| Class is CRUD with no rules | Leave it alone. Test it against the real database |
| Framework forces inheritance (views, activities) | Humble object: the framework class delegates each call to a plain one |

## Pitfalls

- **An interface for every class.** One implementation plus one mock adds indirection and still couples tests to calls. Add a port only where an effect leaves the process.
- **A DI container inside unit tests.** If building the object needs the container, the dependencies are too many or hidden.
- **Lazy ORM relations in the core.** `order.lines` can run SQL, so a function that looks pure fails outside a session. Map to plain types at the boundary.
- **Test-only branches** such as `if TESTING:`. The path that ships is then the untested one.
- **Moving the logic into the adapter.** A growing `if` in an adapter means a decision escaped the core.

## Verify

- Domain tests pass with networking disabled, for example under `unshare -rn` on Linux.
- Rename a private collaborator. No core test needs an edit.
- Add a forbidden import on a branch and confirm that CI fails.
- Mocks per test in the top files from Discover fall, and those tests still catch a flipped condition.

## References

- [Import Linter contract types](https://import-linter.readthedocs.io/en/stable/contract_types/)
- [ArchUnit user guide](https://www.archunit.org/userguide/html/000_Index.html)
