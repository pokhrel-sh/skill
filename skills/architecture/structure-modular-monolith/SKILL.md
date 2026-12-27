---
name: structure-modular-monolith
description: Split one deployable into modules with enforced dependencies, private tables and narrow public interfaces, checked in CI. Use when every change touches the whole codebase, when modules exist as folders but import each other freely, when teams collide in one repository, or when someone proposes microservices mainly to get boundaries. Not for deciding whether to distribute at all; see decide-monolith-versus-microservices.
license: MIT
metadata:
  subcategory: styles
  technologies: spring-modulith, packwerk, import-linter, postgresql
  stage: design
  level: senior
  environment: backend service
  tools: dependency linter, sql client
  outputs: module map, dependency rules in CI, per-module schemas, violation baseline
  related: decide-monolith-versus-microservices, identify-service-boundaries-with-bounded-contexts, extract-service-from-monolith, break-circular-dependencies, implement-hexagonal-architecture
  version: '1.0'
  provenance: original
---

# Structure a modular monolith

End state: a build fails when a module reaches into another's internals or tables, and each module could be reasoned about, tested and owned alone while still shipping as one process.

## Discover

- Export the real import graph before drawing the desired one. Rank cross-module edges by count; a few hub packages (`common`, `utils`, `models`) usually carry most of them.
- List which code writes each table. A table with two writing modules is a boundary problem that no import rule will show.
- Check for joins across intended modules. They decide how expensive the split is.

## Workflow

1. **Name 5 to 10 modules by business capability**, each with one owner. If `orders` and `invoices` cannot be described without each other, make them one module now and split later; merging is the harder direction once interfaces exist.
2. **Give each module one public entry point** and make the rest internal by whatever the language enforces: package-private types in Java, `internal/` in Go, an exported package root in TypeScript.
3. **Turn on the checker with today's violations recorded as a baseline**, so the count can only fall. Packwerk writes `package_todo.yml` through `bin/packwerk update-todo`; ArchUnit has `FreezingArchRule`; import-linter takes `ignore_imports`.

   ```toml
   [tool.importlinter]
   root_package = "shop"

   [[tool.importlinter.contracts]]
   name = "Business modules are independent"
   type = "independence"
   modules = ["shop.orders", "shop.billing", "shop.catalog"]
   ```

   Run `lint-imports` in CI. For Spring, `ApplicationModules.of(App.class).verify()` in a test rejects cycles and access to nested packages.
4. **Separate the data next.** One schema per module, one database role per module, `GRANT` only on its own schema. Foreign keys between schemas are replaced by plain identifiers, because an FK recreates the coupling that the import rule removed.
5. **Choose the call style per edge.** Synchronous in-process call when the caller needs the answer; an in-process event when it does not. Do not put HTTP between modules "to prepare for extraction".
6. **Drain `common`.** Move each class to the module that changes it most. What remains should be technical (money type, clock), not business.

## Decisions

| Question | Rule |
|---|---|
| One transaction across two modules? | Allow it only through the owning module's interface, and record it: it is the exact list of sagas you would need after extraction |
| A report needs five modules' data? | Build a read model fed by events, or a reporting module with read-only grants. Never open the schemas |

## Pitfalls

- **In-process events that vanish.** Spring's `@TransactionalEventListener` runs after commit, so a crash or listener exception loses the event unless Spring Modulith's publication registry stores it. In the registry's default completion mode finished rows are kept, so schedule a purge.
- **Independence contracts catch indirect imports too.** A shared helper that imports `billing` makes `orders` fail. Fix the helper; ignoring that edge hides the leak.
- **ORM relationships cross boundaries silently.** `order.customer.address` compiles, lints clean and loads another module's table.
- **Test suites that boot everything** keep modules coupled. A module whose tests need another module's fixtures has a leaking interface.

## Verify

- Add a forbidden import on a branch. CI must fail with the module names in the message.
- Run each module's tests under its own database role. Permission errors reveal the remaining cross-schema queries.
- Track two numbers monthly: baseline violations, and the share of commits touching more than one module. Falling violations with a flat share means the boundaries are in the wrong place.

## References

- [Spring Modulith: verifying module structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith: application events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Import Linter contract types](https://import-linter.readthedocs.io/en/stable/contract_types/)
- [Packwerk](https://github.com/Shopify/packwerk)
