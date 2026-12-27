---
name: prevent-cross-site-scripting
description: Eliminate stored, reflected and DOM XSS with contextual output encoding, safe sinks, HTML sanitisation and Trusted Types. Use when user content renders as HTML, code uses dangerouslySetInnerHTML, v-html, innerHTML or a markdown renderer, JSON is embedded in a page, or a pentest reports script execution. Not for writing the header that limits damage; see deploy-content-security-policy.
license: MIT
metadata:
  subcategory: web
  technologies: javascript, react, dompurify, html
  stage: implement
  level: mid
  environment: browser, backend service
  tools: browser devtools, semgrep
  outputs: sink inventory, sanitiser configuration, regression tests
  related: deploy-content-security-policy, secure-file-uploads, implement-browser-auth-token-flows, write-security-regression-tests, defend-against-prompt-injection
  version: '1.0'
  provenance: original
---

# Prevent cross-site scripting

End state: every place untrusted data meets a browser parser is known, uses an encoder for that exact context or a sanitiser, and strings can no longer be assigned to dangerous sinks unnoticed.

## Discover

- Inventory sinks: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, `eval`, `dangerouslySetInnerHTML`, `v-html`, `bypassSecurityTrustHtml`, jQuery `$(html)`, and `href`/`src` attributes built from data.
- Check template defaults. Bare Jinja2 `Environment()` has autoescaping off; Flask turns it on only for certain file extensions; Go's `text/template` never escapes while `html/template` does.

## Workflow

1. **Delete sinks where text is meant.** `textContent` and ordinary framework interpolation solve most findings with no library.
2. **Encode for the context, not in general.** HTML-escaping is right between tags, insufficient in an unquoted attribute, and wrong inside a `<script>` or URL.
3. **Validate URL schemes** before binding to `href` or `src`: parse with `new URL(value, location.origin)` and allow `https:`, `http:` and `mailto:`. React 19 blocks `javascript:` URLs; earlier versions only warn.
4. **Embed JSON as data.** Put it in `<script type="application/json">` and escape `<` as `\u003c`. `JSON.stringify` alone leaves `</script>` intact, which closes the element.
5. **Sanitise rich text at render time**, after markdown conversion, as the final step:

   ```js
   const html = DOMPurify.sanitize(marked.parse(source), {
     USE_PROFILES: { html: true },
     FORBID_TAGS: ["style", "form"],
   });
   ```

6. **Enforce with Trusted Types.** `require-trusted-types-for 'script'` makes the browser throw on string assignment to script-injection sinks. Support reached all major engines in early 2026, so report-only mode is a fast way to find sinks in real traffic.

## Decisions

- Content needs a few formatting options: store structured data or markdown and render it, rather than storing HTML.
- Users must supply arbitrary HTML (email previews, landing pages): isolate in a sandboxed frame on a separate registrable domain. Sanitising is not enough for that product.
- `setHTML()` is attractive but lacks Safari support at the time of writing; keep DOMPurify as the path that must work.

## Pitfalls

- **Changing markup after sanitising it** (linkifying, highlighting, template insertion) can undo the protection, because the browser reparses a string DOMPurify never saw.
- **Server-side sanitising depends on the DOM implementation.** DOMPurify's maintainers warn against old jsdom versions and against happy-dom.
- **Input filtering at save time** leaves existing rows and other writers uncovered, and corrupts legitimate text such as `a < b`.
- **`HttpOnly` cookies do not neutralise XSS.** The script can still act as the user from inside the page.
- **SVG uploads opened directly** are documents that run script on your origin.

## Verify

- Seed a harmless marker containing quotes, angle brackets and `</script>` into every stored text field, then browse admin, email, PDF and export views; it must appear literally each time.
- Run the suite with Trusted Types enforced; zero violations outside the approved policy.
- A lint rule rejects a new raw-HTML sink in a test branch.

## References

- [OWASP XSS prevention cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [DOMPurify](https://github.com/cure53/DOMPurify)
- [MDN Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API)
