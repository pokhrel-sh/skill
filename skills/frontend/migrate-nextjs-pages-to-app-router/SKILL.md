---
name: migrate-nextjs-pages-to-app-router
description: Move a production Next.js app from pages/ to app/ route by route without losing SEO, analytics or client state. Use when planning an App Router migration, replacing getServerSideProps or getStaticProps, hitting "Conflicting app and page file was found" or a useSearchParams Suspense build error, or when styles and providers vanish on migrated routes.
license: MIT
metadata:
  subcategory: nextjs
  technologies: nextjs, react
  stage: migrate
  level: senior
  environment: next.js
  tools: next cli, codemods, playwright
  outputs: route migration order, converted routes, parity report
  related: structure-react-server-components, control-nextjs-caching-and-revalidation, implement-technical-seo-for-spas, write-stable-playwright-tests, choose-web-rendering-strategy
  version: '1.0'
  provenance: original
---

# Migrate Next.js pages to the App Router

End state: each URL is served from `app/` with the same status, metadata, content and caching as before, and `pages/` holds nothing but deliberately kept API routes.

## Discover

- Upgrade Next.js on the existing router first, ship it, and only then migrate. Combining both makes regressions unattributable.
- Record a baseline per route: status, `<title>`, canonical, robots, JSON-LD, `Cache-Control`, and screenshots.
- List what lives in `_app` and `_document`: providers, global CSS, analytics, `router.events` listeners, and `i18n` in the Next config. The App Router ignores that `i18n` key and needs a `[lang]` segment instead.

## Workflow

1. **Create `app/layout.tsx`** with `<html>` and `<body>`, global CSS, and one client `Providers` file. `_app` and `_document` do not apply to `app/` routes, so both sets run side by side during migration.
2. **Group routes by navigation flow.** Moving between routers is a full document load: no prefetch, and in-memory state is lost. Migrate checkout as one unit rather than step two of four.
3. **Convert a leaf first by wrapping it.** Move the old page component into a `'use client'` file and render it from a server `page.tsx` that fetches. Push the boundary down later.
4. **Map the data function:**

   | Pages Router | App Router |
   |---|---|
   | `getServerSideProps` | `await` in the server component; reads of `cookies()` or `headers()` make it dynamic |
   | `getStaticProps` + `revalidate` | `'use cache'` with `cacheLife`, or `export const revalidate` in the previous model |
   | `getStaticPaths` | `generateStaticParams`; `fallback: false` becomes `dynamicParams = false` |
   | `{ notFound: true }` / `{ redirect }` | `notFound()` / `redirect()` |
   | `next/head` | `metadata` or `generateMetadata` |

5. **Replace router hooks**: `useRouter` from `next/navigation` has no `query`, `pathname` or `events`. Use `useParams`, `usePathname`, `useSearchParams`. Components shared by both trees import `next/compat/router`, whose `useRouter` returns null inside `app/`.
6. **Delete the old file in the same commit.** Two files resolving to one URL fail the build.
7. **Leave API routes** until the end; they keep working and gain nothing by moving early.

## Pitfalls

- **Defer `cacheComponents` until routes are across.** It adds a second set of build errors for uncached reads.
- **`params` and `searchParams` are promises**, and synchronous access is gone in 16. Run `npx @next/codemod@canary next-async-request-api .` and resolve the comments it leaves.
- **`useSearchParams` without a Suspense boundary** fails production builds while `next dev` stays quiet.
- **Status codes can change.** Once a fallback streams, the response is already 200, so call `notFound()` before anything suspends on SEO routes.
- **Page-view analytics stop** because `router.events` is gone. Track `usePathname` plus search params in one client component.
- **CSS order shifts** when global sheets load in both trees; compare rendered pages, not class names.

## Verify

- Run the baseline crawler against old and new builds and diff status, head tags and JSON-LD.
- Drive each migrated flow in Playwright: deep link, Back, Forward, scroll restoration, submit.
- Check a hard reload and an in-app navigation of the same URL separately, since they exercise different payloads.
- Confirm one page view per navigation reaches analytics.

## Rollback

Keep each group behind its own commit. Restoring the `pages/` file and removing the `app/` one returns that URL alone to the old router.

## References

- [App Router migration guide](https://nextjs.org/docs/app/guides/migrating/app-router-migration)
- [Next.js codemods](https://nextjs.org/docs/app/guides/upgrading/codemods)
- [Upgrading to version 16](https://nextjs.org/docs/app/guides/upgrading/version-16)
