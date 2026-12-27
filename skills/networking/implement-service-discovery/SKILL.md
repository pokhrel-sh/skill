---
name: implement-service-discovery
description: Let services find healthy instances of each other through DNS, a registry or a platform's built-in mechanism, with bounded staleness during failures and deployments. Use when clients keep calling dead instances, when gRPC traffic sticks to one pod, when choosing between Consul, Kubernetes Services and plain DNS, or when a registry outage stops everything. Not for diagnosing a single failed lookup; see debug-dns-resolution.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: dns, consul, kubernetes, grpc
  stage: design
  level: senior
  environment: backend service
  tools: dig, consul, kubectl
  outputs: discovery design, staleness budget, failure tests
  related: debug-dns-resolution, configure-kubernetes-probes-and-shutdown, design-grpc-services-and-deadlines, coordinate-graceful-shutdown, tune-http-client-connection-pools
  version: '1.0'
  provenance: original
---

# Implement service discovery

End state: a stated upper limit on how long a dead instance receives traffic, orderly removal during deployments, and continued operation when the registry is down.

## Discover

- Determine what already exists. On Kubernetes, ECS or behind a cloud load balancer, discovery is built in, and adding a registry creates a second source of truth.
- Find every layer that caches: registry health interval, DNS TTL, resolver, language runtime, and connection pool. Staleness is their *sum*.

## Decisions

| Option | Choose when | Watch for |
|---|---|---|
| Kubernetes Service (cluster IP) | HTTP/1.1 or short connections inside a cluster | Balances per connection, so HTTP/2 and gRPC stick to one pod |
| Headless Service plus client-side balancing | gRPC with many calls per connection | The client must re-resolve |
| Internal load balancer with a stable name | Mixed platforms, few services | Extra hop and cost, but clients stay simple |
| Registry (Consul or similar) | Virtual machines and several platforms, health-aware | You now operate a quorum system |
| Plain DNS records | Instances change rarely | No health, coarse TTL |

## Workflow

1. **Write the staleness budget.** Detection (interval × failures required) + propagation + client cache + pool lifetime. If the total exceeds what users tolerate, retries and outlier ejection must cover the difference.
2. **Register from the platform, not the application,** where possible. A crashed process cannot deregister itself. If it must self-register, use a lease or TTL that expires.
3. **Make the health check reflect ability to serve**, but exclude shared dependencies. If each instance checks the same database, one slow database removes the entire service.
4. **Deregister before stopping.** Mark the instance as draining, wait at least the propagation time from step 1, then stop accepting connections, then finish requests in flight.
5. **Have clients keep the last known good list.** An empty or failed response from the registry must not replace a working set. Serve stale and alert.
6. **Eject bad endpoints locally.** Consecutive connection failures should remove an endpoint in the client within seconds, faster than any registry. Limit ejection to a fraction of the set (start at 50%).
7. **Set client refresh** with jitter, so that a restart of the registry does not meet every client at once.

## Pitfalls

- **DNS is consulted only on new connections.** Pooled keep-alive connections ignore a changed record for as long as they live. Limit connection age.
- **gRPC defaults to `pick_first`.** One connection carries everything. Use a `dns:///` target with `round_robin`, and set the server's maximum connection age, which prompts clients to resolve again and find new instances.
- **Consul reaps slowly.** `DeregisterCriticalServiceAfter` has a one-minute minimum and the reaper runs every 30 s. Queries must therefore filter on passing health (`?passing`); the plain catalog endpoint returns failing instances.
- **Eureka-style self-preservation** retains dead instances on purpose when many heartbeats vanish together. Clients need to tolerate it.
- **Truncated DNS answers.** Dozens of A records exceed a UDP response. Some clients never retry over TCP and see a subset.
- **Address reuse.** A new, unrelated service can receive a dead instance's IP. Verify identity with TLS names, or requests reach the wrong service and may succeed.
- **CoreDNS caching:** the `kubernetes` plugin's TTL is 5 s unless configured, and negative answers may last longer. Look at the Corefile before calculating.

## Verify

- Kill one instance with SIGKILL under load. Measure the time until its last request, and compare it with the budget.
- Roll the service with traffic running: zero failed requests.
- Stop the registry for ten minutes. Existing clients continue, and you know what happens to clients that *start* during the outage.
- Add an instance and confirm it receives a fair share within the propagation time, on gRPC in particular.

## References

- [Consul health check API](https://developer.hashicorp.com/consul/api-docs/agent/check)
- [gRPC name resolution](https://github.com/grpc/grpc/blob/master/doc/naming.md)
- [CoreDNS kubernetes plugin](https://github.com/coredns/coredns/blob/master/plugin/kubernetes/README.md)
- [Kubernetes DNS for services and pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
