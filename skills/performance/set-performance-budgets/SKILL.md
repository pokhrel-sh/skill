---
name: set-performance-budgets
description: Turn user expectations into enforced limits on load time, latency, bundle size, memory or query count per route or endpoint. Use when a product keeps getting slower release by release, when a team argues about whether a page is fast enough, when adding a size or Lighthouse check to CI, or when third-party scripts creep in. Not for splitting one request's time across services; see build-latency-budget-for-request.
license: MIT
metadata:
  subcategory: method
  technologies: lighthouse, core-web-vitals, any
  stage: design
  level: senior
  environment: web, backend service
  tools: lighthouse ci, size-limit, real-user monitoring
  outputs: budget file, CI check, exception process
  related: establish-performance-baselines, detect-performance-regressions-in-ci, build-latency-budget-for-request, shrink-javascript-bundles, define-slis-and-slos
  version: '1.0'
  provenance: original
---

# Set performance budgets

A budget works when it blocks a merge on something the author controls, and that something has been shown to move what users feel.

## Workflow

1. **Start from the user-facing outcome, measured in the field.** For the web, "good" Core Web Vitals are LCP at or under 2.5 s, INP at or under 200 ms and CLS at or under 0.1, each at the 75th percentile and split by mobile and desktop. For an API, take the caller's deadline.
2. **Measure where you stand** per route, and record it as the baseline column.
3. **Derive controllable proxies** and check the link. Regress or plot field LCP against candidates (script bytes, server response time, image weight) across routes, and budget the ones that correlate. Typical proxies:

   | Layer | Budget something like |
   |---|---|
   | Page | Compressed script on initial load, critical requests, LCP image bytes |
   | Endpoint | Database queries per request, response bytes, server p95 |
   | App | Cold start, resident memory after scenario X, download size |
   | Job | Cost or minutes per million records |

4. **Set two lines**: the goal, and a ratchet at today's value plus the measured noise. The ratchet blocks merges now; the goal drives planned work. A goal enforced on day one fails every build and gets switched off.
5. **Enforce the deterministic ones in CI** (bytes, counts, allocations). They need one run and never flake:

   ```json
   [
     { "path": "dist/checkout-*.js", "limit": "120 kB" },
     { "path": "dist/vendor-*.js", "limit": "90 kB" }
   ]
   ```

   Keep timing budgets in monitoring, or as a median of several runs with a tolerance.
6. **Name an owner per budget** and write the exception rule: who approves, for how long, and what will be removed to pay it back.
7. **Lower the ratchet automatically** after an improvement, or the gain is spent within a month.

## Pitfalls

- **One budget for the whole site** lets a heavy marketing page hide behind a light home page. Budget by template or route.
- **Raw against compressed bytes.** Compressed size predicts download, raw size predicts parse and execution on slow phones. Say which one the file means.
- **Lab scores as targets.** A Lighthouse score mixes weighted metrics and changes with its version. Budget individual metrics.
- **Third-party tags loaded by a tag manager** bypass the build. Watch them with a synthetic check of the deployed page.
- **Percentile games**: dropping slow countries or bots from the data improves p75 without helping anybody. Fix the population in the definition.

## Verify

- Open a test pull request that adds a 50 kB dependency. The check fails with the file, the amount and the owner.
- Budgets run in under a few minutes and had no false failures in the last 50 merges.
- Quarterly, compare field p75 before and after the budgets existed. If proxies held and the field worsened, the proxy is wrong.
- The exceptions list is short, dated, and contains nothing past its expiry.

## References

- [web.dev: defining Core Web Vitals thresholds](https://web.dev/articles/defining-core-web-vitals-thresholds)
- [web.dev: performance budgets 101](https://web.dev/articles/performance-budgets-101)
- [size-limit](https://github.com/ai/size-limit)
