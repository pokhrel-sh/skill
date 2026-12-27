---
name: design-typescript-discriminated-unions
description: Model states, messages and results as TypeScript discriminated unions so that illegal combinations do not compile and new cases force updates everywhere. Use when types carry many optional fields or boolean flags, narrowing fails with "Property does not exist on type", Omit or destructuring breaks a union, or a new variant silently falls through a switch. Not for generic library types.
license: MIT
metadata:
  subcategory: javascript
  technologies: typescript
  stage: design
  level: mid
  environment: any
  tools: tsc
  outputs: union types, exhaustive handlers, boundary parser
  related: enable-typescript-strict-mode-incrementally, validate-request-data-at-boundaries, speed-up-typescript-type-checking
  version: '1.0'
  provenance: original
---

# Design TypeScript discriminated unions

End state: each variant carries exactly its own data, handlers are checked for completeness by the compiler, and unknown wire values are handled deliberately.

## Workflow

1. **List the real states, then name them.** Four booleans describe sixteen states, of which perhaps five exist. Write one member per real state and put only the fields valid there.

   ```ts
   type Upload =
     | { status: 'idle' }
     | { status: 'sending'; sentBytes: number; totalBytes: number }
     | { status: 'failed'; reason: 'network' | 'rejected'; retryable: boolean }
     | { status: 'done'; url: string };
   ```

2. **Pick a discriminant the compiler can use.** It must be a property with a literal type (string, number, boolean, `null` or `undefined`) in every member. One member typed `status: string` destroys narrowing for the whole union, because it also matches every literal.
3. **Close the switch with `satisfies never`.** Unlike a returned `never` variable it needs no helper, and the error message names the unhandled member.

   ```ts
   function label(u: Upload): string {
     switch (u.status) {
       case 'idle': return 'Choose a file';
       case 'sending': return `${Math.round((100 * u.sentBytes) / u.totalBytes)}%`;
       case 'failed': return u.retryable ? 'Retry' : 'Failed';
       case 'done': return u.url;
       default:
         throw new Error(`Unhandled ${JSON.stringify(u satisfies never)}`);
     }
   }
   ```

4. **Parse at the edge.** A union describes trusted values only. Data from the network can carry a variant your build has never heard of, and there the exhaustive `default` is unreachable to the compiler but not to production. Map unknown tags to an explicit `{ status: 'unknown'; raw: unknown }` member in the parser.
5. **Derive, do not repeat**: `Extract<Upload, { status: 'failed' }>` for one member and `Upload['status']` for the tags.

## Decisions

- **Exhaustive map or switch**: `Record<Upload['status'], Handler>` is shorter when handlers ignore the payload. Use a switch when they need the narrowed fields.
- **Tag naming**: use one property name (`kind`, `type`) across the codebase, unless a wire format dictates another.
- **Result types**: `{ ok: true; value } | { ok: false; error }` suits expected failures that a caller must handle. Keep exceptions for bugs.
- **Published unions**: adding a member is a breaking change for consumers with exhaustive switches. If you will extend it, say so and tell them to keep a fallback branch.

## Pitfalls

- **`Omit` and `Pick` flatten unions.** They keep only the keys common to all members, so narrowing the result gives "Property does not exist". Use a distributive version:

  ```ts
  type DistributiveOmit<T, K extends PropertyKey> = T extends unknown ? Omit<T, K> : never;
  ```

- **Rest destructuring loses the link.** `const { ok, ...rest } = r; if (ok) rest.value` fails, while destructuring named properties from a `const` works. Narrow the whole object first, then destructure.
- **Narrowing ends at a callback.** Inside a closure, a `let` or a reassigned parameter widens again. Copy it to a `const` before the callback.
- **Excess property checks skip untagged unions.** `{ a: 1, b: 'z' }` is accepted by `{ a: number } | { b: string }`, but rejected once both members have a literal tag. This alone justifies the tag.
- **Spreading across a transition.** `{ ...state, status: 'done', url }` compiles and carries stale `reason` fields along. Build the new member from scratch.
- **Optional `never` fields** (`error?: never`) are a workaround for types you do not control. In your own types they signal a missing tag.

## Verify

- Add a dummy member. `tsc --noEmit` must fail in every handler, and each place that stays silent has a `default` that swallows cases.
- Search for non-null assertions and `as` near the union. Each one marks a field that belongs to another member.
- Feed the parser an unknown tag and a missing tag in a test, and assert the fallback.

## References

- [Handbook: discriminated unions](https://www.typescriptlang.org/docs/handbook/2/narrowing.html#discriminated-unions)
- [The satisfies operator](https://www.typescriptlang.org/docs/handbook/release-notes/typescript-4-9.html#the-satisfies-operator)
- [Distributive conditional types](https://www.typescriptlang.org/docs/handbook/2/conditional-types.html#distributive-conditional-types)
