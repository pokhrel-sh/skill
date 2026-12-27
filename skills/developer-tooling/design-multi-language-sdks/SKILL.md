---
name: design-multi-language-sdks
description: Design one product's client SDKs across several languages so behaviour is identical while each surface feels native. Use when planning Python, TypeScript, Go or Java SDKs for an API, when SDKs disagree on retries or errors, or when a new enum value on the server crashed older clients. Not for choosing or running a generator; see generate-api-clients-from-openapi.
license: MIT
metadata:
  subcategory: sdk
  technologies: python, typescript, go, java
  stage: design
  level: staff
  environment: any
  tools: api description, mock server
  outputs: cross-language SDK specification, conformance suite, support policy
  related: generate-api-clients-from-openapi, build-resilient-api-client, design-stable-library-apis, publish-packages-to-npm-and-pypi, implement-cursor-pagination
  version: '1.0'
  provenance: original
---

# Design multi-language SDKs

End state: a written behavioural spec, a conformance suite every SDK runs, and per-language surfaces that a native developer would not recognise as generated.

## Workflow

1. **Split the SDK in three layers.** Generated models and operations; a small hand-written runtime per language (auth, retries, timeouts, pagination, errors, telemetry); hand-written conveniences for the few flows most users need. Generated files are never edited.
2. **Specify behaviour, not signatures.** Write down once: total and per-attempt timeout, which statuses retry, the backoff formula, whether the SDK creates an idempotency key, credential lookup order, log redaction, and what an unknown field, enum value or union variant does.
3. **Map the idioms** using the table, and let names follow each language's convention.
4. **Expose the escape hatches** in every SDK from the first release: custom HTTP client, per-request options, raw response with headers, and a way to call an endpoint the SDK does not know yet. Without them, users fork when you lag the API.
5. **Turn the spec into fixtures.** Each case is a JSON file: call, scripted server responses, expected requests on the wire, expected result or error category. Every language runs the same files against the same mock server.
6. **Release independently.** Give each package its own semver line. Forcing one version number across languages publishes major bumps with no changes.
7. **Publish a runtime support policy**, for example "until the runtime's upstream end of life", and state whether dropping one is a minor or a major release.

## Decisions

| Concept | Python | TypeScript | Go | Java |
|---|---|---|---|---|
| Async | Separate async client class | Promises only | `context.Context` first argument | Separate async client |
| Optional parameters | Keyword-only | Options object | Params struct | Builder |
| Pagination | Iterator and async iterator | `for await` | `iter.Seq2` or `Next()` | `Iterable` and `Stream` |
| Errors | Exception classes | `Error` subclasses | Typed value for `errors.As` | Unchecked exceptions |

## Pitfalls

- **Closed enums and unions break old clients.** A new server value throws inside deserialisation, so the user cannot even read the rest of the object. Decode unknown values to an open type that keeps the raw string, in all languages.
- **Absent, null and zero are three states.** A PATCH from Go with plain fields either cannot clear a value or clears everything. Choose a wrapper or pointer convention before the first release; changing it later touches every struct.
- **64-bit integers lose precision in JavaScript** above 2^53 - 1. IDs should be strings on the wire. If the API already ships numbers, the TypeScript SDK needs a decoder that does not go through plain `JSON.parse`.
- **Exceptions named after status codes** leak transport into user code. Offer a category (rate limited, not found, conflict) with status, request ID and body attached.
- **Constructors that do I/O**, such as fetching a token, make the SDK unusable in tests and slow in serverless cold starts.
- **A sync Python client wrapped around `asyncio.run`** fails inside notebooks and async frameworks, which already run a loop.

## Verify

- The conformance suite passes in every language on the lowest and highest supported runtime, and adding a case fails any SDK that has not implemented it.
- Replay a response with an extra field, a new enum value and a new union variant against the oldest supported SDK release, not just the current one.
- A native reviewer per language completes the quickstart from the README alone and lists what felt foreign.
- Server logs can break down traffic by SDK language and version from the `User-Agent`, which is what later tells you whether an old version can be retired.

## References

- [Azure SDK general design guidelines](https://azure.github.io/azure-sdk/general_introduction.html)
- [Stripe SDK versioning and support policy](https://docs.stripe.com/sdks/versioning)
- [Smithy 2.0 specification](https://smithy.io/2.0/index.html)
