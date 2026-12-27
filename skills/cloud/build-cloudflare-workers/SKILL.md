---
name: build-cloudflare-workers
description: Build production Cloudflare Workers with correct async handling, bindings, limits and gradual deployments. Use on Error 1102 "Worker exceeded resource limits", 1027, "Cannot perform I/O on behalf of a different request", lost background work, stale KV reads, or when moving an API to the edge. Not for per-entity state; see coordinate-state-with-durable-objects.
license: MIT
metadata:
  subcategory: cloudflare
  technologies: cloudflare workers, typescript, wrangler
  stage: implement
  level: mid
  environment: cloudflare
  tools: wrangler, vitest
  outputs: worker code, wrangler configuration, deployment plan
  related: coordinate-state-with-durable-objects, configure-cloudflare-cdn-and-waf, design-cache-invalidation-strategy, design-serverless-application-architecture
  version: '1.0'
  provenance: original
---

# Build Cloudflare Workers

End state: the Worker streams instead of buffering, all work it starts is awaited or handed to the runtime, and a new version can be reversed in seconds.

## Workflow

1. **Set `compatibility_date` to today for a new project** and add `nodejs_compat` if any dependency imports Node built-ins. The date switches runtime behaviour, so changing it later is a change to test, not housekeeping.
2. **Account for every promise.** Await it, return it, or pass it to `ctx.waitUntil()`. A floating promise may be cancelled when the response finishes. `waitUntil` has 30 seconds after the response; send longer work to a Queue or Workflow.
3. **Keep request state out of module scope.** One isolate serves many requests at once, so a global `currentUser` leaks between customers. Immutable configuration and compiled schemas may live there.
4. **Stream bodies.** An isolate has 128 MB shared by all its concurrent requests. `await response.text()` on a 60 MB file works in tests and fails under load. Pipe through a `TransformStream`.
5. **Call other Workers through service bindings**, not public URLs. A global `fetch()` to another Worker on the same zone fails, and a binding avoids the network round trip.
6. **Choose storage by consistency.**

   | Need | Use |
   |---|---|
   | Read-heavy configuration that tolerates 60 seconds or more of staleness | KV |
   | Files and large objects | R2 |
   | Relational queries | D1, or Hyperdrive in front of your own Postgres or MySQL |
   | Read-modify-write on one entity | Durable Object |

7. **Raise CPU only where needed.** Paid HTTP requests default to 30 seconds of CPU and can go to 5 minutes:

   ```toml
   [limits]
   cpu_ms = 60000
   ```

8. **Deploy gradually**: `wrangler versions upload`, then `wrangler versions deploy` with a percentage. Watch errors by version before moving to 100%.

## Pitfalls

- **Error 1102 covers both CPU and memory.** Read the invocation outcome, `exceededCpu` or `exceededMemory`, before raising `cpu_ms`.
- **After upgrading from the Free plan, redeploy.** The CPU default is fixed when a version is uploaded, so old versions keep the 10 ms limit.
- **`Date.now()` does not advance during computation.** It returns the time of the last I/O. Timing a CPU loop inside a Worker always reports zero.
- **Reusing a socket or stream created in another request throws.** Cached database clients in global scope are the usual cause. Create them per request and let Hyperdrive pool.
- **Six connections may wait for headers at once.** `Promise.all` over 50 fetches queues silently. Cancel or read bodies you do not need.
- **KV caches misses too.** A key read before it was written can look absent for a minute.
- **Free-plan overage can fail open.** On routes set to fail open, traffic skips the Worker entirely. If it enforces authentication, choose fail closed.

## Verify

- Run tests in the real runtime with `@cloudflare/vitest-pool-workers`. Node-based mocks miss binding and I/O-context errors.
- `wrangler deploy --dry-run --outdir dist` shows the bundle size before release. Startup must stay below 1 second.
- `wrangler tail --status error` stays quiet during a rollout.
- Disconnect a client mid-response and confirm that the audit write still lands.

## Rollback

`wrangler rollback` restores an earlier version of the code and configuration. It does not revert data in KV, R2, D1 or Durable Objects, so keep storage changes compatible with the previous version.

## References

- [Workers limits](https://developers.cloudflare.com/workers/platform/limits/)
- [Workers best practices](https://developers.cloudflare.com/workers/best-practices/workers-best-practices/)
- [Gradual deployments](https://developers.cloudflare.com/workers/configuration/versions-and-deployments/gradual-deployments/)
- [How KV works](https://developers.cloudflare.com/kv/concepts/how-kv-works/)
