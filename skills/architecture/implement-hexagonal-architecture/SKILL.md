---
name: implement-hexagonal-architecture
description: Put business rules behind ports so frameworks, databases and vendors become replaceable adapters, with the dependency rule enforced by a test. Use when business logic can only be tested by booting the web framework or a database, when ORM entities or HTTP types appear inside domain code, or when a vendor swap would touch every file. Not for translating a foreign model at a system boundary; see design-anti-corruption-layer.
license: MIT
metadata:
  subcategory: styles
  technologies: java, archunit, python, typescript
  stage: implement
  level: mid
  environment: backend service
  tools: architecture test library
  outputs: port interfaces, adapters, dependency test, contract tests for adapters
  related: design-testable-architecture, design-anti-corruption-layer, structure-modular-monolith, model-domain-with-ddd-tactical-patterns, choose-mocks-fakes-and-stubs
  version: '1.0'
  provenance: original
---

# Implement hexagonal architecture

End state: the core compiles without the framework on its classpath, its tests run in milliseconds, and every outside technology is reached through an interface the core owns.

## Decisions

Apply it where rules are, not everywhere.

| Code | Do |
|---|---|
| Rules with branches, invariants, money, scheduling | Full ports and adapters |
| CRUD screens over one table | Skip it. A port that mirrors the ORM one-to-one adds three mappings and hides nothing |
| Glue between two vendors | One adapter each, almost no core |

A useful trigger: if explaining the module's behaviour to a domain expert takes more than "it saves the form", it deserves a core.

## Workflow

1. **Pick one use case**, not a layer. Convert it end to end, then the next. A horizontal pass that extracts all repositories first leaves weeks of indirection with no benefit.
2. **Write the driven port in the core's vocabulary.** `unpaidOrdersDueBefore(date)` is a port. `find(Specification)` or returning a `Page` is the ORM in disguise.
3. **Make the use case an ordinary function or class** taking plain input and returning plain output. No request objects, session handles or annotations.
4. **Keep domain types separate from persistence types only where their shapes differ.** Mapping identical structures by hand is where teams abandon the approach. Start with one shared type plus an exclusion for annotations, and split when the table and the model pull apart.
5. **Assign the transaction.** The use case defines what must be atomic; an outer decorator or the composition root opens the transaction. If each repository adapter commits by itself, two writes in one use case are no longer atomic, and tests with in-memory fakes will not notice.
6. **Wire in one place**, the composition root. Service locators inside the core recreate the dependency.
7. **Enforce the direction.**

   ```java
   @ArchTest
   static final ArchRule core_is_free_of_frameworks = noClasses()
       .that().resideInAPackage("..core..")
       .should().dependOnClassesThat()
       .resideInAnyPackage("..adapter..", "org.springframework..", "jakarta.persistence..");
   ```

   In Python, an import-linter `forbidden` contract needs `include_external_packages = true` to see third-party imports.

## Pitfalls

- **Exceptions leak through ports.** An adapter that lets `SQLIntegrityConstraintViolation` escape forces the core to know the database. Translate to a named outcome such as `EmailTaken` in the adapter.
- **Lazy-loaded entities** carry a live session into the core. The failure appears far away as `LazyInitializationException`, or as hidden queries in a loop.
- **Fakes that are kinder than reality.** An in-memory repository returns the same object instance, so a missing `save` still passes. Make the fake copy on write and on read.
- **One interface per class**, all with a single production implementation and names like `IOrderService`. Inbound ports rarely need an interface; outbound ones do.
- **Time, randomness and identifiers** are outside dependencies too. A core that reads the system clock is not isolated.

## Verify

- Run one shared contract test suite against both the fake and the real adapter (the latter in a container). Divergence here is the bug that unit tests would have hidden.
- Delete the framework dependency from the core's build module and compile it alone.
- Change one persistence detail, such as splitting a column. The diff must stay inside the adapter.
- Compare core test run time before and after; if it still needs seconds of startup, something is being booted.

## References

- [Hexagonal architecture, Alistair Cockburn](https://alistair.cockburn.us/hexagonal-architecture/)
- [ArchUnit user guide](https://www.archunit.org/userguide/html/000_Index.html)
