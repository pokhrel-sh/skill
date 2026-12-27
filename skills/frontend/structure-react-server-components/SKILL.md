---
name: structure-react-server-components
description: Decide where the client boundary goes in a React Server Components app, keep secrets and heavy libraries off the client, and avoid server waterfalls. Use when "use client" has spread to every file, a build says a hook needs a client component, "Functions cannot be passed directly to Client Components" appears, or server code ends up in the browser bundle. Not for mutations; see secure-nextjs-server-actions.
license: MIT
metadata:
  subcategory: react
  technologies: react, react-server-components, nextjs
  stage: design
  level: senior
  environment: react framework with rsc support
  tools: bundle analyzer, browser network panel
  outputs: component boundary map, server-only data modules, payload measurements
  related: control-nextjs-caching-and-revalidation, secure-nextjs-server-actions, handle-react-suspense-and-error-boundaries, shrink-javascript-bundles, stream-server-rendered-html
  version: '1.0'
  provenance: original
---

# Structure React Server Components

End state: interactive leaves are client components, data access lives in modules that cannot be bundled for the browser, and only the fields the UI needs cross the boundary.

## Discover

- `grep -rl "use client" src app` and note the topmost file on each import path. Anything imported below it is already client code, so the directive repeated further down is noise.
- View source on a heavy page and look at the inline Flight data. Props sent to client components appear there in addition to the HTML.
- Confirm the framework supports RSC. A plain Vite SPA does not, and adding the directive there does nothing.

## Workflow

1. **Treat `"use client"` as an entry point on the module graph, not a per-component label.** Put it on the smallest interactive file and import that from the server side.
2. **Pass server output through client components as `children` or slot props.** Importing a server component from a client file converts it to client code; passing it as an element does not.

   ```tsx
   // page.tsx (server)
   export default async function Page() {
     const doc = await getDoc();
     return <Tabs panels={{ body: <Markdown source={doc.body} /> }} />;
   }
   ```

   `Tabs` is a client component, yet the Markdown parser never ships.
3. **Wrap context providers in one client file** that takes `children`, mounted as deep as its consumers allow.
4. **Put `import 'server-only'` in every data module.** A stray client import then fails the build rather than leaking.
5. **Return narrow objects from the data layer.** Passing a whole ORM row to a client component publishes every column in the page source.
6. **Start requests in parallel.** Sequential `await`s in one component, or nested async components each awaiting, are waterfalls. Kick off promises first, then `await Promise.all`, or give siblings separate Suspense boundaries.
7. **Stream slow data into a client component** by passing the unresolved promise as a prop and reading it with `use(promise)`.
8. **Deduplicate per request** with `cache()` from React around loaders used by several components.

## Pitfalls

- **Client components also run on the server** for the initial HTML. `window` at module scope still crashes there.
- **There is no `"use server"` for server components.** That directive turns exports into publicly callable endpoints.
- **Serialisable is broader than JSON but still limited**: `Date`, `Map`, `Set`, typed arrays, promises and JSX pass; class instances and ordinary functions do not.
- **Barrel files defeat the split.** One `index.ts` re-exporting client and server modules drags both ways; import from the concrete file.
- **`cache()` is not a data cache.** It lasts one request and is isolated inside `use cache` scopes in Next.js.
- **Changing client state never re-runs a server component.** If a filter must re-query, change the URL or call the router's refresh.
- **Third-party components using hooks without the directive** need a one-line client re-export of your own.

## Verify

- Search the built client chunks for a distinctive string from a server module, such as a table name. It must be absent.
- Open the bundle analyzer's client view: the Markdown, date or syntax-highlighting library is gone from it.
- Load the page with JavaScript disabled. Server-rendered content is readable; then enable it and exercise each interactive leaf.
- Compare document transfer size before and after, because moving work to the server can inflate Flight data more than it saves in script.

## References

- [`'use client'` reference](https://react.dev/reference/rsc/use-client)
- [Server Components](https://react.dev/reference/rsc/server-components)
- [Next.js: Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
