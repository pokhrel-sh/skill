---
name: configure-opentelemetry-collector-pipelines
description: Build OpenTelemetry Collector agent and gateway pipelines with memory protection, exporter batching, persistent queues and self-monitoring. Use when the Collector is OOM-killed, logs "sending queue is full" or "data refused due to high memory usage", warns that the batch processor is deprecated, or receives nothing in Kubernetes. Not for choosing which traces to keep; see sample-distributed-traces.
license: MIT
metadata:
  subcategory: observability
  technologies: opentelemetry collector, kubernetes
  stage: implement
  level: senior
  environment: kubernetes, linux
  tools: otelcol, curl
  outputs: collector configuration, queue sizing, collector alerts
  related: sample-distributed-traces, instrument-services-with-opentelemetry, scale-prometheus-storage, implement-backpressure
  version: '1.0'
  provenance: original
---

# Configure OpenTelemetry Collector pipelines

End state: a Collector that survives a backend outage of a stated length, refuses data instead of dying, and reports every item it lost.

## Discover

Run `otelcol-contrib --version` and `otelcol-contrib components`. Component names have moved to snake case: `otlp_grpc`, `otlp_http`, `load_balancing` and `span_metrics` replace `otlp`, `otlphttp`, `loadbalancing` and `spanmetrics` for exporters and connectors. The old spellings are deprecated aliases. Use whichever set the installed version lists.

## Workflow

1. **Choose the topology.** A per-node agent adds host and pod metadata and gets data off the application quickly. A gateway holds credentials, queues and tail sampling. Small installations can start with the gateway alone.
2. **Write the pipeline.** Processors run in the order listed under `service.pipelines`, not the order they are defined.

   ```yaml
   receivers:
     otlp:
       protocols:
         grpc: {endpoint: "0.0.0.0:4317"}
         http: {endpoint: "0.0.0.0:4318"}
   processors:
     memory_limiter:
       check_interval: 1s
       limit_percentage: 80
       spike_limit_percentage: 20
   extensions:
     file_storage: {directory: /var/lib/otelcol/queue, create_directory: true}
   exporters:
     otlp_grpc:
       endpoint: ${env:BACKEND_ENDPOINT}
       retry_on_failure: {max_elapsed_time: 15m}
       sending_queue:
         storage: file_storage
         sizer: items
         queue_size: 500000
         block_on_overflow: true
         batch: {min_size: 8192, max_size: 16384, flush_timeout: 1s}
   service:
     extensions: [file_storage]
     telemetry:
       metrics:
         readers:
           - pull: {exporter: {prometheus: {host: "0.0.0.0", port: 8888}}}
     pipelines:
       traces:
         receivers: [otlp]
         processors: [memory_limiter]
         exporters: [otlp_grpc]
   ```

3. **Batch in the exporter.** The `batch` processor has been deprecated since November 2026 in favour of `sending_queue.batch`. It also acknowledges the sender before the exporter's queue accepts the data, so errors never reach the client. On versions without exporter batching, keep `batch` last in the list.
4. **Set `GOMEMLIMIT` to about 80% of the limiter's hard limit**, and keep `memory_limiter` first so refusals reach the receiver and clients retry.
5. **Size the queue in time.** `queue_size` items divided by items per second gives the outage you can absorb. The default sizer counts *requests* (1,000), which could be seconds or hours depending on batch size.
6. **Extend `max_elapsed_time`.** The default of 300 s drops a batch after five minutes even when the disk queue has room.

## Pitfalls

- **Receiver on localhost.** Default OTLP endpoints bind to `localhost`, so other pods get connection refused until you set an address.
- **`service.telemetry.metrics.address` is ignored** from v0.123. Use `readers` as above, or the scrape target silently stays on 127.0.0.1.
- **Persistent queue on `emptyDir`** survives a container restart but not rescheduling. Use a StatefulSet with a volume if the data matters.
- **Shared exporter, shared fate.** Two backends in one pipeline are independent only up to their queues. With `block_on_overflow`, the slow one stalls both.
- **Headless versus ClusterIP.** gRPC clients pin one connection, so a ClusterIP Service in front of gateway replicas leaves new replicas idle.

## Verify

- `otelcol-contrib validate --config config.yaml` passes in CI with the production image version.
- Stop the backend for ten minutes under normal load, then restore it. The sent count catches up and `otelcol_exporter_enqueue_failed_spans` stays absent or zero.
- Restart the Collector mid-outage; queued items are exported afterwards.
- Alert when `otelcol_exporter_queue_size / otelcol_exporter_queue_capacity` passes 0.7, and on any increase in `otelcol_receiver_refused_spans` or `otelcol_exporter_send_failed_spans`.

## References

- [Exporter helper: queue, batch and retry](https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/exporterhelper)
- [Migrating from the batch processor](https://opentelemetry.io/blog/2026/collector-batching-migration/)
- [Memory limiter processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/memorylimiterprocessor)
- [Collector internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
