---
name: identify-service-boundaries-with-bounded-contexts
description: Find where a system should be cut by combining domain language, change history and transaction needs, and test candidate cuts before building them. Use when drawing service or module boundaries, when one feature always touches several services, when the word "customer" or "order" means different things to different teams, or when two services share a table. Not for deciding whether to distribute at all; see decide-monolith-versus-microservices.
license: MIT
metadata:
  subcategory: boundaries
  technologies: any, ddd, git
  stage: design
  level: senior
  environment: any
  tools: git, python
  outputs: context map, boundary candidates with evidence, ownership of data and rules
  related: decide-monolith-versus-microservices, structure-modular-monolith, model-domain-with-ddd-tactical-patterns, design-anti-corruption-layer, extract-service-from-monolith
  version: '1.0'
  provenance: original
---

# Identify service boundaries with bounded contexts

End state: a context map where each rule and each piece of data has one owner, backed by three independent kinds of evidence that agree.

## Workflow

1. **Collect language evidence.** Interview two or three people per department and note where one word changes meaning. "Product" is a page to merchandising, a box with a weight to the warehouse and a tax code to finance. Three models, not one shared `Product`. A term that everyone defines identically is not a boundary signal.
2. **Lay out events on a timeline** (order placed, stock reserved, invoice issued). Mark the *pivotal* ones, after which different people care. Handovers between departments sit close to good boundaries.
3. **Collect change evidence from history.** The bundled `scripts/cochange.py` reads a git log on standard input and ranks module pairs that change together:

   ```bash
   git log --since=12.months --no-merges --name-only --format=commit:%H \
     | python3 "$SKILL_DIR/scripts/cochange.py" --under src --depth 1
   ```

   `SKILL_DIR` is the directory of this file. `share` near 1 with a high `lift` means the two rarely change apart, so a boundary between them would turn routine work into coordinated releases. Rerun with `--max-modules` raised if most commits were skipped as sweeping.
4. **Collect transaction evidence.** List every transaction that writes tables in two candidate contexts, and ask the domain expert what happens if the second write arrives a minute later. "Someone fixes it by hand today" means it can be asynchronous. "We would have sold the same seat twice" means both writes belong in one context.
5. **Draw candidates and assign ownership** for every rule, not only every table. The context that decides is the owner; others hold copies.
6. **Label each relationship** by who bends: shared kernel, customer/supplier, conformist, or anti-corruption layer. An unlabelled arrow is where the integration dispute will be.
7. **Replay real work.** Take 15 recent features and 10 incidents and mark which contexts each touches. Prefer the candidate where most stay inside one.

## Decisions

| Evidence conflict | Prefer |
|---|---|
| Language differs, but the code always changes together | One deployable, two modules inside it. Look again in six months |
| Change history is independent, but a rule needs both atomically | Move the rule's data into one side; do not add a distributed transaction |
| Two teams want the same context | Split the context only if its language splits. Otherwise fix team ownership |
| Context too small to have its own rules | It is a library or a table, not a context |

## Pitfalls

- **Cutting by noun.** `CustomerService` becomes a dependency of everything because every context needs some customer facts. Each context should own the facts it decides on: billing address with billing, delivery preferences with shipping.
- **Cutting by technical layer**, such as a "validation service" or a "database service", guarantees that every feature crosses it.
- **History describes the present structure.** Files that change together may do so because of the current mess, such as a shared DTO package. Read a sample of commits behind each strong pair before trusting it.
- **Subdomain and context are different things.** A bought CRM may span three subdomains; you still map it as one context with its own language.
- **A map with a single, central "core" context** usually means the old monolith was renamed.

## Verify

- For each boundary, name one decision each side can change without asking the other. If none exists, remove the boundary.
- The number of synchronous calls needed by the top five user actions is counted, and none exceeds two hops.
- A domain expert from each area can read their context's terms and object to nothing.

## References

- [BoundedContext, Martin Fowler](https://martinfowler.com/bliki/BoundedContext.html)
- [Context mapping patterns, DDD Crew](https://github.com/ddd-crew/context-mapping)
- [Azure Architecture Center: domain analysis for microservices](https://learn.microsoft.com/en-us/azure/architecture/microservices/model/domain-analysis)
