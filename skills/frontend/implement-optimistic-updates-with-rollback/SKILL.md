---
name: implement-optimistic-updates-with-rollback
description: Show the result of a write immediately and recover correctly when it fails, overlaps with another write or returns something different. Use when a like button flickers back and forth, a rolled-back item erases a newer edit, rapid toggles end in the wrong state, new list items duplicate, or useOptimistic reverts too early.
license: MIT
metadata:
  subcategory: data
  technologies: tanstack-query, react
  stage: implement
  level: senior
  environment: browser
  tools: browser network panel, msw, playwright
  outputs: optimistic mutations, failure tests
  related: manage-server-state-with-query-caches, implement-idempotency-keys, build-offline-pwa-with-service-workers, secure-nextjs-server-actions
  version: '1.0'
  provenance: original
---

# Implement optimistic updates with rollback

End state: feedback appears in the same frame, the final screen equals the server's state after any mix of successes and failures, and users are told when their change was not kept.

## Decisions

| Case | Approach |
|---|---|
| Change shown in one place | Render the mutation's `variables` while pending; no cache writes, no rollback code |
| Same record visible in several views | Write to the cache with a snapshot |
| Form through a React action | `useOptimistic`, which reverts by itself when the action ends |
| Payment, permission, destructive or commonly rejected operations | Do not be optimistic; show progress |
| Server computes the result (totals, ranking) | Optimistic for the entered field only, refetch the rest |

## Workflow

1. **Cancel in-flight reads first**, or an older response lands after your write and undoes it visually.

   ```ts
   useMutation({
     mutationKey: ['todo'],
     mutationFn: saveTodo,
     scope: { id: `todo-${id}` },
     onMutate: async (next, { client }) => {
       await client.cancelQueries({ queryKey: ['todo', id] });
       const previous = client.getQueryData<Todo>(['todo', id]);
       client.setQueryData<Todo>(['todo', id], t => t && { ...t, ...next });
       return { previous };
     },
     onError: (_e, _v, result, { client }) =>
       client.setQueryData(['todo', id], result?.previous),
     onSettled: (_d, _e, _v, _r, { client }) => {
       if (client.isMutating({ mutationKey: ['todo'] }) === 1)
         return client.invalidateQueries({ queryKey: ['todo', id] });
     },
   });
   ```

   The callback signatures with a `client` argument need a recent v5; check `npm ls @tanstack/react-query`.
2. **Serialise writes to one entity** with `scope`, so two edits reach the server in order.
3. **Refetch only after the last overlapping mutation.** The `isMutating() === 1` guard prevents the first response from flashing over the second edit.
4. **Send intent, not a toggle.** `liked: true` is safe to retry; `toggleLike` is not. Add an idempotency key to creations.
5. **For new items use a client-generated id** that the server accepts. If the server assigns ids, keep a separate stable `key` so the row does not remount when the real id arrives.
6. **On failure restore, explain and offer retry**, keeping what the user typed.

## Pitfalls

- **Snapshots are whole values.** Rolling back edit A restores the state before A and wipes edit B made since. Serialise, or roll back by applying an inverse patch.
- **`useOptimistic` outside an action or transition** shows for one render and reverts, with a console warning.
- **Optimism holds until the action finishes, not until data arrives.** Await the revalidation inside the action or the old value flashes between them.
- **Filtered lists**: an item marked complete should leave the "open" list as well. Update every affected key or accept refetching.
- **Timeouts are ambiguous.** The write may have succeeded, so refetch before declaring failure.
- **Announcing success too early.** Screen reader messages and "Saved" toasts wait for the server's answer.

## Verify

- Mock a 2-second delay with failure on every second request, then click five times quickly. The final display matches `GET` on the record.
- Delay the *read* so it returns during a pending write: the optimistic value stays.
- Edit field A (will fail) and field B (will succeed) together. After settling, B is kept and A is restored with a message.
- Drop the connection after sending. Following reconnection the UI shows whichever result the server recorded.
- Watch the row element in DevTools while a created item is confirmed; it is not replaced and focus is retained.

## References

- [TanStack Query: optimistic updates](https://tanstack.com/query/latest/docs/framework/react/guides/optimistic-updates)
- [TanStack Query: mutation scopes](https://tanstack.com/query/latest/docs/framework/react/guides/mutations#mutation-scopes)
- [useOptimistic](https://react.dev/reference/react/useOptimistic)
