---
name: implement-canary-analysis
description: Release to a small share of traffic and promote or abort automatically from metrics with enough samples to mean something. Use when setting up Argo Rollouts AnalysisTemplates, choosing canary thresholds and step durations, or when a canary passes yet the release is bad, aborts on noise, or queries return NaN. Not for instant full cutover; see implement-blue-green-deployments.
license: MIT
metadata:
  subcategory: delivery
  technologies: argo-rollouts, prometheus, kubernetes
  stage: release
  level: senior
  environment: kubernetes
  tools: kubectl, promql
  outputs: canary steps, analysis templates, abort criteria with sample-size reasoning
  related: implement-blue-green-deployments, define-slis-and-slos, write-promql-queries, plan-deployment-rollbacks, manage-feature-flag-lifecycle
  version: '1.0'
  provenance: original
---

# Implement canary analysis

End state: each step collects enough requests to detect the regression you care about, a bad build is stopped without a person, and noise rarely stops a good one.

## Workflow

1. **State the smallest regression worth stopping**, for example "errors rise from 0.1% to 0.2%".
2. **Calculate the requests required** before choosing percentages. For error rates, a rough figure per group at 80% power and 5% significance is:

   ```text
   n = 16 * p * (1 - p) / d^2      p = mean of the two rates, d = their difference
   0.1% -> 0.2%:  16 * 0.0015 * 0.9985 / 0.001^2  = about 24,000 requests
   ```

   Divide by the canary's request rate to get the duration of the step. At 5 requests per second that is 80 minutes, so a 5-minute step proves only that the pods do not crash.
3. **Compare with a concurrent baseline.** Compare canary with stable over the *same* window. A fixed threshold fails whenever a dependency has a bad day; comparing to last week mixes in seasonality.
4. **Choose few metrics**: error ratio, p99 latency, saturation (CPU throttling, memory growth), and one business signal such as completed checkouts. Every extra metric adds false aborts.
5. **Write the template so that missing data is not success**:

   ```yaml
   apiVersion: argoproj.io/v1alpha1
   kind: AnalysisTemplate
   metadata: { name: error-ratio }
   spec:
     args: [{ name: hash }]
     metrics:
       - name: error-ratio
         initialDelay: 2m
         interval: 1m
         count: 30
         failureLimit: 2
         consecutiveErrorLimit: 3
         successCondition: len(result) > 0 && !isNaN(result[0]) && result[0] < 0.005
         provider:
           prometheus:
             address: http://prometheus.monitoring:9090
             query: |
               sum(rate(http_requests_total{pod_hash="{{args.hash}}",code=~"5.."}[5m]))
               / sum(rate(http_requests_total{pod_hash="{{args.hash}}"}[5m]))
   ```

6. **Shape the steps**: a tiny first step to catch crashes, one long step sized by the calculation, then fast promotion.
7. **Run in dry-run mode** (`dryRun` in the analysis spec) for several releases, and compare its verdicts with what really happened, before letting it abort.

## Decisions

- *Traffic too low for statistics*: use synthetic traffic against the canary, or do a manual gated rollout. Do not lower the threshold until something passes.
- *No traffic router*: weights are approximated by replica counts, so 5% needs at least 20 pods.
- *Worker or queue consumer*: weight has no meaning. Limit by replicas and measure failures per message.

## Pitfalls

- **`failureLimit` defaults to 0**, so a single bad sample aborts; `consecutiveErrorLimit` defaults to 4, so a wrong Prometheus address needs five failures to surface.
- **An inconclusive result pauses the rollout** rather than aborting. If nobody is alerted, a half-finished canary remains for days.
- **Errors with no series.** When the canary has had no 5xx yet, the numerator returns an empty vector and so does the ratio. Append `or on() vector(0)` to the numerator, and check request volume in a separate metric.
- **Cold starts look like regressions.** Empty caches and JIT warm-up raise early latency; that is the purpose of `initialDelay`.
- **Sticky sessions skew the sample.** The canary may see only new or only logged-out users.
- **Stable carries less load during the canary**, which can flatter or harm the comparison. A separate baseline of the same size as the canary, running the old version, removes this effect.

## Verify

- Deploy a build that returns 1% errors on purpose. It aborts within the calculated time.
- Deploy the *same* image as the current stable several times. It promotes each time; more than an occasional abort means thresholds are too tight.
- Stop Prometheus during a canary. The rollout does not promote.
- After an abort, stable serves 100% and an alert has reached the owner.

## References

- [Argo Rollouts analysis](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/)
- [Prometheus metrics provider](https://argo-rollouts.readthedocs.io/en/stable/analysis/prometheus/)
- [Canarying releases, Google SRE workbook](https://sre.google/workbook/canarying-releases/)
