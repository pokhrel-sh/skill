---
name: scale-prometheus-storage
description: Size Prometheus disk and memory, tune retention, and decide when to shard, federate or add Thanos, Mimir or another remote-write backend. Use when Prometheus fills its volume, takes many minutes to replay its WAL, OOMs on range queries, remote write falls behind, or you need metrics for a year. Not for removing needless series first; see control-metric-cardinality.
license: MIT
metadata:
  subcategory: observability
  technologies: prometheus, thanos, mimir
  stage: operate
  level: senior
  environment: kubernetes, linux
  tools: promtool, prometheus http api
  outputs: storage sizing, retention config, scaling decision
  related: control-metric-cardinality, write-promql-queries, configure-opentelemetry-collector-pipelines, forecast-service-capacity
  version: '1.0'
  provenance: original
---

# Scale Prometheus storage

End state: retention that fits its disk with compaction headroom, a restart time shorter than your tolerance for blindness, and a long-term store only if a real query needs one.

## Workflow

1. **Measure the inputs.**

   ```promql
   rate(prometheus_tsdb_head_samples_appended_total[1h])
   prometheus_tsdb_head_series
   prometheus_tsdb_storage_blocks_bytes
   prometheus_tsdb_wal_storage_size_bytes
   ```

2. **Compute disk** as retention seconds x samples per second x bytes per sample. Typical compression gives 1 to 2 bytes. 100,000 samples/s for 30 days at 1.5 bytes is about 390 GB. Fewer series saves more than a longer scrape interval, because samples within a series already compress well.
3. **Set both limits, with size at no more than 80-85% of the volume.** Compaction holds source and result blocks at once, and size-based retention deletes only persistent blocks, not the WAL.

   ```yaml
   storage:
     tsdb:
       retention:
         time: 30d
         size: 400GB
   ```

   Current versions read this from the config file and mark the `--storage.tsdb.retention.*` flags deprecated. Older 3.x and 2.x releases accept only the flags, so check `prometheus --help`.
4. **Size memory from active series and query load**, not from retention. Watch `process_resident_memory_bytes / prometheus_tsdb_head_series` on your own server and leave room for the largest dashboard query.
5. **Protect it from queries.** Lower `--query.max-samples` (50 million by default) and `--query.timeout` (2m) if one dashboard can kill the server.
6. **Add capacity in this order**: drop unused series, move to a bigger node, split by team or function with separate servers, hash-shard a single huge job, then a distributed backend.

## Decisions

| Need | Choice |
|---|---|
| Under a few million active series, weeks of history | One HA pair, each scraping everything |
| Global view over many clusters, object storage available, servers stay in charge | Thanos sidecar and querier |
| Central multi-tenant service, very high series count, a team to run it | Mimir or a managed remote-write service |
| A few aggregates across servers | Federation of recorded series only |
| Clusters that merely forward | `prometheus --agent`, which has no local query or rule evaluation |

## Pitfalls

- **NFS and EFS are unsupported** and corrupt the TSDB in ways that appear weeks later. Use block storage.
- **Federating raw series** (`match[]={__name__=~".+"}`) moves the bottleneck and doubles the load. Federate recording-rule output only.
- **Thanos sidecar with local compaction enabled.** Set `--storage.tsdb.min-block-duration` and `--storage.tsdb.max-block-duration` both to `2h`, or uploaded blocks overlap.
- **Remote write is not a queue for long outages.** It reads from the WAL, which is truncated after roughly two hours; a longer backend outage leaves a permanent gap.
- **Two HA replicas writing remotely** double the bill unless the receiver deduplicates on replica labels.
- **WAL replay blocks readiness.** Millions of series can take many minutes, and a liveness probe that is too eager turns that into a crash loop. Use a startup probe.
- **Downsampling mistaken for compression.** Thanos adds 5-minute and 1-hour copies beside the raw blocks, so storage grows until you set a shorter retention for the raw resolution.

## Verify

- After one full retention period, volume use has plateaued below 85%.
- `prometheus_remote_storage_queue_highest_timestamp_seconds` minus `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` stays under a minute at peak. Older releases lack the first metric and use `prometheus_remote_storage_highest_timestamp_in_seconds`, now deprecated.
- Restart one replica at peak and time it to ready; the other keeps alerting.
- Counters `prometheus_tsdb_compactions_failed_total` and `prometheus_tsdb_wal_truncations_failed_total` are flat.
- Restore a snapshot into a scratch server and query it.

## References

- [Prometheus storage](https://prometheus.io/docs/prometheus/latest/storage/)
- [Remote write tuning](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus configuration file](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
