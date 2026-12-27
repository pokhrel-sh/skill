---
name: design-structured-logging
description: Design a structured logging schema with canonical request events, stable field types, trace correlation and safe volume limits. Use when logs are free text nobody can query, when Elasticsearch rejects documents with mapper_parsing_exception or document_parsing_exception, when one request emits forty lines, or when choosing log levels and fields. Not for shrinking an existing bill (reduce-log-storage-volume) or masking secrets (redact-sensitive-data-from-logs).
license: MIT
metadata:
  subcategory: observability
  technologies: json, opentelemetry, loki, elasticsearch
  stage: design
  level: mid
  environment: backend service
  tools: logging library, log backend
  outputs: log schema, logger configuration, canonical event per request
  related: redact-sensitive-data-from-logs, reduce-log-storage-volume, instrument-services-with-opentelemetry, design-error-handling-strategy
  version: '1.0'
  provenance: original
---

# Design structured logging

End state: any request can be reconstructed from one wide event, joined to its trace by ID, and queried by field without regular expressions, with types that never conflict between services.

## Workflow

1. **Emit one canonical event per unit of work**, at the end, carrying everything learned along the way: route, status, duration, tenant, user type, cache result, query count, retry count, feature flags, error class. One wide line answers questions that forty narrow lines cannot, because no join is needed.
2. **Accumulate the fields in request-scoped context** (context variables, MDC, AsyncLocalStorage) and write in a `finally` block so failed and timed-out requests are included. These are the ones usually missing.
3. **Fix the shared schema**

   ```json
   {
     "timestamp": "2026-03-04T11:22:33.123Z",
     "severity": "ERROR",
     "service": "checkout",
     "version": "9f1c2ab",
     "event": "payment.capture_failed",
     "trace_id": "5b8efff798038103d269b633813fc60c",
     "span_id": "eee19b7ec3c1b174",
     "duration_ms": 812,
     "error_type": "GatewayTimeout",
     "http_status": 502
   }
   ```

   `trace_id`, `span_id` and `trace_flags` at the top level, lowercase hex, are the names OpenTelemetry specifies for JSON logs.
4. **Keep `message` constant.** Put variables in fields: `event="order.rejected" reason="limit"` groups; `"Order 8123 rejected because..."` does not. Constant messages also let error trackers deduplicate.
5. **Encode units in names** (`duration_ms`, `size_bytes`) and never change a field's type. Elasticsearch fixes a type from the first document seen, so `user_id: 42` in one service and `user_id: "abc"` in another makes later documents fail to index and vanish.
6. **Define levels by required reaction.** ERROR: this unit of work failed and someone may need to act. WARN: handled, but counted and reviewed. INFO: the canonical event and lifecycle changes. DEBUG: off, switchable at runtime per logger.
7. **Write to stdout, asynchronously and bounded.** Decide on overflow explicitly: drop DEBUG and INFO with a counter rather than block the request thread.

## Pitfalls

- **Log and rethrow** prints the same stack at every layer, inflating error counts. Log where the error is handled.
- **High-cardinality Loki labels.** `trace_id` or `user_id` as a label creates a stream each and wrecks ingestion. Keep them in the body or in structured metadata, with labels for service and environment only.
- **Dynamic keys.** Objects keyed by ID, such as `{"items": {"8123": ...}}`, exhaust the index field limit (1,000 by default in Elasticsearch). Use arrays of objects with a fixed shape.
- **Multi-line stack traces** split into separate records unless they are inside the JSON string.
- **16 KB line splits.** Container runtimes break longer lines into partial records, so wide events with embedded payloads arrive as invalid JSON. Truncate large values.
- **Newlines in user input** forge entries in text formats. JSON encoding removes the problem; string concatenation does not.

## Verify

- Parse a day of production output with a strict JSON parser and validate against the schema. The reject count is zero.
- Kill a request by timeout and by exception; each still produces its canonical event.
- Start from an error log, open the trace by `trace_id`, and come back. Both directions work in the tools on-call uses.
- Load-test with stdout piped to a slow consumer: request latency holds and the dropped-lines counter rises.

## References

- [Trace context in non-OTLP log formats](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/)
- [OpenTelemetry logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [Loki label best practices](https://grafana.com/docs/loki/latest/get-started/labels/bp-labels/)
