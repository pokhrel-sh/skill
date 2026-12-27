---
name: use-engineering-metrics-responsibly
description: Choose a few team-level engineering metrics tied to a decision, define them precisely, pair each with a counter-metric and set a removal date. Use when leadership wants a productivity dashboard, DORA numbers look good while engineers complain, commits or lines of code are being counted per person, or a target has begun to distort behaviour.
license: MIT
metadata:
  subcategory: organization
  technologies: any
  stage: operate
  level: staff
  environment: any
  tools: none
  outputs: metric charter, baseline, misuse policy
  related: prioritize-technical-debt, define-slis-and-slos, speed-up-ci-pipelines, structure-reviewable-pull-requests, design-dashboards-for-decisions
  version: '1.0'
  provenance: original
---

# Use engineering metrics responsibly

End state: three to five measures, each answering a question somebody will act upon, with written definitions and a promise about what they will never be used for.

## Discover

- Ask the requester, "What will you do differently if this is high, and if it is low?" With no answer there is nothing to measure. "Rank people" is an answer that you should decline, offering team-level constraints instead.
- Interview five engineers: "Where did you lose time last week?" Their list shows which system measure to begin with.
- Check whether the source data can bear it: deploy records with commit SHAs, incidents linked to deployments, consistent ticket states.

## Workflow

1. **Write a charter for each metric before querying:**

   ```text
   Question: is waiting for review our main delay?
   Metric: hours from "ready for review" to first human review, p50 and p85, weekly, per team
   Excludes: bots, drafts, changes merged without review (counted separately)
   Counter-metric: change fail rate; review comments per 100 lines
   Decision: if p85 > 24 h for 4 weeks, trial a review rota
   Easy way to game it: approve without reading
   Never used for: individual assessment, comparing teams
   Remove on: 1 December unless renewed
   ```

2. **For delivery, start from DORA's current five:** change lead time, deployment frequency and failed deployment recovery time for throughput; change fail rate and deployment rework rate for instability. Older dashboards show four, and often a general "MTTR" that mixes in incidents unrelated to a deployment.
3. **Settle the definitional traps.** Lead time runs from commit to production. Squash merging rewrites the commit time to the merge, so the period in review disappears; read the original commits from the pull request.
4. **Add at least one perceptual measure,** for instance a quarterly three-question survey on delivery ease. Telemetry misses confusing requirements, fear of deploying, and abandoned attempts.
5. **Report distributions.** One 60-day change among nineteen two-day changes gives a mean of 4.9 days and a median of 2. Both facts matter, and the mean alone describes neither.
6. **Baseline for 6-8 weeks before intervening.** Mark holidays, freezes and reorganisations on the chart.
7. **Let the team see and annotate the data before management does.**
8. **Review at the removal date:** which decision did it change? If none, delete it.

## Decisions

| Request | Offer |
|---|---|
| Commits, lines or tickets per engineer | Flow delays by stage, for the team |
| Compare teams on deployment frequency | Each team's own trend; mobile and backend release differently |
| "Are AI tools paying off?" | Lead time, rework and survey for the same team before and after, not lines generated |
| One productivity score | A small set in tension; a composite hides what moved |

## Pitfalls

- **Targets on the measure itself.** "Deploy daily" yields split and empty deployments. Set targets on the constraint you will remove.
- **Small numbers.** Two failures in five deployments is 40%, and one fewer is 20%. Below about 20 events per period, list the events instead.
- **Private use of a public metric.** One citation in a performance review ends honest data. Restrict individual-level access technically.
- **Buying the dashboard first.** The tool's defaults then become your definitions.

## Verify

- Recompute one week by hand from raw pull requests and deployments; it matches the chart.
- Two people reading the charter write queries that return the same value.
- When a metric improves, its counter-metric has not worsened and engineers report the same direction.
- Each quarter, name one decision per metric, or remove it.

## References

- [DORA software delivery metrics and pitfalls](https://dora.dev/guides/dora-metrics/)
- [Software Engineering at Google: measuring engineering productivity](https://abseil.io/resources/swe-book/html/ch07.html)
