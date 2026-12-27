---
name: reduce-cloud-costs-systematically
description: Find and remove cloud waste in an order that keeps savings and avoids outages, using billing data instead of guesses. Use when the cloud bill jumped, when leadership asks for a percentage cut, when NAT, data transfer, logging or idle resources dominate spend, or before buying commitments. Not for showing who spent it; see tag-and-allocate-cloud-spend.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, gcp, azure, finops
  stage: optimize
  level: mid
  environment: cloud
  tools: billing export, sql, cloud cli
  outputs: ranked savings backlog, implemented changes, before and after spend
  related: tag-and-allocate-cloud-spend, plan-commitment-and-spot-purchases, autoscale-compute-with-correct-signals, secure-and-optimize-s3-buckets
  version: '1.0'
  provenance: original
---

# Reduce cloud costs systematically

End state: a backlog ranked by money and risk, each item confirmed in the bill a week after the change, and a unit cost that shows whether spend grew faster than the business.

## Discover

Query the detailed export (AWS CUR 2.0, Google BigQuery billing export, Azure cost export). Group by **usage type or SKU**, not by service. "EC2-Other" hides NAT, cross-zone traffic, volumes and snapshots, and those are often the surprise.

```sql
SELECT line_item_product_code, line_item_usage_type,
       SUM(line_item_unblended_cost) AS cost
FROM cur
WHERE line_item_usage_start_date >= DATE '2026-11-01'
  AND line_item_line_item_type NOT IN ('Credit', 'Refund', 'Tax')
GROUP BY 1, 2
ORDER BY cost DESC
LIMIT 40;
```

For a jump, run it for the weeks before and after, and sort by the difference. A single usage type usually explains most of it.

## Workflow

Work in this order. Each step changes the base for the next.

1. **Stop the leak**: runaway jobs, retry loops writing logs, a forgotten load-test cluster.
2. **Delete what nobody uses**: unattached volumes, old snapshots, idle load balancers, unused public IPv4 addresses, stopped instances with large disks, empty clusters. Snapshot volumes first, tag them with a deletion date, and delete after 30 days.
3. **Schedule non-production.** Running 12 hours on weekdays removes about 64% of the hours.
4. **Remove avoidable transfer**: gateway endpoints for object storage, same-zone routing for chatty services, compression, a CDN in front of public buckets.
5. **Cut telemetry volume** at the source: debug logs in production, unbounded retention, high-cardinality metrics.
6. **Rightsize** on p95-p99 CPU *and* memory over at least two weeks, including a month end. Go one size at a time.
7. **Change generation or architecture**: newer instance families, ARM, gp3 volumes, storage tiers. Benchmark first.
8. **Buy commitments last**, on what remains. Committing earlier locks in the waste.

## Pitfalls

- **Rightsizing tools are blind to memory** unless an agent reports it. A "20% CPU" host may be a full cache. AWS Compute Optimizer looks at 14 days by default, so it misses quarterly peaks.
- **Unblended and amortised cost tell different stories.** An upfront commitment appears as one spike in the first and is spread in the second. Use amortised for trends.
- **Credits and refunds hide growth.** Exclude them when comparing months.
- **Downsizing can cost more.** Smaller instances have lower network, disk throughput and burst credits, so check those limits as well.
- **Archiving short-lived or tiny objects raises the bill** through transition fees and minimum durations.
- **Savings evaporate without a guard.** Set a retention default, an idle-resource report and anomaly alerts. AWS detects anomalies about three times a day on data up to 24 hours old, so it will not stop a fast incident.

## Verify

- Seven days after each change, query that usage type again. If the cost did not move, the change did not work, whatever the calculator said.
- Track cost per order, tenant or request beside the total.
- Compare latency and error rate for two weeks after every rightsizing.

## Rollback

Record the previous size, tier and retention for each change. Deletion is the only irreversible step, so it always comes after a snapshot and a waiting period.

## References

- [AWS Data Exports and CUR 2.0](https://docs.aws.amazon.com/cur/latest/userguide/what-is-data-exports.html)
- [Compute Optimizer requirements](https://docs.aws.amazon.com/compute-optimizer/latest/ug/requirements.html)
- [AWS Cost Anomaly Detection](https://docs.aws.amazon.com/cost-management/latest/userguide/manage-ad.html)
