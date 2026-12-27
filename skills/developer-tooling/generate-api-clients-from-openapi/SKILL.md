---
name: generate-api-clients-from-openapi
description: Generate typed API clients from an OpenAPI document reproducibly, choosing the generator, fixing the spec and gating drift in CI. Use when generated names look like InlineObject3 or apiV1UsersGet2, when a generator upgrade rewrites thousands of lines, when nullable fields are typed wrong, or when frontend types drift from the backend.
license: MIT
metadata:
  subcategory: sdk
  technologies: openapi, typescript, python, go, java
  stage: implement
  level: mid
  environment: any
  tools: openapi-generator, openapi-typescript, hey-api, oasdiff, redocly
  outputs: pinned generation script, linted spec, CI drift check
  related: design-multi-language-sdks, build-resilient-api-client, build-code-generators, prevent-breaking-changes-in-public-apis
  version: '1.0'
  provenance: original
---

# Generate API clients from OpenAPI

End state: anyone can regenerate the client with one command and get byte-identical output, and a spec change that breaks callers fails a pull request instead of production.

## Discover

- `openapi:` version in the document. 3.0 writes `nullable: true`; 3.1 uses `type: [string, "null"]`. A 3.0-only tool reading a 3.1 file drops nullability without an error.
- Whether every operation has an `operationId`. It becomes the method name, so renaming one is a breaking change for the generated client.
- Whether the document is produced from server code or maintained by hand, because that decides where fixes go.

## Decisions

| Want | Generator |
|---|---|
| TypeScript types with your own fetch layer | `openapi-typescript` (types only, no runtime code). Its peer range is TypeScript 5, so check before moving to 6 or 7 |
| TypeScript SDK with validators or query hooks | `@hey-api/openapi-ts`, still 0.x: pin the exact version, as its own docs ask |
| Go | `oapi-codegen` |
| Many languages from one tool | OpenAPI Generator. It lists 3.1 support as beta; quality varies by template, so read one generated file before committing |

## Workflow

1. **Vendor the spec into the repository.** Generating from a live URL makes builds change without a commit.
2. **Lint and bundle** external `$ref`s into one file. Require unique `operationId`s, named `components.schemas` and a declared error schema. Anonymous nested objects are where numbered type names come from, and the number shifts when an endpoint is added.
3. **Patch, do not edit.** For a vendor spec you cannot change, keep corrections in an OpenAPI Overlay document applied at generation time. Hand edits vanish with the next download.
4. **Pin the generator**, not only the wrapper. `@openapitools/openapi-generator-cli` is an npm launcher for a separate JAR whose version lives in `openapitools.json`; commit that file.
5. **Generate into a dedicated directory** that is emptied first, so removed operations do not leave orphan files, and format with the repository's formatter as the last step.
6. **Wrap it.** Application code imports a thin module you own that sets base URL, auth, timeouts and error mapping. Swapping generators then touches one directory.
7. **Gate in CI.** Regenerate and compare, including new files, which `git diff` alone does not show:

   ```bash
   ./scripts/generate-client.sh
   test -z "$(git status --porcelain -- src/generated)" || { git status --short -- src/generated; exit 1; }
   oasdiff breaking origin-main-spec.yaml api/spec.yaml --fail-on ERR
   ```

## Pitfalls

- **Generated types are claims, not checks.** A type-only client accepts any JSON at run time. Validate at the boundary for responses you do not control.
- **`format: date-time` rarely becomes a date object** in TypeScript generators; it is a `string` unless you enable a transformer.
- **`readOnly` properties leak into request types** in several generators, forcing callers to send an `id`. Split the create and read schemas if yours does.
- **`allOf` with `additionalProperties: false`** is unsatisfiable, because each branch rejects the other's fields. Use `unevaluatedProperties` in 3.1.
- **`oneOf` without `discriminator`** makes some generators try each variant and take the first that parses, which is wrong when shapes overlap.
- **Skipping spec validation to get past an error** usually yields code that fails to compile further away from the cause.

## Verify

- Generate twice on two operating systems and diff the directories.
- Compile the output in strict mode with no lint suppressions outside the generated folder.
- Call one list, one create, one error and one nullable-field endpoint against a real server and compare the typed result with the raw body.
- Delete an operation from a copy of the spec. The drift gate and the caller's type check should both fail.

## References

- [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1.html)
- [OpenAPI Overlay Specification](https://spec.openapis.org/overlay/v1.0.0.html)
- [OpenAPI Generator usage](https://openapi-generator.tech/docs/usage)
- [oasdiff breaking changes](https://github.com/oasdiff/oasdiff/blob/main/docs/BREAKING-CHANGES.md)
