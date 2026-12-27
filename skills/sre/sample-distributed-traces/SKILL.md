---
name: sample-distributed-traces
description: Choose and configure head, tail or combined trace sampling so errors and slow requests are kept while cost and metric accuracy stay under control. Use when the tracing bill is too high, the trace you need was never stored, traces arrive with missing spans after adding tail sampling, or span-derived request rates look wrong.
license: MIT
metadata:
  subcategory: observability
  technologies: opentelemetry, opentelemetry collector
  stage: optimize
  level: senior
  environment: kubernetes, backend service
  tools: otelcol, tracing backend
  outputs: sampling policy, two-tier collector config, retention estimate
  related: configure-opentelemetry-collector-pipelines, instrument-services-with-opentelemetry, control-metric-cardinality, analyze-tail-latency
  version: '1.0'
  provenance: original
---

# Sample distributed traces

End state: every error and slow trace is retained whole, a known fraction of ordinary traffic provides a baseline, and rates are computed from unsampled data.

## Decisions

| Condition | Choice |
|---|---|
| Volume affordable at 100% | Do not sample; set shorter retention |
| SDK and network overhead matter, failures are common enough to appear at 5-10% | Head: `parentbased_traceidratio` |
| Failures are rare and must be kept | Tail sampling in a gateway |
| Volume too large even to ship to a gateway | Head at a moderate ratio, then tail; rare errors dropped at the head are gone |

## Workflow

1. **Derive metrics before sampling.** Route all spans into the `span_metrics` connector in a separate pipeline ahead of the sampler. Request rates counted from kept traces are inflated for errors and meaningless for the rest.
2. **Head sampling: use the parent-based form.**

   ```bash
   export OTEL_TRACES_SAMPLER=parentbased_traceidratio
   export OTEL_TRACES_SAMPLER_ARG=0.1
   ```

   Plain `traceidratio` ignores the parent's decision. The hash was never standardised across languages, so mixed SDKs keep different traces and leave holes.
3. **Tail sampling needs two tiers.** All spans of a trace must reach one instance, which a normal load balancer does not guarantee. Tier 1 uses the `load_balancing` exporter with `routing_key: traceID` and a `k8s` or `dns` resolver; tier 2 runs the policies.

   ```yaml
   processors:
     tail_sampling:
       decision_wait: 15s
       num_traces: 200000
       decision_cache: {sampled_cache_size: 1000000, non_sampled_cache_size: 1000000}
       policies:
         - {name: errors, type: status_code, status_code: {status_codes: [ERROR]}}
         - {name: slow, type: latency, latency: {threshold_ms: 1500}}
         - {name: baseline, type: probabilistic, probabilistic: {sampling_percentage: 5}}
   ```

4. **Size it.** `num_traces` must exceed new traces per second times `decision_wait`, with room for bursts. At 5,000 traces/s and 15 s that is 75,000 at the least; the default is 50,000. Memory is roughly that count times spans per trace times bytes per span.
5. **Set `decision_wait` past your slowest normal request**, or slow traces are judged before they finish and the latency policy misses exactly what it was written for.
6. **Enable the decision caches**, which are off by default, so late spans follow the original verdict instead of starting a new, incomplete trace.

## Pitfalls

- **Policies are ORed.** A 5% `probabilistic` policy does not limit the error policy. During an outage every trace is an error and the backend is flooded; cap it with a `rate_limiting` policy inside an `and`, or `composite`.
- **Health checks consume the baseline.** Exclude them with a `drop` policy on `url.path`, which overrides any "sample" vote.
- **Scaling tier 2 reshuffles traces.** Changing replica count remaps a share of trace IDs, so traces in flight are split. Avoid autoscaling that tier aggressively.
- **Resource-dependent processors go before `tail_sampling`.** It regroups spans, so `k8s_attributes` placed after it has lost the connection context.
- **Statistics on kept traces.** p99 from a tail-sampled store describes the sampler. Read latency from metrics.

## Verify

- Generate 1,000 traces with 10 known errors; all 10 are stored complete, with as many spans as were emitted.
- `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` stays at 0. Any increase means `num_traces` is too small.
- `otelcol_processor_tail_sampling_sampling_late_span_age` shows few late arrivals; if not, lengthen the wait.
- Compare request rate from `span_metrics` with the load balancer before and after enabling the sampler. They should not change.

## References

- [Tail sampling processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [Load balancing exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [OpenTelemetry sampling concepts](https://opentelemetry.io/docs/concepts/sampling/)
