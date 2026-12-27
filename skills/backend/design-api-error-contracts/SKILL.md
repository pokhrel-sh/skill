---
name: design-api-error-contracts
description: Define machine-readable HTTP errors with RFC 9457 problem details, stable type identifiers, field pointers and explicit retry signals. Use when clients parse error message strings, every service returns a different error shape, a gateway's HTML 502 breaks the JSON client, 200 responses carry failures, or stack traces leak. Not for in-process exceptions; see design-error-handling-strategy.
license: MIT
metadata:
  subcategory: apis
  technologies: http, rest, openapi
  stage: design
  level: mid
  environment: backend service
  tools: curl
  outputs: problem type catalogue, error middleware, contract tests
  related: design-rest-resource-models, validate-request-data-at-boundaries, design-error-handling-strategy, implement-retries-with-backoff-and-jitter, version-http-apis
  version: '1.0'
  provenance: original
---

# Design API error contracts

End state: a client can choose between fix, retry, re-authenticate and give up using only the status, the `type` and documented members, and support can find the request from what the user pastes.

## Workflow

1. **Inventory every producer of errors**, not only handlers: framework validation, auth middleware, body-size limits, router 404 and 405, gateway, load balancer, WAF. The last three usually answer in HTML.
2. **Adopt `application/problem+json`** (RFC 9457, which obsoletes RFC 7807).

   ```json
   {
     "type": "https://api.example.com/problems/insufficient-funds",
     "title": "Insufficient funds",
     "status": 409,
     "detail": "The transfer needs 30.00 EUR and the account holds 12.50 EUR.",
     "instance": "/problems/occurrences/01J9Z3",
     "balance": { "amount": 1250, "currency": "EUR" },
     "trace_id": "4bf92f3577b34da6"
   }
   ```

3. **Treat `type` as the identifier.** Clients compare the string, so renaming it, or moving the docs host it points at, is a breaking change. Use an absolute URI you control for the life of the API. An omitted `type` means `about:blank`: no semantics beyond the status code.
4. **Keep `title` constant per type** and put occurrence facts in `detail`. Any value a program needs goes in an extension member, because the RFC tells consumers not to parse `detail`.
5. **Report all field failures together** in an `errors` array with a JSON Pointer to each field. When unrelated problems occur at once, return the most urgent one instead of inventing a composite type.
6. **State retryability.** Use 503 or 429 with `Retry-After` when waiting helps. For a 409, say in the type's documentation whether to re-read and retry or stop.
7. **Send the headers HTTP demands**: 401 must include `WWW-Authenticate`, 405 must include `Allow`.
8. **Convert at the edge.** Configure the gateway's own 4xx and 5xx pages to emit the same media type, and have the client SDK branch on `Content-Type` before parsing.

## Decisions

- **400 or 422?** Use 400 when the bytes cannot be parsed and 422 when they parse but are unacceptable. If the API already uses 400 for both, stay consistent; the `type` carries the distinction.
- **403 or 404 for someone else's object?** 404 when existence is itself confidential, applied to every method, or a probe with DELETE tells what GET hid.
- **New type or existing one?** Add a type only if a client would act differently. Forty types with one handling path is noise.

## Pitfalls

- **Framework defaults win when your handler does not run.** A JSON syntax error or an oversized body is often rejected before the custom exception handler is reached.
- **`status` in the body disagreeing with the response line**: middleware rewrites one of them. Generate both from one value.
- **Leaking through `detail`**: database driver messages contain table names, constraint names and sometimes values. Map known constraint violations explicitly, and send a generic text plus trace id for the rest.
- **200 with `"success": false`** defeats retries, caches, metrics and alerting at every layer.
- **Localised `title` used for branching** in a client breaks when `Accept-Language` changes.

## Verify

- Fire a malformed body, wrong content type, unknown path, wrong method, expired token, oversized body and a killed upstream. All seven return the same media type with a known `type`.
- A test enumerates the types emitted in code and fails if one is missing from the documentation.
- Cause a unique-constraint violation and grep the response for the constraint name. It is absent, while the log entry under the returned `trace_id` has it.
- Search client repositories for comparisons against message text. None remain.

## References

- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 9110, section 15: status codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15)
- [RFC 6901: JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901.html)
