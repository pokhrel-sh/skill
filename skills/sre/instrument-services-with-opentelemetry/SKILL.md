---
name: instrument-services-with-opentelemetry
description: Configure OpenTelemetry SDKs, exporters, propagation and semantic conventions so traces connect across services and metrics have stable names. Use when traces are broken into single-service fragments, spans never arrive, service.name shows unknown_service, or http.method and http.request.method both appear. Not for Collector config (configure-opentelemetry-collector-pipelines) or sampling policy (sample-distributed-traces).
license: MIT
metadata:
  subcategory: observability
  technologies: opentelemetry
  stage: implement
  level: mid
  environment: backend service
  tools: opentelemetry sdk, collector debug exporter
  outputs: sdk bootstrap, resource attributes, custom spans and metrics
  related: configure-opentelemetry-collector-pipelines, sample-distributed-traces, design-structured-logging, control-metric-cardinality, introduce-observability-to-existing-service
  version: '1.0'
  provenance: original
---

# Instrument services with OpenTelemetry

End state: one trace per user request across every hop including queues, consistent resource identity, attribute names from the stable conventions, and no request-path cost when the backend is down.

## Workflow

1. **Initialise before anything else is imported.** Instrumentation patches libraries as they load, so a late start gives silence rather than an error. In Node use `node --import ./instrumentation.mjs app.js`; ES modules also need the loader hook described in the JS documentation.
2. **Set identity by environment**, not code, so every signal shares it:

   ```bash
   export OTEL_SERVICE_NAME=checkout
   export OTEL_RESOURCE_ATTRIBUTES="service.namespace=shop,service.version=$GIT_SHA,deployment.environment.name=production"
   export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
   export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
   ```

   The attribute is now `deployment.environment.name`; the older `deployment.environment` still appears in many examples and splits your queries.
3. **Match endpoint and protocol.** 4317 is gRPC and 4318 is HTTP. `OTEL_EXPORTER_OTLP_ENDPOINT` has `/v1/traces` appended for HTTP, while `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` is used exactly as written, so omitting the path there returns 404 from the Collector.
4. **Fix propagation at each hop.** The default is `tracecontext,baggage`. A mesh or legacy service that speaks B3 needs `OTEL_PROPAGATORS=tracecontext,baggage,b3multi` during the transition. Check that proxies and CORS allow-lists pass `traceparent`.
5. **Cross asynchronous boundaries deliberately.** Inject context into message headers. For batch consumers, start a new trace and add span *links* to each producer; parenting one batch span to an arbitrary message produces misleading traces.
6. **Add manual spans around decisions and waits**, naming by operation (`reserve inventory`) with identifiers in attributes. Set status to `ERROR` only when the operation failed for its caller. On server spans a 4xx leaves status unset.
7. **Migrate HTTP names safely.** For instrumentations still on old names, `OTEL_SEMCONV_STABILITY_OPT_IN=http/dup` emits both, dashboards move over, then use `http`. Duration changed name and unit too: `http.server.duration` in ms became `http.server.request.duration` in seconds.
8. **Flush on exit.** Call the provider's shutdown on SIGTERM. In functions that freeze between invocations, force a flush before returning.

## Pitfalls

- **Pre-fork servers.** Exporter threads do not survive `fork()`. With Gunicorn or uWSGI create the providers in the post-fork hook.
- **Silent drops.** The batch span processor queue holds 2,048 spans by default and discards the excess. Raise `OTEL_BSP_MAX_QUEUE_SIZE` or lower `OTEL_BSP_SCHEDULE_DELAY` (5,000 ms) on busy services.
- **`OTEL_CONFIG_FILE` disables the other variables.** When a declarative config file is set, other `OTEL_*` settings are ignored unless the file references them.
- **API without SDK.** Libraries should depend only on the API; with no SDK installed every call is a no-op, which looks like "tracing is broken".
- **Baggage goes to third parties.** It is sent on every outbound call including external APIs, so never put user identifiers in it.
- **Unbounded metric attributes.** Raw paths and user IDs belong on spans; use `http.route` on metrics.

## Verify

- Set `OTEL_TRACES_EXPORTER=console` and send one request: exactly one root span, no duplicates, expected `service.name`.
- Follow one request through each hop, including the queue, in the backend. Every non-root span has a parent present.
- Search for `unknown_service` and for the deprecated `http.method`; both should return nothing after migration.
- Blackhole the Collector and load-test. Request latency should not move.

## References

- [OTLP exporter configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)
- [General SDK environment variables](https://opentelemetry.io/docs/languages/sdk-configuration/general/)
- [HTTP semantic convention migration](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/)
