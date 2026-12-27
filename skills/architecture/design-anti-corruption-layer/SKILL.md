---
name: design-anti-corruption-layer
description: Build a translation layer that keeps another system's model, codes and quirks out of your domain code. Use when vendor or legacy field names spread through business logic, when status codes like "07" appear in conditionals, when a partner API upgrade touches dozens of files, or when a new service must talk to an old one with a different model. Not for transport problems such as files, SOAP or batch windows; see integrate-legacy-systems.
license: MIT
metadata:
  subcategory: boundaries
  technologies: any
  stage: design
  level: senior
  environment: backend service
  tools: http recorder
  outputs: translation module, mapping table, unknown-value policy, fixture-based tests
  related: integrate-legacy-systems, implement-hexagonal-architecture, migrate-with-strangler-fig, identify-service-boundaries-with-bounded-contexts, stub-external-http-services
  version: '1.0'
  provenance: original
---

# Design an anti-corruption layer

End state: one module knows the foreign model. Everything else speaks your domain's terms, and a value the foreign system has never sent before causes a visible, contained event.

## Decisions

| Condition | Do |
|---|---|
| Their model is good enough and they will not change for you | Conform. Use it directly and accept the dependency; a layer that renames fields one-to-one is pure cost |
| Their model contradicts yours, or two vendors fill one role | Build the layer |
| One consumer | In-process module |
| Three or more services need the same translation | One shared adapter service, owned by a team, publishing events in your language |
| Integration ends within months | Keep it thin and colocated, with the deletion date in the ticket |

## Workflow

1. **Start from what your domain asks**, not from their endpoints. Write the interface as three or four questions, such as `creditStanding(customerId)`. If the interface has as many methods as their API, it translates nothing.
2. **Record real responses** before writing mappings, including errors, nulls and very old records. Vendor documentation describes the intended values.
3. **Write the mapping as data**, reviewed by someone who knows both sides:

   ```python
   STANDING = {
       ("A", None): Standing.GOOD,
       ("A", "07"): Standing.PAYMENT_PLAN,   # 07 means dunning paused, not blocked
       ("S", None): Standing.BLOCKED,
   }

   def to_standing(status, reason):
       try:
           return STANDING[(status, reason or None)]
       except KeyError:
           raise UnmappedValue("standing", status, reason) from None
   ```

4. **Decide the policy for unmapped values per field.** Reject when money or access depends on it. Otherwise return an explicit `UNKNOWN`, count it, and keep going. A default branch that maps the unknown to "active" is how blocked customers get shipments.
5. **Translate identity as well.** Store the pair (their ID, your ID) in your own table. Do not let their key become your primary key; mergers, re-imports and environment refreshes change it.
6. **Translate failure.** Convert their timeouts, HTTP 200 responses with an error body, and maintenance pages into your own small set: unavailable, rejected, not found.
7. **Keep the raw payload** for a limited time next to the translated result. Mapping disputes are otherwise impossible to settle. Apply the same privacy rules as to the source.

## Pitfalls

- **Business rules move into the translator.** A mapping that computes discounts is a second domain model. It may translate, validate and combine calls, nothing more.
- **Bidirectional mappings that lose information.** Reading eight codes into three states and writing back destroys the distinction. On write, load the current foreign record, change only your fields, and send the original values for the rest.
- **Their types in your signatures.** Returning the generated SDK class from the layer leaks everything. Block imports of the SDK package elsewhere with a dependency rule.
- **Caching foreign data without its timestamp.** Callers cannot tell a current answer from yesterday's.
- **Empty string, null, `"0000-00-00"` and `"N/A"`** often all mean "missing" in one field. Normalise them at the edge.

## Verify

- Search the codebase for foreign field names and code literals. Hits outside the layer are the remaining work.
- Run the recorded payloads as golden tests, plus one with an invented status code; the chosen policy must be visible in metrics.
- Read a record, write it back unchanged, and diff it in the foreign system's sandbox.
- Graph unmapped values by field. New ones after a vendor release are the early warning.

## References

- [Azure Architecture Center: Anti-corruption Layer pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer)
- [Context mapping patterns, DDD Crew](https://github.com/ddd-crew/context-mapping)
