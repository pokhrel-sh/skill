---
name: secure-nextjs-server-actions
description: Harden Next.js Server Actions as public POST endpoints with authentication, ownership checks, input validation, minimal return values, origin settings and patched versions. Use when reviewing "use server" files, when an action trusts an id from the client, when "Failed to find Server Action" or an origin mismatch appears behind a proxy, or before exposing admin mutations.
license: MIT
metadata:
  subcategory: nextjs
  technologies: nextjs, react, typescript
  stage: implement
  level: senior
  environment: next.js app router
  tools: browser network panel, curl, npm audit
  outputs: action inventory, guarded actions, abuse tests
  related: prevent-csrf, validate-request-data-at-boundaries, control-nextjs-caching-and-revalidation, implement-session-management, write-security-regression-tests
  version: '1.0'
  provenance: original
---

# Secure Next.js Server Actions

End state: every exported action authenticates, authorises against the specific record, validates its arguments and returns only display data, and a replayed request from another account is refused.

## Discover

- `grep -rn "use server" --include='*.ts' --include='*.tsx' .` A file-level directive exposes **every** exported async function in that file, including helpers.
- Compare the installed `next` version with the project's security advisories. December 2026 fixes landed in 16.5.2 and 15.5.31, including a platform credential disclosure through Server Action redirects. Code review cannot compensate for an unpatched framework.
- Note who terminates TLS and which `Host` and `X-Forwarded-Host` reach the app.

## Workflow

1. **Upgrade first**, then audit.
2. **Move logic into a `server-only` data layer** so the action file holds thin wrappers and helpers are not exported from it.
3. **Check identity inside the action.** The page's redirect and the proxy only decide what is rendered.
4. **Scope the lookup by owner** and take only the id and the change from the client:

   ```ts
   'use server';
   export async function renameProject(id: unknown, name: unknown) {
     const user = await requireUser();
     const input = Rename.parse({ id, name });
     const { count } = await db.project.updateMany({
       where: { id: input.id, ownerId: user.id },
       data: { name: input.name },
     });
     return count === 1 ? { ok: true } : { ok: false, code: 'NOT_FOUND' };
   }
   ```

5. **Return a small result object.** Return values are serialised to the browser, so a raw ORM row leaks its hidden columns.
6. **Rate limit** actions that send mail, spend money or compute heavily, keyed by account and IP.
7. **Configure the edge.** Behind a proxy with another hostname set `experimental.serverActions.allowedOrigins`; raise `bodySizeLimit` (1 MB default) only for the size you need, and send large files to object storage directly.
8. **On several self-hosted instances** set one `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY` (`openssl rand -base64 32`) at build time, stored as a secret.

## Pitfalls

- **TypeScript argument types are not validation.** A caller can send any serialisable shape, including objects where you expected a string, which is how query-operator injection starts.
- **`action.bind(null, value)` arguments are visible and editable.** Only variables closed over by an inline action are encrypted, and even those should not hold secrets.
- **The origin check skips requests with no `Origin` header.** It stops browsers, not scripts, so it is never authorisation.
- **"Failed to find Server Action" is usually version skew**: ids rotate between builds, at most every 14 days. Offer a reload; do not disable protections.
- **Actions are dispatched one at a time per client.** A slow action blocks the next, which users perceive as a dead button.
- **`redirect()` throws.** Inside `try/catch` it is swallowed, and code after it, including revalidation, never runs.

## Verify

- Submit the form, use "Copy as cURL" on the POST, and replay it with no cookies, with another user's cookies, and with another record's id. All three are refused and the database row is unchanged.
- Replay with `-H 'Origin: https://evil.example'`; the request is rejected before your code logs anything.
- Send an object, a 2 MB body and a missing field: controlled errors, no stack trace in the response.
- Then complete the flow normally in the browser with JavaScript on and off, confirming the form still works.

## References

- [Next.js data security guide](https://nextjs.org/docs/app/guides/data-security)
- [Server Actions guide](https://nextjs.org/docs/app/guides/server-actions)
- [serverActions configuration](https://nextjs.org/docs/app/api-reference/config/next-config-js/serverActions)
- [Next.js security advisories](https://github.com/vercel/next.js/security/advisories)
