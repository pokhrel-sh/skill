---
name: design-graphql-schema-evolution
description: Design and change a GraphQL schema without versions, choosing nullability, connections, mutation payloads and a deprecation path backed by field usage. Use when adding or removing fields on a live graph, when one failing resolver blanks a whole response, when a new enum value breaks mobile apps, or when nobody knows who still queries a field. Not for resolver performance or hostile queries; see prevent-graphql-n-plus-one-and-abuse.
license: MIT
metadata:
  subcategory: apis
  technologies: graphql
  stage: design
  level: senior
  environment: backend service
  tools: graphql schema diff
  outputs: schema change plan, ci schema check, deprecation schedule
  related: prevent-graphql-n-plus-one-and-abuse, version-http-apis, prevent-breaking-changes-in-public-apis, implement-cursor-pagination, design-backend-for-frontend
  version: '1.0'
  provenance: original
---

# Evolve a GraphQL schema without breaking clients

End state: every schema change is classified by a diff in CI, removals are gated on observed usage per client, and a partial failure costs the client one field, not the page.

## Workflow

1. **Record field usage first**, keyed by client name, client version and operation name. Reject or alert on operations without a client identity; a removal decision is impossible without it. Count input fields, arguments and enum values too, which many usage reports omit.
2. **Diff in CI** against the schema running in production, not against the main branch, which may be ahead of it. In graphql-js, `findBreakingChanges` and `findDangerousChanges` give two lists. Fail on the first and require a named approver for the second.
3. **Classify with this table.**

   | Change | Effect on existing clients |
   |---|---|
   | Output field `T` to `T!` | Safe |
   | Output field `T!` to `T` | Breaking: generated types drop the null check |
   | Input or argument `T!` to `T` | Safe |
   | New required argument or input field without a default | Breaking |
   | New enum value or union member | Dangerous: exhaustive switches and strict decoders fail |
   | Changed default value of an argument | Dangerous and silent |

4. **Add, migrate, remove.** Ship the replacement, mark the old one `@deprecated(reason: "Use X. Removal after DATE")`, contact the clients still seen, then remove once usage is zero for longer than your slowest release train. For store-distributed apps that can be a year or more.
5. **Deprecating an input**: the directive is not allowed on a required argument or input field. Make it optional first, release, then deprecate.
6. **Model mutations** with a dedicated input type and payload type each. Return expected business failures as typed payload members, and keep the top-level `errors` array for faults the user cannot fix.

## Decisions

- **Nullable by default for anything crossing a service or permission boundary.** An error in a non-null field propagates to the nearest nullable ancestor, so one failed `avatar: Image!` inside `[User!]!` can null the whole list. Use `!` where the parent is meaningless without the value.
- **Connection or plain list?** Choose a connection as soon as the list can outgrow one page. Converting `[Item]` later is breaking.
- **Mutually exclusive inputs**: use `@oneOf` (September 2025 edition of the spec) if your server and code generators support it. Otherwise separate mutations beat a bag of optional fields.
- **Per-screen fields** age badly. Name fields for the domain and let the client compose them.

## Pitfalls

- **Zero usage in the last week proves little.** Quarterly reports, admin tools and dormant app versions reappear. Do a brownout: return errors for the field for an hour and watch who complains.
- **An unknown enum value crashes old mobile code generation.** Confirm each client's fallback case before the server emits the value, not merely before the schema includes it.
- **Reusing a removed field name with a new type** collides with normalised client caches that still hold the old shape.
- **Types named after the backend** (`UserDto`, `OrderV2`) export refactors to every consumer.

## Verify

- Replay a day's distinct production operations through validation against the proposed schema. None fails.
- Force each nullable boundary resolver to throw. Siblings still return data and `errors[].path` points at the failed field.
- Build the oldest supported client against a server that returns the new enum value.
- The deprecation report names a client owner for every deprecated field still in use.

## References

- [GraphQL specification, September 2025](https://spec.graphql.org/September2025/)
- [GraphQL Cursor Connections specification](https://relay.dev/graphql/connections.htm)
- [GraphQL schema design guidance](https://graphql.org/learn/schema-design/)
