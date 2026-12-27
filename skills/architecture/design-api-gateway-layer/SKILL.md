---
name: design-api-gateway-layer
description: Define what the API gateway does and must not do, then set timeouts, retries, identity forwarding and rollout so it is not a shared outage. Use when introducing Envoy, NGINX, Kong or a cloud API gateway, when long requests end in 504 after 15 or 29 seconds, when one route change broke every service, or when business logic creeps into gateway plugins. Not for per-client aggregation; see design-backend-for-frontend.
license: MIT
metadata:
  subcategory: styles
  technologies: envoy, nginx, kong, aws-api-gateway
  stage: design
  level: senior
  environment: edge
  tools: envoy, curl
  outputs: responsibility split, timeout and retry policy, identity contract, route ownership model
  related: design-backend-for-frontend, implement-distributed-rate-limiting, configure-nginx-reverse-proxy, design-kubernetes-ingress-and-gateway-api, prevent-cascading-failures
  version: '1.0'
  provenance: original
---

# Design an API gateway layer

End state: the gateway enforces a short list of shared policies, teams change their own routes without a central queue, and a mistake on one route cannot take down the rest.

## Decisions

Keep a concern in the gateway only if it is the same for every route **and** needs no business data.

| In the gateway | In the service |
|---|---|
| TLS, routing, request ID, size limits | Object-level authorisation ("may this user see order 19") |
| Token signature, issuer, audience, expiry | Role and ownership rules |
| Coarse per-client rate limit | Limits tied to plan or cost of the operation |
| Emergency block and maintenance response | Response composition, field renaming |

A plugin that queries a database, or needs a deployment when a product rule changes, is on the wrong side.

## Workflow

1. **Write the timeout ladder per route.** The outer timeout must exceed the inner one, or the client sees a 504 while the service finishes the work. Defaults to know: Envoy's route timeout is 15 s and includes retries; its stream idle timeout is 5 minutes, which cuts quiet server-sent event and gRPC streams; AWS REST integrations default to 29 s.
2. **Give retries to one layer.** Three layers trying three times each turn one failing request into 27. At the gateway, retry connection failures and explicit 503s on idempotent methods only. NGINX already moves to the next upstream on error and timeout, and skips POST unless `non_idempotent` is set, so an unexplained duplicate GET upstream may be this.
3. **Define the identity contract.** Strip every inbound copy of the internal headers (`X-User-Id`, `X-Tenant-Id`) before setting them. Services accept them only over mutual TLS from the gateway, or verify a signed token themselves.
4. **Separate route ownership from platform ownership.** Teams keep route definitions in their repositories under a schema; CI rejects overlaps such as a new `/orders/*` shadowing `/orders/export`. Print the resolved match for a list of golden URLs on each change.
5. **Partition the blast radius**: separate gateway pools for public, partner and internal traffic, and for long-lived connections. Limit concurrency per upstream so one slow service cannot hold all gateway workers.
6. **Roll out config like code**: validate, canary on a small share of instances, compare the 5xx rate by route, then continue. Keep the last good config on local disk so a control plane outage freezes changes and nothing else.

## Pitfalls

- **Rate limit store down.** Decide fail-open or fail-closed per route in advance. Login should not fail open; the catalogue probably should.
- **Path normalisation differences.** If the gateway authorises `/admin` but passes `/%61dmin` or `//admin` unchanged, the service may decode it. Normalise once, reject ambiguous encodings, and test both.
- **Stale upstream addresses.** NGINX resolves a hostname in `proxy_pass` at startup, so targets behind changing DNS fail after a redeploy. Use a variable with `resolver`, or `resolve` on the upstream server (open source since 1.27.3).
- **Health checks through the gateway.** A probe that depends on the gateway marks every service unhealthy when the gateway is slow.
- **CORS answered twice.** Gateway and service each add `Access-Control-Allow-Origin`; browsers reject the duplicated value.

## Verify

- Send forged internal headers from outside. The service must see only the gateway's values.
- Make one upstream sleep for 60 seconds under load. Latency of other routes stays flat.
- For a slow endpoint, compare the time and status recorded at client, gateway and service; the innermost must give up first.
- Kill the control plane, restart one gateway instance, and confirm it still serves.

## References

- [Envoy timeouts](https://www.envoyproxy.io/docs/envoy/latest/faq/configuration/timeouts)
- [NGINX proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [API Gateway REST quotas](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-execution-service-limits-table.html)
- [Google SRE book: addressing cascading failures](https://sre.google/sre-book/addressing-cascading-failures/)
