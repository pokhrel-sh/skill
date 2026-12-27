---
name: design-grpc-services-and-deadlines
description: Define gRPC methods, status codes, deadlines, retries and connection settings that survive load balancers and slow dependencies. Use when calls hang forever, DEADLINE_EXCEEDED cascades, new pods receive no traffic, clients see "too_many_pings" or "Received message larger than max", or deciding which errors are retryable. Not for changing .proto messages; see evolve-protobuf-schemas-safely.
license: MIT
metadata:
  subcategory: apis
  technologies: grpc, protobuf, kubernetes
  stage: design
  level: senior
  environment: backend service
  tools: grpcurl
  outputs: service definition, service config, deadline budget
  related: evolve-protobuf-schemas-safely, propagate-timeouts-and-deadlines, implement-retries-with-backoff-and-jitter, configure-kubernetes-probes-and-shutdown, build-go-http-services
  version: '1.0'
  provenance: original
---

# Design gRPC services and deadlines

End state: every call carries a deadline that shrinks as it travels, retries happen only where the server says they are safe, and load spreads over all backends within minutes of a scale-up.

## Workflow

1. **Set a deadline on every client call.** gRPC sets none by default, so a call can wait forever. Enforce it with a client interceptor that refuses calls without one, instead of relying on review.
2. **Check propagation per language.** Java and Go forward the incoming deadline by default through the context, C++ needs it enabled explicitly, and other languages may need the remaining time passed by hand. In Go this breaks the moment someone writes `context.Background()` inside a handler.
3. **Reserve time to answer.** Fail fast when the remaining budget is below what the next dependency typically needs. The caller will have left before the result arrives.
4. **Choose status codes by what the caller should do.**

   | Code | Caller action |
   |---|---|
   | `INVALID_ARGUMENT` | Never retry; wrong regardless of system state |
   | `FAILED_PRECONDITION` | Fix the state first, then call again |
   | `ABORTED` | Restart the whole read-modify-write sequence |
   | `UNAVAILABLE` | Retry this call with backoff |
   | `RESOURCE_EXHAUSTED` | Quota or size limit; retry only after a stated delay |

5. **Turn on retries in service config** for idempotent methods only. No policy exists by default; only transparent retries happen, when the server never processed the call.

   ```json
   {
     "loadBalancingConfig": [{ "round_robin": {} }],
     "methodConfig": [{
       "name": [{ "service": "shop.v1.Catalog", "method": "GetItem" }],
       "timeout": "0.8s",
       "retryPolicy": {
         "maxAttempts": 3, "initialBackoff": "0.05s", "maxBackoff": "0.5s",
         "backoffMultiplier": 2, "retryableStatusCodes": ["UNAVAILABLE"]
       }
     }],
     "retryThrottling": { "maxTokens": 10, "tokenRatio": 0.1 }
   }
   ```

6. **Fix load balancing.** One HTTP/2 connection carries every call, so an L4 balancer or a Kubernetes ClusterIP pins a client to one pod. Use an L7 proxy, or a headless Service with `dns:///` and `round_robin`.
7. **Recycle connections** with server `MAX_CONNECTION_AGE` (infinite by default) plus a grace period longer than your longest unary call. Without it, clients keep the pods they first resolved.

## Pitfalls

- **`too_many_pings` GOAWAY.** Servers tolerate a client ping every 5 minutes by default and none on an idle connection. A client with 30-second keepalive is disconnected until the server's permitted time is lowered to match.
- **4 MB receive limit.** Raising it moves the memory problem to the server. Page the response, stream chunks, or return an object-storage link.
- **Retries stop at the first response header.** A stream that fails halfway needs application-level resume from a token in the request.
- **`DEADLINE_EXCEEDED` says nothing about the outcome.** The write may have committed. Give mutations a client-generated request id.
- **Leaking internals:** in Go, returning a plain `error` becomes `UNKNOWN` with its text sent to the caller.

## Verify

- Add 10 seconds of latency to the deepest dependency. All upstream handlers stop within the original deadline and their database queries are cancelled.
- Double the replica count under load. Per-pod request rates converge within one `MAX_CONNECTION_AGE`.
- `grpcurl -max-time 1` against a stalled method returns promptly, and the server logs a cancellation.
- During a rolling restart, clients record retries but no failed calls.

## References

- [gRPC deadlines](https://grpc.io/docs/guides/deadlines/)
- [gRPC retry](https://grpc.io/docs/guides/retry/)
- [gRPC keepalive](https://grpc.io/docs/guides/keepalive/)
- [gRPC status codes](https://grpc.io/docs/guides/status-codes/)
