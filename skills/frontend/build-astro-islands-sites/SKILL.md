---
name: build-astro-islands-sites
description: Build Astro sites that ship almost no JavaScript by choosing client directives, server islands and per-route rendering deliberately. Use when an Astro component renders but does not respond to clicks, a personalised header prevents caching, scripts stop after a view transition, an upgrade to Astro 7 fails on unclosed tags, or a content site ships a full framework bundle.
license: MIT
metadata:
  subcategory: frameworks
  technologies: astro, react, svelte, vue
  stage: implement
  level: mid
  environment: astro
  tools: astro cli, browser network panel
  outputs: island map, server islands, rendering configuration
  related: choose-web-rendering-strategy, shrink-javascript-bundles, debug-hydration-mismatches, optimize-web-images-and-fonts
  version: '1.0'
  provenance: original
---

# Build Astro islands sites

End state: static HTML by default, one small hydrated component per real interaction, and personalised fragments fetched after a fully cacheable page.

## Workflow

1. **Leave components without a directive** until something must respond in the browser. A framework component with no `client:*` renders to inert HTML, which is why the button does nothing.
2. **Pick the latest hydration moment that feels right:**

   | Directive | For |
   |---|---|
   | `client:load` | Visible and used at once, such as search in the header |
   | `client:idle` | Visible but not urgent; `{{ timeout: 500 }}` caps the wait |
   | `client:visible` | Below the fold; `{{ rootMargin: "200px" }}` starts earlier |
   | `client:media="(max-width: 50em)"` | Only useful at some widths |
   | `client:only="react"` | Cannot render on a server; ships no HTML, so reserve its space |

3. **Hydrate the leaf, not the section.** Put the directive on `<BuyButton>`, and leave the card around it as `.astro`.
4. **Share state between islands** with a small external store such as Nano Stores. React context cannot cross islands, because each is its own root.
5. **Use a server island for per-visitor content** on a shared page:

   ```astro
   <Avatar server:defer>
     <GenericAvatar slot="fallback" />
   </Avatar>
   ```

   This needs an adapter. The page stays prerendered and the fragment loads from its own endpoint.
6. **Keep `output: 'static'`** and opt single routes out with `export const prerender = false`.
7. **Cache on-demand routes** in Astro 7 through a `cache` provider plus `routeRules`.

## Pitfalls

- **Functions are not valid props for hydrated components.** Callbacks passed from `.astro` disappear; wire events inside the island or through the store.
- **Large props are embedded in the HTML** as island attributes. Pass an id or the fields used.
- **Server island props travel encrypted in the query string.** Once the URL exceeds 2,048 bytes Astro switches to POST, which browsers do not cache.
- **Inside a server island `Astro.url` is the island endpoint**, not the page. Read the `Referer` header or pass the path.
- **Rolling deployments break island decryption** when each build has its own key. Generate one with `astro create-key` and set `ASTRO_KEY`.
- **With `<ClientRouter />`, bundled scripts run once per session.** Register behaviour on `astro:page-load`, not `DOMContentLoaded`.
- **`client:visible` on an element inside `display: none`** never hydrates until it is shown.
- **Astro 7's Rust compiler rejects unclosed tags and stops repairing invalid nesting**; its default Markdown pipeline no longer runs remark and rehype plugins. Compare rendered pages after upgrading.

## Verify

- Filter the Network panel to JS on a content page. A page without islands should load no framework runtime.
- Click each island immediately after load on a throttled CPU, then again after a client-side navigation and Back.
- `curl` the page twice as different users: identical bytes, with personal data appearing only in the island response.
- Disable JavaScript and confirm content, links and fallbacks still make sense.

## References

- [Client directives](https://docs.astro.build/en/reference/directives-reference/#client-directives)
- [Server islands](https://docs.astro.build/en/guides/server-islands/)
- [Upgrade to Astro v7](https://docs.astro.build/en/guides/upgrade-to/v7/)
- [Route caching](https://docs.astro.build/en/guides/caching/)
