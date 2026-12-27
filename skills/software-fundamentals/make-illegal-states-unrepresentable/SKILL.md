---
name: make-illegal-states-unrepresentable
description: Reshape data types and schemas so invalid combinations cannot be constructed, using sum types, parsed wrappers, non-empty collections and database constraints. Use when code is full of defensive null checks, optional fields are only valid together, a comment says "should never happen", or raw strings and ids get swapped. Not for lifecycle transitions over time; see model-state-machines-explicitly.
license: MIT
metadata:
  subcategory: design
  technologies: typescript, rust, kotlin, java, python, sql
  stage: design
  level: mid
  environment: any
  tools: type checker
  outputs: redesigned types, boundary parser, matching database constraints
  related: model-state-machines-explicitly, design-typescript-discriminated-unions, validate-request-data-at-boundaries, design-error-handling-strategy
  version: '1.0'
  provenance: original
---

# Make illegal states unrepresentable

End state: invalid combinations fail to compile or fail once at the boundary, and inner code has no defensive checks left to forget.

## Workflow

1. **Count states.** A record with three booleans and two nullable fields has 32 shapes. List the ones that are legal; if there are four, the type should have four cases.
2. **Replace correlated optionals with a sum type**, each case carrying only its own data:

   ```typescript
   type Payment =
     | { kind: "pending" }
     | { kind: "captured"; capturedAt: Date; receiptId: string }
     | { kind: "failed"; reason: FailureCode; retryable: boolean };
   ```

3. **Parse, do not validate.** A function returning `boolean` throws its knowledge away. Return a new type (`EmailAddress`, `NonEmptyList`) whose only constructor is the parser, and accept that type everywhere inside.
4. **Force exhaustive handling** so a new case breaks the build instead of falling through: `assertNever` in TypeScript, `match` in Rust, sealed types with pattern `switch` in Java 21, `typing.assert_never` in Python 3.11 with a type checker in CI.
5. **Mirror it in the database**, because scripts and other services skip your types:

   ```sql
   ALTER TABLE payments ADD CONSTRAINT captured_has_receipt CHECK (
     (status = 'captured') = (receipt_id IS NOT NULL AND captured_at IS NOT NULL)
   ) NOT VALID;
   ALTER TABLE payments VALIDATE CONSTRAINT captured_has_receipt;
   ```

   In PostgreSQL `NOT VALID` checks new writes at once; validating later scans under a lighter lock.
6. **Delete the checks that became impossible.** If one still seems needed, the type is not finished.

## Decisions

- Two ids of the same primitive type are passed together anywhere: give them distinct types. This finds real bugs at small cost.
- The rule relates values (`start` before `end`): private constructor plus factory; most type systems cannot express it.
- The rule needs other data (unique, exists): it is not a type property. Enforce it in the database and return a domain error.
- The type crosses a published API: remain tolerant at the edge. Keep an `unknown` case with the raw value, or a new enum value from the server crashes old clients.

## Pitfalls

- **TypeScript types vanish at runtime.** `JSON.parse(x) as Payment` asserts nothing. The boundary needs a runtime parser from which the type is derived.
- **SQL `CHECK` passes on NULL.** `CHECK (amount > 0)` accepts a null amount, so pair it with `NOT NULL`.
- **`default:` branches disable exhaustiveness.** The compiler stays silent when the fifth case arrives.
- **Kotlin and Java records**: `copy()` and reflection-based deserialisers may bypass factory validation. Put checks in `init` or the compact constructor, and test decoding of a bad payload.
- **Old rows.** Strict types meet legacy data in production, not in tests. Count violations with a query before tightening the reader.
- **Type-level cleverness.** If the error message from a misuse is unreadable to colleagues, use a runtime constructor.

## Verify

- Write a snippet for each illegal state and confirm that it does not compile (`// @ts-expect-error`, or a `trybuild` case in Rust).
- Add a dummy case to the sum type; the build must fail at every place needing a decision. Then remove it.
- Fuzz the parser with mutated payloads: it returns an error or a valid value and never throws deeper inside.
- `SELECT count(*)` of rows violating the new constraint returns zero before validation.

## References

- [Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/)
- [TypeScript narrowing and exhaustiveness](https://www.typescriptlang.org/docs/handbook/2/narrowing.html)
- [PostgreSQL constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)
