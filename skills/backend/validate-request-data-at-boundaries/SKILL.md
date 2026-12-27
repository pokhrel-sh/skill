---
name: validate-request-data-at-boundaries
description: Parse untrusted request data into typed values once at the edge, rejecting unknown fields, unsafe numbers, oversized input and coercion surprises. Use when bad payloads cause 500s deep in the code, clients can set role or price through extra fields, large ids arrive rounded, or a null byte crashes PostgreSQL inserts. Not for output escaping or query building; see prevent-sql-and-command-injection.
license: MIT
metadata:
  subcategory: apis
  technologies: json-schema, pydantic, zod, http
  stage: implement
  level: mid
  environment: backend service
  tools: schema validator, fuzzer
  outputs: request schemas, limits, rejection tests
  related: design-api-error-contracts, prevent-sql-and-command-injection, make-illegal-states-unrepresentable, fuzz-test-parsers-and-apis, secure-file-uploads
  version: '1.0'
  provenance: original
---

# Validate request data at boundaries

End state: handlers receive a typed value that cannot represent bad input, every rejection is a 4xx naming the field, and no request reaches business code before size and shape limits apply.

## Workflow

1. **List every boundary**: body, query, path, headers, cookies, webhook payloads, queue messages, and responses from third parties. Teams validate the first and trust the rest.
2. **Limit before parsing**: body bytes at the proxy and in the framework, then nesting depth, array length and string length in the schema. A length rule that runs after a 200 MB parse protects nothing.
3. **Declare one input type per operation.** Do not bind onto the ORM entity. `UpdateProfileInput` has no `role` field, so mass assignment is impossible instead of filtered.
4. **Settle unknown keys deliberately.** Defaults differ, and the quiet ones hide client typos.

   | Library | Unknown key by default | To reject |
   |---|---|---|
   | Pydantic v2 | Ignored | `extra="forbid"` |
   | Zod object | Stripped | `z.strictObject` in v4, `.strict()` in v3 |
   | JSON Schema | Allowed | `additionalProperties: false`, or `unevaluatedProperties` with `allOf` |

   Reject on writes. For events and third-party responses, tolerate, or a producer's new field takes you down.

5. **Disable coercion for JSON bodies**, keep it for query strings, which are always text.

   ```python
   from pydantic import BaseModel, ConfigDict, Field

   class CreateTransfer(BaseModel):
       model_config = ConfigDict(extra="forbid", strict=True)
       to_account: str = Field(pattern=r"^acc_[a-z0-9]{16}$")
       amount_minor: int = Field(gt=0, le=10_000_000)
       note: str | None = Field(default=None, max_length=280)
   ```

6. **Split shape from state.** The schema checks form. Existence, ownership and balance belong in the transaction that acts on them, since a pre-check can be stale by commit time.
7. **Pass the parsed object onward**, never the original request. Otherwise a later layer reads the unvalidated copy.

## Pitfalls

- **JSON numbers above 2^53** lose precision in JavaScript with no error: `9007199254740993` becomes `...992`. Take large ids as strings.
- **Duplicate keys.** `{"role":"user","role":"admin"}` is resolved differently by different parsers, so a gateway can approve what the service then reads otherwise. Reject duplicates where two components parse the same body.
- **`format` does nothing** in JSON Schema 2020-12 unless the validator enables assertion; it is an annotation by default. Test that `"format": "email"` actually rejects something.
- **`\u0000` in a string** is valid JSON but PostgreSQL `text` cannot store it, so it surfaces as a 500 from the driver. Reject control characters at the edge.
- **Pydantic v2 `Optional[int]` without a default is still required**: it permits null, not absence.
- **Catastrophic backtracking**: an unanchored or nested-quantifier pattern on attacker-controlled text stalls an event loop. Bound length first and prefer an RE2-class engine.
- **Collecting every error on huge arrays** (Ajv `allErrors: true`) turns rejection into the expensive path.

## Verify

- For each write endpoint, send an extra `is_admin` key. The response is a 4xx, or the stored row is unchanged.
- Fuzz with Schemathesis or an equivalent from the OpenAPI file. No 5xx appears.
- Send a body one byte over the limit with chunked encoding and no `Content-Length`. It is refused without memory growth.
- Post an id above 2^53, a null byte and a 1,000-level nested array. Each gives a 4xx that names a field or limit.

## References

- [JSON Schema: format annotation and assertion](https://json-schema.org/understanding-json-schema/reference/type#format)
- [Pydantic strict mode](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/)
- [RFC 8259, section 4: JSON object names](https://www.rfc-editor.org/rfc/rfc8259.html#section-4)
- [OWASP mass assignment cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html)
