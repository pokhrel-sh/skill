---
name: debug-css-stacking-and-overflow
description: Diagnose z-index that has no effect, clipped dropdowns, sticky that will not stick, fixed elements that scroll and stray horizontal scrollbars. Use when z-index 9999 still sits behind something, a tooltip is cut off, a page scrolls sideways on mobile, or a modal is trapped inside a transformed parent.
license: MIT
metadata:
  subcategory: css
  technologies: css, html
  stage: debug
  level: junior
  environment: browser
  tools: chrome devtools, edge 3d view
  outputs: root cause, minimal css fix, layering scale
  related: build-accessible-modal-and-menu-components, architect-css-with-cascade-layers, build-layouts-with-grid-and-subgrid, use-container-queries-for-components
  version: '1.0'
  provenance: original
---

# Debug CSS stacking and overflow

End state: the responsible ancestor is identified by name, the fix is one or two declarations, and no z-index value was raised to win an argument.

## Workflow

### An element is behind something

1. **Walk up from both elements** to their nearest common ancestor and find the stacking context each belongs to. Only contexts that share a parent are compared; a child's 9999 counts for nothing outside its own.
2. **List suspects** by running this with the hidden element selected in DevTools:

   ```js
   for (let e = $0; e; e = e.parentElement) {
     const s = getComputedStyle(e);
     const why = [
       s.zIndex !== 'auto' && `z-index:${s.zIndex}`, s.opacity !== '1' && 'opacity',
       s.transform !== 'none' && 'transform', s.filter !== 'none' && 'filter',
       s.backdropFilter && s.backdropFilter !== 'none' && 'backdrop-filter',
       /fixed|sticky/.test(s.position) && s.position, s.isolation === 'isolate' && 'isolation',
       s.willChange !== 'auto' && `will-change:${s.willChange}`,
       s.containerType && s.containerType !== 'normal' && 'container-type',
       /paint|layout|strict|content/.test(s.contain) && `contain:${s.contain}`,
     ].filter(Boolean);
     if (why.length) console.log(e, why.join(', '));
   }
   ```

3. **Fix at that ancestor**: remove the accidental context, or raise the *ancestor*. If the element must escape everything, put it in the top layer with `popover` or `dialog.showModal()`, which ignores z-index, overflow and transforms.

### The page scrolls sideways

```js
const w = document.documentElement.clientWidth;
[...document.querySelectorAll('*')].filter(e => e.getBoundingClientRect().right > w + 1)
  .forEach(e => console.log(Math.round(e.getBoundingClientRect().right - w), e));
```

The deepest element listed is normally the cause: `100vw` where a classic scrollbar takes space, a grid track without `minmax(0, 1fr)`, a long unbroken string, or a negative margin.

## Decisions by symptom

| Symptom | Cause |
|---|---|
| `position: sticky` does nothing | An ancestor has `overflow: hidden`, `auto` or `scroll`, or the parent is no taller than the item, or no `top` is set |
| `position: fixed` scrolls along | An ancestor has `transform`, `filter`, `perspective`, `contain: paint` or a matching `will-change` |
| Dropdown clipped vertically by an `overflow-x` box | `visible` on one axis computes to `auto` when the other axis is not `visible` or `clip` |
| Flicker only while hovering | A transition on `opacity` or `transform` creates a context during the animation |

## Pitfalls

- **`overflow-x: hidden` on `body` hides the evidence** and breaks sticky descendants. Where clipping is really wanted, `overflow-x: clip` does not create a scroll container.
- **`will-change: transform` left on permanently** is a lasting context, commonly added by animation libraries.
- **An animation with `fill-mode: forwards`** keeps its context after it has finished.
- **Portals solve paint order, not position or focus.** The menu no longer moves with its trigger unless you position it.
- **Escalating numbers**: agree on tokens for a few layers (sticky, dropdown, overlay, toast) and use `isolation: isolate` on components so internals stay private.

## Verify

- Open the element at page top, scrolled, and inside a modal. It shows on top in each.
- Check hover and focus states, plus a narrow phone in both orientations with classic scrollbars enabled.
- `document.documentElement.scrollWidth` equals `clientWidth` at 320 px.
- Remove your fix temporarily and confirm the fault returns, which rules out a coincidental change.

## References

- [Stacking context](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Positioned_layout/Stacking_context)
- [Top layer](https://developer.mozilla.org/en-US/docs/Glossary/Top_layer)
- [overflow](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/overflow)
