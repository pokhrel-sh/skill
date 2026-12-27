---
name: deploy-content-security-policy
description: Roll out a strict nonce- or hash-based Content-Security-Policy from report-only to enforcement without breaking production pages. Use when the console shows "Refused to execute inline script", an audit flags unsafe-inline or a missing CSP, report volume is unusable, or a CDN-cached page needs nonces. Not for the other response headers; see set-http-security-headers.
license: MIT
metadata:
  subcategory: web
  technologies: csp, http, javascript
  stage: release
  level: senior
  environment: browser, cdn
  tools: browser devtools, csp evaluator
  outputs: strict policy, violation triage, enforcement rollout
  related: prevent-cross-site-scripting, set-http-security-headers, configure-cors-correctly, prevent-csrf
  version: '1.0'
  provenance: original
---

# Deploy a Content Security Policy

End state: an enforced policy with no `unsafe-inline` in effect for scripts, no hostname allowlist to maintain, and reports quiet enough that a new violation means something.

## Workflow

1. **Choose nonce or hash.** Server-rendered responses take a fresh nonce per response, at least 128 random bits. Static or edge-cached HTML takes hashes, since a cached nonce is a fixed password printed in the page.
2. **Start from the strict template**:

   ```text
   Content-Security-Policy-Report-Only:
     script-src 'nonce-R4nd0m' 'strict-dynamic' https: 'unsafe-inline';
     object-src 'none'; base-uri 'none';
     frame-ancestors 'self'; form-action 'self';
     report-uri /csp; report-to csp
   ```

   Browsers that understand nonces ignore `'unsafe-inline'`, and those with `'strict-dynamic'` ignore `https:`. The two extras exist only for old browsers and can be dropped.
3. **Refactor blockers**: inline `onclick` attributes, `javascript:` links, and `eval`-based templating. A nonce cannot authorise an event-handler attribute.
4. **Put the nonce on every script element you emit**, including bundler-injected chunks. With `'strict-dynamic'`, scripts that a trusted script adds through DOM APIs inherit trust, which is how tag managers keep working. Parser-inserted scripts written with `document.write` do not.
5. **Ship report-only for at least two weeks**, covering checkout, login and error pages, then enforce per route group.
6. **Tighten next**: add `require-trusted-types-for 'script'`, then work on styles.

## Decisions

- Hostname allowlists: avoid them for `script-src`. One allowed CDN hosting an old library or a JSONP endpoint defeats the whole list.
- Unavoidable inline styles from a UI library: accept `style-src 'unsafe-inline'` for now and spend effort on scripts.
- Third-party page needs `'unsafe-eval'`: scope that directive to the one route.

## Pitfalls

- **`default-src` does not cover everything.** `base-uri`, `form-action` and `frame-ancestors` have no fallback; omitted means unrestricted.
- **A `<meta>` policy ignores `frame-ancestors`, `report-uri` and `sandbox`**, and report-only cannot be set through it.
- **Two policies intersect.** A header from the CDN plus one from the app allows only what both allow, so adding a source to one changes nothing.
- **`'self'` is ignored when `'strict-dynamic'` is present**, so plain `<script src="/app.js">` without a nonce is blocked.
- **Most reports come from browser extensions** (`chrome-extension`, `moz-extension`, injected inline code). Filter by `source-file` before counting, and sample.
- **Service workers and cached HTML** can pair an old body with a new header, giving nonce mismatches that no reload in devtools reproduces.

## Verify

- Request a page twice; the nonce differs, and it matches every script tag in that same response.
- Inject `<img src=x onerror=...>` through a test-only fixture; the handler is refused and a report arrives.
- Check the policy with CSP Evaluator and confirm there is no high-severity finding.
- Watch conversion and client error rate against the control group during enforcement, not just the report count.

## Rollback

Send enforcing and report-only headers side by side. Reverting means removing the enforcing one at the edge; purge cached HTML with it.

## References

- [web.dev strict CSP](https://web.dev/articles/strict-csp)
- [W3C CSP Level 3](https://www.w3.org/TR/CSP3/)
- [MDN Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy)
