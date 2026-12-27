---
name: choose-react-state-management
description: Place each piece of React state in the right home (local, URL, server cache, form, context or external store) and pick a library only for what is left. Use when debating Redux versus Zustand versus Context, when API data is copied into a global store, when prop drilling hurts, or when "The result of getSnapshot should be cached" or a selector loop appears.
license: MIT
metadata:
  subcategory: react
  technologies: react, redux-toolkit, zustand, jotai
  stage: design
  level: mid
  environment: browser
  tools: react devtools, redux devtools
  outputs: state inventory, decision record, migrated slice
  related: manage-server-state-with-query-caches, sync-url-state-with-ui, architect-complex-form-state, eliminate-unnecessary-react-renders, choose-browser-storage
  version: '1.0'
  provenance: original
---

# Choose React state management

End state: a written inventory where each value has one owner, and any global store holds only client-owned state that several distant components share.

## Discover

List every existing `useState`, context and store field, then tag it with who owns the truth: the server, the address bar, a form in progress, or the browser session. In most codebases the largest group is server data, and moving it out shrinks the "state management" question to a handful of fields.

## Decisions

| State | Home | Move on when |
|---|---|---|
| Used by one subtree | `useState` or `useReducer` at the lowest common parent | Two distant subtrees need it |
| Filters, tabs, selected id, page | URL parameters | It is private or changes per keystroke |
| Anything fetched | Query cache or framework loader | Never duplicate it into a store |
| Draft input | Form library or uncontrolled inputs | Another page must read the draft |
| Theme, locale, current user, injected services | Context | It updates many times per second |
| Shared, client-owned, frequently updated | External store with selectors | |

For that last row:

- **Zustand**: few stores, little ceremony, team is comfortable without enforced structure.
- **Redux Toolkit**: many contributors, need for an action log, time travel, or middleware-driven workflows. It is already installed? Keep it; migration rarely pays.
- **Jotai**: many small interdependent atoms, such as a canvas or spreadsheet.
- **State machine** when the bug reports are about impossible combinations, not about sharing; see `model-state-machines-explicitly`.

## Workflow

1. Convert server-owned fields first, one endpoint at a time, deleting the matching reducer and loading flags.
2. Derive rather than store: totals, filtered lists and `isValid` are expressions or selectors.
3. For a store, export hooks per slice (`useCartCount()`), never the raw store, so the library stays replaceable.
4. Select the narrowest value. In Zustand v5 a selector that builds a new array or object each call loops with "Maximum update depth exceeded"; wrap it in `useShallow`.
5. On the server, create the store per request inside a provider component. Put nothing user-specific at module scope.

## Pitfalls

- **Context is dependency injection, not a store.** It has no selectors, so every consumer renders on any change of `value`.
- **Module-level stores leak between users under SSR**, because one Node process serves many requests. It passes every single-user test.
- **External store updates are always synchronous.** Values read through `useSyncExternalStore` cannot be deferred by `startTransition`, so an update that suspends shows the fallback even inside a transition. State that must stay non-blocking belongs in `useState`.
- **Persist middleware hydrates after the first client render**, producing a flash or a mismatch. Gate on its hydration flag.
- **Two owners drift.** Copying query data into `useState` for editing is fine only when keyed by entity id and explicitly reset.

## Verify

- Change one hot field with the Profiler recording: only its selector's consumers commit.
- Reload, open the link in a second browser, and press Back. Whatever should survive each of those does.
- Issue two concurrent SSR requests with different sessions and diff the HTML for cross-user values.
- Kill the API and use the page. Client-owned state still works, which proves the separation.

## References

- [React: Managing State](https://react.dev/learn/managing-state)
- [useSyncExternalStore caveats](https://react.dev/reference/react/useSyncExternalStore#caveats)
- [Zustand: migrating to v5](https://zustand.docs.pmnd.rs/reference/migrations/migrating-to-v5)
- [Redux: when should I use Redux](https://redux.js.org/faq/general#when-should-i-use-redux)
