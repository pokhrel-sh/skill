---
name: model-domain-with-ddd-tactical-patterns
description: Place business rules in aggregates, value objects and domain events, sizing each aggregate by the invariant it must protect in one transaction. Use when rules are duplicated across service classes, entities are bags of setters, saving one object loads half the database, or concurrent edits to unrelated fields conflict. Not for drawing service boundaries; see identify-service-boundaries-with-bounded-contexts.
license: MIT
metadata:
  subcategory: design
  technologies: any
  stage: design
  level: senior
  environment: backend service
  tools: none
  outputs: invariant list, aggregate boundaries, domain types with rule tests
  related: identify-service-boundaries-with-bounded-contexts, make-illegal-states-unrepresentable, implement-hexagonal-architecture, implement-cqrs-read-models, implement-transactional-outbox-with-kafka
  version: '1.0'
  provenance: original
---

# Model a domain with DDD tactical patterns

End state: every invariant has exactly one owner that cannot be bypassed, and each transaction modifies one aggregate.

## Discover

- Collect invariants by searching for thrown validation errors, `if` checks before saves, and database constraints. Note for each: must it hold at every commit, or may it lag by seconds?
- Measure contention: which rows are updated together, and which produce optimistic-lock or serialization failures now?
- Check that the domain deserves this. If the rules amount to "required" and "max length", keep plain CRUD.

## Workflow

1. **Classify each invariant.** "Order total may not exceed the credit limit reserved for it" must hold at commit. "Customer lifetime value is current" may lag. Only the first kind justifies being in one aggregate.
2. **Draw the smallest aggregate that covers each immediate invariant.** Start with one entity and pull in others only when an invariant spans them.
3. **Reference other aggregates by id**, never by object. This prevents accidental lazy loads and makes a two-aggregate update visible in the code.
4. **Replace primitives with value objects** where a rule attaches: `Money`, `DateRange`, `Sku`. Validate in the constructor, make them immutable, compare by value.
5. **Expose intentions.** `order.cancel(reason, now)` instead of `setStatus`. Pass time and identifiers in, so that rules are testable without mocks.
6. **Version the root.** Child-only edits must also bump the root version, otherwise two users adding lines concurrently can both pass a limit check that their combined result violates.
7. **Emit events for cross-aggregate effects** and store them in the same transaction as the state.
8. **Query around the model.** Lists and reports read through SQL projections; loading aggregates to render a table is the usual source of slowness blamed on DDD.

## Decisions

| Symptom | Move |
|---|---|
| Unrelated edits conflict on version | Aggregate too large; split along the invariants |
| A rule needs two aggregates at commit | Merge them, or reserve capacity in one, or accept detection and compensation. Choose with the business |
| Rule belongs to no entity (transfer between accounts) | Domain service that is stateless and takes aggregates as arguments |
| Collection grows without bound inside a root | Make its items their own aggregate and hold a counter on the root |
| Uniqueness across all instances (email) | Database unique constraint, translated to a domain error |

## Pitfalls

- **JPA hides the version gap.** Editing a child does not necessarily increment the parent's `@Version`; lock the root with `OPTIMISTIC_FORCE_INCREMENT` when children take part in an invariant.
- **Validation in setters or the ORM** lets reconstruction from storage fail on legacy rows. Use separate paths for creating (strict) and rehydrating (trusted).
- **Repositories per table** instead of per root let anyone save a child directly, bypassing every rule.
- **Events named after CRUD** (`OrderUpdated`) force consumers to diff. Name the fact: `OrderAddressCorrected`.
- **Layers without rules.** If each service method calls one repository method, the added structure is only cost.

## Verify

- For each invariant, a test attempts to break it through the public methods without a database.
- A concurrent test with two transactions editing different children ends with one retry and an intact invariant.
- SQL logging of one command shows writes to a single root, plus its event rows.
- `git grep` finds no assignments to aggregate fields outside its own module.

## References

- [Effective aggregate design, Vaughn Vernon](https://www.dddcommunity.org/library/vernon_2011/)
- [DDD reference, Eric Evans](https://www.domainlanguage.com/ddd/reference/)
- [Jakarta Persistence 3.1: optimistic locking and lock modes](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
