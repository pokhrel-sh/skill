---
name: architect-css-with-cascade-layers
description: Organise a codebase's CSS with @layer, @scope and low specificity so overrides are predictable and !important disappears. Use when a utility class loses to legacy CSS, third-party styles must be overridden, Tailwind v4 utilities stop applying next to old stylesheets, or specificity battles grow with each feature.
license: MIT
metadata:
  subcategory: css
  technologies: css, tailwindcss
  stage: design
  level: mid
  environment: browser
  tools: chrome devtools, stylelint
  outputs: layer order, migrated stylesheets, lint rules
  related: build-design-token-pipeline, implement-dark-mode-and-theming, debug-css-stacking-and-overflow, use-container-queries-for-components, test-visual-regressions
  version: '1.0'
  provenance: original
---

# Architect CSS with cascade layers

End state: one declared layer order decides every conflict between concerns, specificity stays near a single class within a layer, and `!important` is reserved for utilities that truly need it.

## Discover

- Count `!important` and id selectors per file to find where the war is.
- Find the injection order of third-party and CSS-in-JS styles in the built page, not in the source.
- Browser floor: layers have been widely available since 2024; `@scope` reached all engines only in March 2026.

## Workflow

1. **Declare order once, first**, before any other CSS is loaded:

   ```css
   @layer reset, vendor, tokens, base, components, utilities;
   @import url("vendor/datepicker.css") layer(vendor);
   ```

   Later names win. The statement form of `@layer` is allowed before `@import`.
2. **Layer legacy CSS first of all.** Unlayered rules beat every layer, so adding layers to new code while old code stays unlayered makes the *old* code win. Import the whole legacy sheet into a low `legacy` layer on day one.
3. **Sublayer components** only where order matters, such as `components.base, components.variants`.
4. **Keep selectors flat**: one class, with `:where()` around state or context so it adds no specificity.
5. **Bound a component's reach** with `@scope (.card) to (.card-slot)` where available. It resolves by proximity, which layers cannot do.
6. **Lint it**: cap specificity, forbid ids, and forbid unlayered rules outside an allow-list.
7. **Migrate directory by directory**, removing `!important` last.

## Pitfalls

- **`!important` reverses layer order.** An important rule in `reset` beats one in `utilities`, and important layered rules beat important unlayered ones. Converting files while important flags remain produces surprising results.
- **Tailwind v4 emits native layers.** Any unlayered rule such as `a { color: blue }` now defeats `text-red-500`; in v3 the utility won by specificity.
- **Bundlers may reorder `@import`** or split CSS per route. If a route chunk loads first, layer order is taken from whichever names appear first. Put the order statement in an inline `<style>` in the head.
- **CSS-in-JS runtimes inject unlayered styles** at the end of the head. Use the library's layer option or accept that it sits on top.
- **Inline styles still beat normal layered rules**, and running transitions beat everything.
- **Nested selectors take the specificity of the most specific item in the parent list**, as `:is()` does, so one id in the list raises them all.
- **Layer names are global.** Two packages both using `base` merge.

## Verify

- In DevTools, Styles pane, toggle the Layers view and check the order on at least one page from each route chunk.
- Put a probe rule in each layer that sets the same property on a test element; the computed value comes from the last layer.
- Compare screenshots of representative pages in every state (hover, disabled, error), since those selectors carry the odd specificity.
- Track the `!important` count over time; it should fall with each migrated directory.

## References

- [`@layer`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@layer)
- [CSS Cascading and Inheritance Level 5](https://www.w3.org/TR/css-cascade-5/)
- [`@scope`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@scope)
- [Tailwind CSS: adding custom styles](https://tailwindcss.com/docs/adding-custom-styles)
