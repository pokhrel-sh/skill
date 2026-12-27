---
name: build-framework-agnostic-web-components
description: Build custom elements that work in plain HTML, React, Vue, Angular and server-rendered pages, including forms, theming and accessibility. Use when a design system must serve several frameworks, a custom element ignores object props or its events never fire, a field inside shadow DOM is missing from FormData, or an unstyled flash appears before definition.
license: MIT
metadata:
  subcategory: frameworks
  technologies: web-components, javascript, lit
  stage: implement
  level: senior
  environment: browser
  tools: custom elements manifest, playwright, axe
  outputs: custom elements, type definitions, cross-framework test page
  related: build-design-token-pipeline, architect-css-with-cascade-layers, write-accessible-names-and-alt-text, handle-browser-compatibility-and-polyfills, govern-design-systems
  version: '1.0'
  provenance: original
---

# Build framework-agnostic web components

End state: each element behaves like a native one, configurable by attribute or property, usable in a `<form>`, themeable from outside, and stable when upgraded late.

## Decisions

- **Shadow DOM** when consumers' CSS must not break you: buttons, inputs, menus. **Light DOM** when content must be indexed, styled by the page, or referenced by ids from outside.
- **Lit** once there are more than a couple of elements; hand-rolled reactive attributes get repetitive. Bare `HTMLElement` for one or two.
- **Do not extend native elements** with `is="..."`. Safari does not implement customized built-ins, so wrap a real `<button>` instead.

## Workflow

1. **Design the contract**: strings, numbers and booleans as attributes reflected from properties; arrays and objects as properties only.
2. **Keep the constructor empty of DOM reads.** Attributes and children may not exist yet, and a constructor that adds attributes makes `document.createElement` log `NotSupportedError` and hand back an `HTMLUnknownElement`.
3. **Handle late upgrade.** A framework may set `el.items = [...]` before the class loads, creating an own property that shadows your setter:

   ```js
   connectedCallback() {
     for (const p of ['items', 'value']) {
       if (Object.hasOwn(this, p)) { const v = this[p]; delete this[p]; this[p] = v; }
     }
   }
   ```

4. **Join forms** with `static formAssociated = true` and `attachInternals()`: call `setFormValue`, `setValidity` with an anchor element, and implement `formResetCallback` and `formDisabledCallback`.
5. **Dispatch `CustomEvent` with `bubbles: true, composed: true`** for anything the page should hear. Without `composed`, the event stops at the shadow root.
6. **Expose styling** through inherited custom properties and `part` names. Document them as API, since renaming one is a breaking change.
7. **Render on the server** with declarative shadow DOM (`<template shadowrootmode="open">`), and reuse an existing `internals.shadowRoot` rather than attaching again.

## Pitfalls

- **`aria-labelledby`, `aria-controls` and `<label for>` do not reach across a shadow boundary.** Put the label inside, forward `aria-label`, or use a form-associated host.
- **`connectedCallback` can run before children are parsed** when the script is not deferred, and it runs again on every move. Make it idempotent and listen to `slotchange`.
- **React before 19 sets only attributes** and ignores custom events; objects arrive as `[object Object]`. React 19 assigns properties when they exist on the element.
- **`:focus-visible` styling and focus** need `delegatesFocus: true` or a manual `focus()` override.
- **Two bundled copies call `customElements.define` twice**, which throws. Guard with `customElements.get`, and treat a version clash as a dependency problem.
- **Boolean attributes**: `disabled="false"` is true. Frameworks that stringify booleans trip on this.
- **A flash of unstyled content** is prevented with `my-card:not(:defined) { visibility: hidden }` plus reserved size.

## Verify

- One page each in plain HTML, React, Vue and Angular: set an object property, hear an event, submit the form and inspect `new FormData(form)`.
- Load the script after the markup with 3G throttling and confirm that earlier property values survive.
- Tab to it, operate by keyboard, and check name, role and state in the browser's accessibility tree.
- Clone, move and remove the element fifty times; listener counts stay flat.

## References

- [HTML standard: custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html)
- [ElementInternals](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals)
- [Lit: component lifecycle](https://lit.dev/docs/components/lifecycle/)
- [React custom elements](https://react.dev/reference/react-dom/components#custom-html-elements)
