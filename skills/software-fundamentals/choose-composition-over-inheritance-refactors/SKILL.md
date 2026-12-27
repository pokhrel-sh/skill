---
name: choose-composition-over-inheritance-refactors
description: Decide whether an inheritance hierarchy should stay, and convert it to delegation or strategies in small safe steps when it should not. Use when a base class change breaks unrelated subclasses, subclasses override methods to do nothing or throw, combinations need classes like CachedRetryingClient, or tests must subclass to stub behaviour. Not for cross-module untangling; see refactor-tightly-coupled-modules.
license: MIT
metadata:
  subcategory: design
  technologies: java, csharp, python, typescript, cpp, kotlin
  stage: maintain
  level: mid
  environment: any
  tools: ide refactoring, test runner
  outputs: refactored collaborators, removed base class or documented reason to keep it
  related: refactor-tightly-coupled-modules, characterize-legacy-code-before-change, design-stable-library-apis, consolidate-duplicated-functionality
  version: '1.0'
  provenance: original
---

# Choose composition over inheritance refactors

End state: subclass relationships remain only where substitutability is real, and every other shared behaviour is a collaborator that can be swapped and tested alone.

## Discover

- Map overrides against calls. The danger is the base class calling its own overridable methods, since each of those is an undocumented contract.
- For every subclass, list methods overridden to throw, return empty, or call `super` with extra steps. A throwing override means the subtype cannot stand in for its parent.
- Count the axes of variation. `JsonFileExporter`, `CsvFileExporter`, `JsonS3Exporter` shows two axes forced into one tree; class count multiplies with each new axis.

## Decisions

| Situation | Choice |
|---|---|
| Subtype honours every parent promise, one axis, same owner | Keep inheritance |
| Closed set of cases with differing data | Sum type or sealed hierarchy without shared code |
| Reuse of helper code only | Extract functions; no class relationship needed |
| Behaviour varies independently or at runtime | Inject a strategy |
| Add behaviour around the same interface | Decorator, wrapping the interface |
| Framework requires a base class | Keep the subclass as a thin shell that delegates to a plain object |

## Workflow

1. **Pin current behaviour of each concrete class** with tests through its public methods. Test subclasses, not the base, as the interplay is what will break.
2. **Extract an interface** with only the methods that callers use, and switch callers to it. This alone reveals how little of the base is part of the contract.
3. **Turn each overridable hook into a collaborator.** Move the hook's body into a strategy object passed to the constructor; the base's template method calls the field.
4. **Convert one subclass at a time** into configuration of the now-concrete class: `new Exporter(new JsonFormat(), new S3Sink())`. Keep the old class name as a factory or thin subclass until callers move.
5. **Make the base class final** once no subclass remains, so the tree cannot regrow.
6. **Collapse** any strategy that ended with a single implementation and no test double.

## Pitfalls

- **Self-calls stop being overridden.** With inheritance, `base.process()` calls the subclass's `validate()`. With a decorator, the inner object calls its own `validate()`. Logging, caching or auth wrapped that way is silently skipped for internal calls. The same effect explains why Spring `@Transactional` does nothing on a self-invocation.
- **Constructor order.** In Java a base constructor that calls an overridable method runs it before the subclass fields are initialised; in C# the field initialisers have run but the subclass constructor body has not. Extracting the hook changes this timing, so expect differences there.
- **Identity checks.** `instanceof BaseService`, `isinstance`, ORM discriminator columns, exception handlers and serialised class names all depend on the hierarchy. Search for them before renaming or removing a class.
- **Protected fields are public API** to every subclass, including those in other repositories.
- **Python mixins** depend on method resolution order; print `Cls.__mro__` before and after changing bases.
- **Passing `this` to the strategy** recreates the coupling in the other direction. Pass the values it needs.

## Verify

- The pinned tests pass unchanged for each concrete behaviour.
- A new combination, such as CSV to S3, needs one line of wiring and no new class.
- Each strategy is tested without constructing the host object.
- Search shows no remaining override whose body is empty or only throws.

## References

- [Spring: proxies and self-invocation](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)
- [Refactoring catalog: replace superclass with delegate](https://refactoring.com/catalog/replaceSuperclassWithDelegate.html)
- [Refactoring catalog: replace subclass with delegate](https://refactoring.com/catalog/replaceSubclassWithDelegate.html)
