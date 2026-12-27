---
name: introduce-observability-to-existing-service
description: Add useful telemetry to a running, uninstrumented or badly instrumented service in an order that pays off early and does not risk production. Use when an inherited service has only text logs, when incidents are debugged by SSH and grep, or when asked where to start with monitoring. Not for SDK details; see instrument-services-with-opentelemetry.
license: MIT
metadata:
  subcategory: observability
  technologies: opentelemetry, prometheus, any
  stage: implement
  level: mid
  environment: backend service
  tools: load balancer metrics, opentelemetry agent, metrics backend
  outputs: signal gap analysis, staged rollout, first dashboard and alert
  related: instrument-services-with-opentelemetry, design-structured-logging, define-slis-and-slos, build-grafana-dashboards, characterize-legacy-code-before-change
  version: '1.0'
  provenance: original
---

# Introduce observability to an existing service

End state: an on-call engineer who has never seen the code can say within five minutes whether the service is failing users, which operation is failing, and whether it or a dependency is at fault.

## Discover

- Read the last five incident tickets and write down the question that took longest to answer in each. Those questions rank the backlog better than any framework.
- Inventory what already emits data for free: load balancer request counts and latencies, database statistics views, runtime metrics endpoints left disabled, access logs. Often the first dashboard needs no code change.
- Note the runtime version. Automatic instrumentation has minimum versions, and an old runtime may force the proxy or eBPF route.

## Workflow

1. **Outside first.** Build request rate, error ratio and latency from the proxy or load balancer. This works even if the service cannot be redeployed, and it becomes the reference that later in-process numbers are checked against.
2. **One alert on user-visible failure** from that data. Do it before adding detail, so the next outage is found by you.
3. **Attach automatic instrumentation in one instance.** Watch CPU, memory, startup time and p99 for a day against its untouched peers. Startup is the usual surprise for JVM agents, and may trip a liveness probe.
4. **Instrument the boundaries by hand where automation missed them**: custom RPC, in-house queue clients, cron entry points, subprocess calls. Most unexplained time in a legacy service sits in exactly those.
5. **Correlate logs.** Add `trace_id` to the existing log format before restructuring the logs. That single field makes old text logs navigable from a trace.
6. **Record saturation for the resource that ran out last time**: pool in use and *wait time*, queue depth and oldest item age, thread pool occupancy.
7. **Emit deploy and config-change events** as annotations. "What changed" is the first question of nearly every incident.
8. **Then add business counters** (orders accepted, files imported), which catch the failures that return HTTP 200.

Ship each step separately behind configuration such as `OTEL_SDK_DISABLED=true`, so telemetry can be switched off without a rebuild.

## Decisions

| Situation | Route |
|---|---|
| Java, .NET, Node, Python, supported version | Zero-code agent, then manual spans |
| Go, Rust or C++ | Library middleware at server and client edges; eBPF if you cannot rebuild |
| Closed-source binary | Proxy or sidecar metrics, log parsing, synthetic checks |
| Batch job | Push completion timestamp, duration and row count; alert on staleness |

## Pitfalls

- **Agent and hand-written tracing together** yield duplicate spans and doubled request metrics. Look for an old APM agent before attaching a new one; two bytecode agents can also crash the process at startup.
- **Synchronous exporters.** A blocked telemetry backend must not block requests. Use batch processors and confirm by blackholing the endpoint.
- **Turning on debug logs as "observability"** raises I/O and can leak credentials that were never meant to be printed.
- **Instrumenting every function.** Spans shorter than a millisecond with no I/O cost money and bury the useful ones.

## Verify

- In-process request count agrees with the load balancer within a few percent over an hour. A larger gap means unmatched routes, crashes or double counting.
- Point the exporter at an unroutable address in staging under load: p99 and memory stay flat.
- Inject a slow dependency and have someone outside the team locate it using only the dashboard and one trace.

## References

- [OpenTelemetry zero-code instrumentation](https://opentelemetry.io/docs/zero-code/)
- [Google SRE Book: Monitoring distributed systems](https://sre.google/sre-book/monitoring-distributed-systems/)
