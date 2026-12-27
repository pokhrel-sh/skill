---
name: reduce-log-storage-volume
description: Cut log ingestion and retention cost by finding the few templates that dominate, then dropping, sampling, restructuring or routing them without losing incident evidence. Use when the logging bill jumps, disks fill with logs, journald or container logs grow without limit, or a health check line makes up half the volume. Not for designing log fields; see design-structured-logging.
license: MIT
metadata:
  subcategory: retention
  technologies: opentelemetry collector, fluent bit, loki, elasticsearch, journald, logrotate
  stage: optimize
  level: mid
  environment: any
  tools: logrotate, journalctl, collector
  outputs: volume by template, routing and sampling rules, rotation limits, before and after bytes
  related: design-structured-logging, configure-opentelemetry-collector-pipelines, control-metric-cardinality, tier-cold-data-to-cheap-storage, redact-sensitive-data-from-logs
  version: '1.0'
  provenance: original
---

# Reduce log storage volume

End state: ingested bytes fall by a stated share, each reduction names the question it can no longer answer, and past incidents could still have been diagnosed.

## Workflow

1. **Rank by bytes, grouped by message template and service**, not by line count. Replace numbers, IDs and quoted strings with placeholders and sum the sizes:

   ```bash
   sed -E 's/[0-9a-f]{8}-[0-9a-f-]{27}/UUID/g; s/[0-9]+/N/g; s/"[^"]*"/STR/g' app.log \
     | awk '{ n[$0]++; b[$0] += length($0) } END { for (k in b) print b[k], n[k], substr(k, 1, 140) }' \
     | sort -rn | head -30
   ```

   Typically a dozen templates account for most of the volume, which turns a policy debate into a short list.
2. **Set aside what must not be sampled**: audit trails, security events, billing records, and anything under a legal retention rule. Route those to their own store first.
3. **Fix each heavy template at its source.**

   | Pattern | Action |
   |---|---|
   | Health checks, readiness probes, static assets | Drop successes, keep failures |
   | One line per loop item | One summary line with counts and duration |
   | Stack trace repeated on each retry | Log once with an attempt count; rate-limit by fingerprint |
   | Line whose only use is a graph | Replace with a counter or histogram |
   | Request and response bodies | Remove, or keep for errors only after redaction |
   | Debug level in production | Off by default, switchable at run time for a limited period |

4. **Sample successes, keep all errors and slow requests.** Decide by trace ID, so that a kept request has all its lines, and store the sampling rate on each record for later counting.
5. **Separate search from archive.** Send everything that survives to compressed object storage, and index only what people query. Indexed days can then be few, provided that reading the archive has been tried.
6. **Cap local logs.** Docker's `json-file` driver has no limit by default: set `max-size` and `max-file`, which apply only to containers created afterwards. In `journald.conf` set `SystemMaxUse`. With logrotate use `compress` with `delaycompress`, and `maxsize` so that a burst does not wait for the nightly run.

## Pitfalls

- **Filtering in the vendor's pipeline after ingestion** may still be billed as ingestion. Check where the meter sits; dropping at the agent or collector is certain.
- **`copytruncate` loses lines** written between copy and truncate. Have the application reopen its file on a signal instead.
- **Moving bulk into labels or metric tags** exchanges a log bill for a cardinality bill.
- **Dropping by substring** (`healthz`) also removes the error that mentions it. Match on fields: route, status and level together.
- **Renaming a message breaks alerts silently.** Search saved queries and alert rules for each template before you change or drop it.
- **Cutting volume during an incident** by raising the level removes the evidence needed. Drop known noise only.

## Verify

- Daily bytes per service for two weeks before and after, with traffic plotted beside them.
- Replay the last five incidents: for each one, the lines that led to the cause would have been kept.
- Trigger a synthetic error in each service and find it in search, and find an old request in the archive, within the time your on-call guide promises.
- Fill a test container's log past the limit; disk use stops at `max-size` times `max-file`.

## References

- [Docker json-file logging driver](https://docs.docker.com/engine/logging/drivers/json-file/)
- [journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html)
- [OpenTelemetry sampling concepts](https://opentelemetry.io/docs/concepts/sampling/)
- [logrotate(8)](https://man7.org/linux/man-pages/man8/logrotate.8.html)
