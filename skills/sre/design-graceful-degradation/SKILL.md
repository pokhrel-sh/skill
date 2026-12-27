---
name: design-graceful-degradation
description: Decide which features a product drops, simplifies or serves stale when dependencies fail or load is high, and build tested switches for it. Use when one broken widget takes down the whole page, when a non-critical service outage blocks checkout, or when planning kill switches before a launch. Not for tripping calls automatically; see implement-circuit-breakers.
license: MIT
metadata:
  subcategory: resilience
  technologies: any
  stage: design
  level: senior
  environment: backend service, web application
  tools: feature flag service, fault injection proxy
  outputs: dependency criticality table, degraded modes, kill switches
  related: implement-circuit-breakers, implement-load-shedding, manage-feature-flag-lifecycle, isolate-failures-with-bulkheads, design-loading-and-skeleton-states
  version: '1.0'
  provenance: original
---

# Design graceful degradation

End state: for each dependency there is a written answer to "what does the user get when this is gone", the code does that, and it has been exercised in production within the last quarter.

## Workflow

1. **List every dependency of each critical journey** and classify it by breaking it in staging, not from memory. Teams regularly discover that "optional" analytics or flag services are called synchronously at startup.

   | Class | Meaning | Response when absent |
   |---|---|---|
   | Hard | The journey is meaningless without it | Fail fast with a clear message |
   | Soft | Result is poorer but valid | Omit, default or stale copy |
   | Deferred | Must happen, not now | Accept, persist and process later |

2. **Reduce hard dependencies first.** Can the price travel in the cart? Can permissions be cached for ten minutes? Turning hard into soft improves availability more than any fallback logic.
3. **Pick the degraded response in the domain's terms.** Stale stock count: show "check availability at checkout". Unavailable fraud score: hold orders above a limit, pass the rest. Someone in the business must own that limit.
4. **Bound staleness.** Serve the last good value with its age, and define when it becomes worse than nothing. For HTTP caches use `Cache-Control: max-age=60, stale-while-revalidate=300, stale-if-error=86400`, checking that your CDN honours the last directive.
5. **Prefer less work to different work.** A degraded mode that skips a call is safe. One that switches to another database or an untuned query path runs code nobody exercises, at the worst moment, and often adds load to the thing already failing.
6. **Build switches that work during the outage.** Flags need a local default and a cached last state, so that losing the flag service does not flip features. Document who may flip each and what users will notice.
7. **Tell the interface.** Return a structured marker, such as `"degraded": ["reviews"]`, so clients render a quiet notice instead of an empty box, and so caches do not store the reduced page for a day.

## Pitfalls

- **Fallback to the origin.** When the cache fails, sending all reads to the database converts a cache outage into a database outage. Limit fallback concurrency to what the database can spare.
- **Default values that grant access.** Permission, billing and safety checks fail closed. "Return an empty list" for a denied-parties lookup approves everyone.
- **An empty result that looks real.** "You have no orders" during an outage generates support calls and duplicate purchases. Distinguish unknown from none.
- **Permanent degradation.** Without a metric, the site can run on defaults for weeks. Count degraded responses by feature and alert on duration.
- **Startup coupling.** A service that serves fine without a dependency but refuses to *start* without it cannot be scaled or restarted during the outage.

## Verify

- In staging, block each soft dependency in turn (dropping packets, not only refusing connections). The journey completes within its latency objective every time.
- Restart instances while the dependency is still down; they become ready.
- Flip each kill switch in production during quiet hours at least quarterly and compare the conversion or error effect with what was predicted.
- After recovery, stale or deferred data converges without manual work.

## References

- [AWS Builders' Library: Avoiding fallback in distributed systems](https://aws.amazon.com/builders-library/avoiding-fallback-in-distributed-systems/)
- [RFC 5861: stale-while-revalidate and stale-if-error](https://www.rfc-editor.org/rfc/rfc5861)
- [Google SRE Book: Addressing cascading failures](https://sre.google/sre-book/addressing-cascading-failures/)
