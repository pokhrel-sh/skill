---
name: write-burn-rate-alerts
description: Write multiwindow, multi-burn-rate alerts that page on fast error budget loss and ticket on slow loss, with derived thresholds and rule tests. Use when alerts fire on brief blips, miss slow leaks, stay red for hours after recovery, or when turning an SLO into Prometheus alerting rules. Not for choosing the SLO itself; see define-slis-and-slos.
license: MIT
metadata:
  subcategory: alerting
  technologies: prometheus, alertmanager
  stage: implement
  level: senior
  environment: prometheus
  tools: promtool, alertmanager
  outputs: recording rules, alert rules, promtool unit tests
  related: define-slis-and-slos, operate-error-budget-policies, write-promql-queries, eliminate-alert-fatigue
  version: '1.0'
  provenance: original
---

# Write burn rate alerts

End state: a total outage pages within about a minute, a leak that would exhaust the budget in days opens a ticket, and both clear soon after recovery.

## Workflow

1. **Derive thresholds, do not copy them.** Burn rate = budget share consumed x period / long window. The familiar 14.4, 6 and 1 assume a 30-day period:

   | Budget spent | Long window | Short window | 30-day rate | 28-day rate | Route |
   |---|---|---|---|---|---|
   | 2% | 1h | 5m | 14.4 | 13.44 | page |
   | 5% | 6h | 30m | 6 | 5.6 | page |
   | 10% | 3d | 6h | 1 | 0.93 | ticket |

2. **Check the threshold is reachable.** The highest possible burn rate is `1 / (1 - target)`. At 99% that is 100; at 95% it is 20; below about 93% a 14.4x alert can never fire. Loose objectives need lower factors.
3. **Record each window once**, and keep numerator and denominator filters identical to the SLI definition.

   ```yaml
   groups:
     - name: checkout-slo
       rules:
         - record: job:slo_errors_per_request:ratio_rate5m
           expr: |
             sum by (job) (rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
               / sum by (job) (rate(http_requests_total{job="checkout"}[5m]))
         - record: job:slo_errors_per_request:ratio_rate1h
           expr: |
             sum by (job) (rate(http_requests_total{job="checkout",code=~"5.."}[1h]))
               / sum by (job) (rate(http_requests_total{job="checkout"}[1h]))
         - alert: CheckoutErrorBudgetFastBurn
           expr: |
             job:slo_errors_per_request:ratio_rate1h{job="checkout"} > (14.4 * 0.001)
               and
             job:slo_errors_per_request:ratio_rate5m{job="checkout"} > (14.4 * 0.001)
           labels: {severity: page}
           annotations:
             summary: "Checkout is spending its 30-day error budget 14x too fast"
             runbook_url: https://runbooks.example.com/checkout/error-budget
   ```

   Add the 6h/30m and 3d/6h pairs the same way.
4. **Leave out `for:`.** The long window already supplies the persistence, and a `for` clause restarts whenever a single evaluation dips below the line. The short window is what clears the alert minutes after recovery.
5. **Suppress the slower alert while the faster one fires** with an Alertmanager `inhibit_rules` entry matching on service, so one incident gives one page.
6. **Write a latency twin** using the share of requests over the threshold bucket instead of 5xx.
7. **Unit-test both directions** with `promtool test rules`: a 2% error rate starting at minute 60 on a 0.1% budget must fire by minute 115, and nothing may fire beforehand.

## Low-traffic services

At 20 requests per hour, a single failure is a 5% error rate and pages at 14.4x. Choose by circumstance:

- failure of one request genuinely matters: page on it, and drop the burn-rate framing;
- otherwise add a floor such as `and sum(increase(http_requests_total{job="checkout"}[1h])) > 100`, and cover the quiet hours with synthetic probes;
- or combine several small services that share a cause into one objective.

## Pitfalls

- **Total outage yields no data.** When every target is gone the ratio is empty and the alert stays silent. Pair it with an `absent()` or `up`-based alert, and measure at the load balancer.
- **Long windows on young metrics.** `[3d]` over a series that is six hours old computes over six hours, so a new service can ticket on its first deploy.
- **3-day range queries every 15 s are expensive.** Put them in a rule group with `interval: 5m`, or build them from the shorter recorded sums.
- **Averaging recorded ratios to make longer windows** weights a quiet night equally with the peak. Record the counts if you want to compose windows.
- **Per-pod alerting.** One bad pod of fifty may be harmless to the budget; keep `pod` out of the aggregation and in the dashboard.

## Verify

- `promtool check rules` and `promtool test rules` run in CI.
- In staging, force 100% errors: the page arrives in one to three minutes and resolves roughly five minutes after repair.
- Backtest expressions over the last 90 days in the Prometheus UI. Compare firings with the incident list and count both misses and false pages.

## References

- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [Prometheus unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/)
