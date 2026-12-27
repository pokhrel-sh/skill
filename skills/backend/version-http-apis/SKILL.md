---
name: version-http-apis
description: Decide when an HTTP API needs a new version, carry old versions cheaply, and retire them with Deprecation and Sunset headers plus brownouts. Use when a breaking response change is unavoidable, choosing between URL, header and date-pinned versions, maintaining copied v1 and v2 controllers, or shutting down an endpoint customers still call. Not for the initial resource shape; see design-rest-resource-models.
license: MIT
metadata:
  subcategory: apis
  technologies: http, rest, openapi
  stage: maintain
  level: senior
  environment: backend service
  tools: curl, openapi diff
  outputs: versioning policy, compatibility layer, retirement timeline
  related: design-rest-resource-models, prevent-breaking-changes-in-public-apis, write-consumer-driven-contract-tests, design-api-gateway-layer, design-graphql-schema-evolution
  version: '1.0'
  provenance: original
---

# Version HTTP APIs

End state: breaking changes are rare and deliberate, old versions are a thin translation over one implementation, and each retirement date is backed by per-client traffic data.

## First ask whether it is breaking

Teams under-count these. All of the following break someone:

- tightening validation or lowering a maximum,
- a new enum value in a response, unless clients were told to expect it,
- changing the default sort, default page size or null-versus-absent,
- a different status or error `code` for the same mistake,
- making a synchronous effect asynchronous.

Adding an optional request field, a response field or an endpoint is additive only if you documented that clients must ignore unknown fields.

## Workflow

1. **Instrument before versioning.** Log version, client or API-key id and endpoint for each call. Without that you cannot retire anything.
2. **Try expansion first**: add the new field beside the old, fill both, deprecate the old. Most "v2" requests end here.
3. **Pick one selector.**

   | Selector | Choose when | Cost |
   |---|---|---|
   | Path `/v2/` | Few, large revisions; many unsophisticated clients | Splits URIs, so stored links and webhooks need mapping |
   | Date header, pinned per account | Frequent small breaks and a long client tail | You must own a transformation chain |
   | Media type parameter | Hypermedia clients that already negotiate | Poor tooling support |

4. **Keep one core.** Handlers speak the newest shape. Each older version is an ordered request-up and response-down transform, deletable as a unit. Copied controllers drift, and security fixes land in only one of them.
5. **Announce in-band** with both headers. Note the different formats:

   ```http
   Deprecation: @1767225600
   Sunset: Wed, 01 Jul 2026 00:00:00 GMT
   Link: <https://api.example.com/docs/migrate-v2>; rel="deprecation"
   ```

   `Deprecation` (RFC 9745) is a structured-field date in Unix seconds. `Sunset` (RFC 8594) is an HTTP-date and must not be earlier.
6. **Brown out before switching off.** Return 410 with the migration link for 10 minutes, then an hour, then a day, at announced times. Email reaches the contract owner; a brownout reaches the engineer.
7. **Leave 410 with a problem body** in place after removal. A 404 looks like a typo.

## Pitfalls

- **A shared cache mixes versions** when the version travels in a header. Send `Vary` with that header name, and check that the CDN honours it: some ignore `Vary` values other than `Accept-Encoding`.
- **Unversioned requests following "latest"** means every release breaks callers who sent nothing. Pin them to the version current when their key was created.
- **Webhooks are part of the version.** Outgoing payloads need a pinned version per subscription, or upgrading the API breaks receivers.
- **Versioning individual endpoints independently** gives clients a matrix nobody has tested.
- **Contractual notice periods** override your timeline. Check enterprise agreements before publishing a date.

## Verify

- Recorded requests for each supported version replay against the current build and match stored responses after masking ids and times.
- An OpenAPI diff in CI fails on a removed field and passes on an added optional one.
- `curl -sD - -o /dev/null "$OLD_ENDPOINT"` shows both headers, with `Sunset` later than `Deprecation`.
- The retirement dashboard lists remaining callers by name and is empty before removal.

## References

- [RFC 9745: the Deprecation header field](https://www.rfc-editor.org/rfc/rfc9745.html)
- [RFC 8594: the Sunset header field](https://www.rfc-editor.org/rfc/rfc8594.html)
- [Google AIP-180: backwards compatibility](https://google.aip.dev/180)
- [Stripe: API versioning](https://docs.stripe.com/api/versioning)
