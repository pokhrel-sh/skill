---
name: model-infrastructure-unit-economics
description: Compute cost per customer, order or request, split fixed from marginal cost, and predict spend and margin at future volume. Use when the cloud bill grows faster than revenue, finance asks what one customer costs, pricing needs a floor, or one tenant may be unprofitable. Not for finding savings; see reduce-cloud-costs-systematically.
license: MIT
metadata:
  subcategory: decisions
  technologies: aws, gcp, azure, python
  stage: discover
  level: senior
  environment: cloud
  tools: python3, billing export
  outputs: unit cost model, marginal cost estimate, cost forecast
  related: reduce-cloud-costs-systematically, forecast-service-capacity, plan-commitment-and-spot-purchases, reduce-llm-inference-costs, analyze-build-versus-buy
  version: '1.0'
  provenance: original
---

# Model infrastructure unit economics

End state: a reproducible figure for the cost of one unit, its fixed and marginal parts, and a forecast that is checked against the next invoice.

## Discover

- Choose the unit the business earns on: active customer, order, processed gigabyte. "Per request" is useful to engineers but rarely matches a price.
- Take spend from the billing export, not the console graph. On AWS, use amortised cost, so that upfront commitments spread across the term; unblended cost shows a spike in the purchase month and near-zero compute after it.
- Exclude credits, refunds and tax. Startup credits hide the real figure until the month they end.
- Measure how much spend carries an owner tag. Under about 80%, fix attribution or say plainly what is unallocated.

## Workflow

1. **Bucket every line into four groups:** direct variable (per-request compute, egress, tokens), direct fixed (a tenant's dedicated database), shared (cluster, NAT, observability), and non-production.
2. **Allocate shared cost by the resource that forces it to grow:** cluster by requested CPU or memory, whichever binds; database by query time; logs by bytes ingested. Splitting by request count subsidises heavy customers.
3. **Separate fixed and marginal with a regression** over at least 8-12 comparable periods:

   ```python
   from statistics import correlation, linear_regression  # Python 3.10+
   orders = [410, 455, 490, 540, 610, 650, 720, 790]      # thousands per month
   cost = [61.0, 63.4, 65.1, 68.0, 71.2, 73.9, 77.0, 81.1]  # thousands of dollars
   slope, fixed = linear_regression(orders, cost)
   print(f"fixed ${fixed:.1f}k/month, marginal ${slope * 1000:.0f} per thousand orders")
   print(f"average now ${cost[-1] / orders[-1] * 1000:.0f} per thousand, r={correlation(orders, cost):.3f}")
   ```

4. **Mark the steps.** The line is valid only between capacity jumps: the next database size, another region, a pricing tier. Note the volume at which each occurs and the added monthly amount.
5. **Calculate contribution per segment:** revenue minus direct and allocated cost, by plan or decile. The mean hides the free tier and the largest tenant.
6. **Forecast at 1x, 2x and 5x volume,** adding steps and any commitment that expires.
7. **Publish a one-page definition:** unit, included costs, allocation keys, query, owner. A definition change restates history.

## Decisions

| Question | Figure to use |
|---|---|
| Should we accept this extra volume or discount? | Marginal cost, plus the next step if it triggers one |
| Is the product viable at scale? | Fully loaded average at the target volume |
| Which team should optimise? | Direct variable cost per unit, by service |
| Which customer needs repricing? | Contribution per tenant |

## Pitfalls

- **Average cost falling while marginal cost rises.** Fixed-cost dilution masks a regression. Track both.
- **Growing log and metric spend left in "shared".** It often scales with traffic and belongs in variable.
- **Regression over a price change or migration.** The slope then describes the project. Start the window after it.
- **Data transfer attributed to nobody.** Cross-zone and NAT charges appear under networking or EC2-Other rather than under the service that caused them.
- **Per-tenant tracing that costs more than the insight.** Sample, then scale up.

## Verify

- Bucket totals reconcile with the invoice within about 2%, with the residual displayed.
- Forecast the most recent month from earlier ones; investigate an error above 10%.
- Hand-calculate one large and one small tenant from raw usage, and compare with the model.
- Finance reproduces the number from the published query.

## References

- [FinOps unit economics capability](https://www.finops.org/framework/capabilities/unit-economics/)
- [Python statistics.linear_regression](https://docs.python.org/3/library/statistics.html#statistics.linear_regression)
- [AWS Cost and Usage Report documentation](https://docs.aws.amazon.com/cur/latest/userguide/what-is-cur.html)
