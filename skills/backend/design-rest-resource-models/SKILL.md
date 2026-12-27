---
name: design-rest-resource-models
description: Shape HTTP resources, URIs, methods, partial updates and concurrency control so clients can evolve independently. Use when designing new REST endpoints, arguing over nested URLs or verbs in paths, seeing lost updates from two editors, or unsure how PATCH should clear a field. Not for error bodies (design-api-error-contracts), paging (implement-cursor-pagination) or versions (version-http-apis).
license: MIT
metadata:
  subcategory: apis
  technologies: http, rest, openapi
  stage: design
  level: mid
  environment: backend service
  tools: curl, openapi linter
  outputs: resource model, uri and method table, openapi description
  related: design-api-error-contracts, implement-cursor-pagination, version-http-apis, implement-idempotency-keys, prevent-breaking-changes-in-public-apis
  version: '1.0'
  provenance: original
---

# Design REST resource models

End state: a method and URI table where every state change has one obvious home, concurrent writers cannot silently overwrite each other, and the storage schema can change without changing the wire.

## Discover

- List the operations clients perform, not the tables. A resource usually spans several tables, and some tables should never surface.
- Read three existing endpoints for casing, id format, envelope and timestamp style. A new endpoint that is "more correct" but different costs clients more than it helps.
- Check what the gateway or CDN does to `ETag`, `PATCH` and unknown methods.

## Workflow

1. **Name resources by identity.** Nest only for creation and listing within a parent (`/orders/{id}/refunds`). Address the item itself at the top level (`/refunds/{id}`), otherwise moving it to another parent changes its identity.
2. **Turn verbs into records when the action has its own data or lifecycle.** A refund has an amount, a status and an actor, so it is `POST /orders/{id}/refunds`. A pure transition with no data can stay `POST /orders/{id}/cancel`. Reserve `DELETE` for removal, not for a cancelled order that must remain readable.
3. **Fix the PATCH media type.** With `application/merge-patch+json` (RFC 7396) `null` means "remove", so a field whose legal value is null cannot be expressed, and arrays are replaced whole. Use JSON Patch (RFC 6902) if clients must edit array elements.
4. **Add optimistic concurrency** to anything two people can edit: return `ETag`, require `If-Match`, answer 412 on mismatch and 428 when the header is absent.
5. **Encode for JavaScript clients**: 64-bit ids as strings, money as minor units plus currency, timestamps as RFC 3339 with an offset.
6. **Long work** returns 202 with a URI for an operation resource that has its own status, result link and expiry.
7. **Complex searches** that overflow a URL can use `QUERY` (RFC 10008, safe and idempotent with a body) once every proxy in the path passes it. Until then use `POST /searches` and document that it has no side effects.

## Decisions

| Question | Choose |
|---|---|
| Client picks the identifier | `PUT /things/{id}`, naturally retry-safe |
| Server picks the identifier | `POST /things`, plus an idempotency key if duplicates hurt |
| Child has no meaning without its parent and is always loaded with it | Embed it, no URI |
| Child list is unbounded | Separate collection, never an embedded array |

## Pitfalls

- **Every conditional write returns 412.** `If-Match` uses strong comparison, and nginx turns a strong `ETag` into `W/"..."` when it gzips the response. Compare on a version you control, or exempt those routes from on-the-fly compression.
- **Read-modify-write through a tolerant client.** A client that PUTs back an object it parsed with an old model erases fields added since. Offer PATCH, or reject a PUT that omits known fields.
- **Booleans for lifecycle.** `is_paid`, `is_shipped` and `is_cancelled` permit eight combinations, most of them nonsense. Expose one `status` and document that clients must tolerate new values.
- **Sequential ids** leak volume and invite enumeration. Opaque ids slow guessing but do not replace the ownership check.

## Verify

- Two clients read the same version and both write. The second gets 412, through the real gateway with `Accept-Encoding: gzip`.
- Replay each GET, PUT and DELETE twice. State after the second equals state after the first.
- Rename a database column in a branch. No schema in the OpenAPI document changes.
- A reader who has only the URI table can say where to cancel, refund and list, without asking.

## References

- [RFC 9110: HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 7396: JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html)
- [RFC 10008: the HTTP QUERY method](https://www.rfc-editor.org/rfc/rfc10008.html)
- [Google AIP-121: resource-oriented design](https://google.aip.dev/121)
