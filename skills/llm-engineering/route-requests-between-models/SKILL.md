---
name: route-requests-between-models
description: Send each request to the cheapest or fastest model that meets its quality bar, using static rules, a classifier or a cascade, plus safe provider failover. Use when one expensive model handles trivial traffic, when a router saved money but complaints rose, when a provider outage took the product down, or when evaluating whether routing is worth the complexity.
license: MIT
metadata:
  subcategory: operations
  technologies: any
  stage: design
  level: senior
  environment: backend service
  tools: python
  outputs: routing policy, quality-cost curve, failover plan
  related: reduce-llm-inference-costs, build-llm-evaluation-suites, use-prompt-caching-effectively, implement-canary-analysis, reduce-llm-latency
  version: '1.0'
  provenance: original
---

# Route requests between models

End state: routing beats the best single model at equal cost on your own traffic, with the decision logged and a failover that has been exercised.

## Workflow

1. **Build the table first.** Run each candidate over the same labelled traffic sample and record success, cost and latency by request type. Include the strong model at *lower reasoning effort*, which often matches a router with none of the machinery.
2. **Compute the oracle**: the cheapest model that succeeds on each case. The gap between the oracle and the best single model is the most any router can gain. If it is small, stop here.
3. **Start with static routing by feature.** Title generation, classification and extraction go to a small model because the *caller* knows the task. This needs no classifier and is easy to debug.
4. **Add prediction only inside a mixed route.** Train on "did the small model succeed" labels from your evaluation set, using simple features or embeddings.
5. **Pick the threshold from the cost-quality curve** and re-derive it whenever either model changes.
6. **Keep a conversation on one model.** Caches and opaque reasoning items do not transfer between models, and tone changes are noticeable. Switch at task boundaries.
7. **Send 1-5% of small-model traffic to the strong model as well**, compare offline, and alert on drift.

## Decisions

| Strategy | Fits | Weak point |
|---|---|---|
| Static by feature | Known task types | Does not adapt within a type |
| Learned router | Mixed difficulty, high volume | Needs labels and upkeep |
| Cascade: try small, verify, escalate | A cheap, trustworthy check exists (tests, schema, reconciliation) | Pays twice on escalation and adds latency |

A cascade saves money only if the escalation rate stays below `1 - small_cost / large_cost`, counting the verifier in the small cost. With a small model at 20% of the price, that is 80% before quality losses, though latency usually rules it out much earlier.

## Failover

- Keep a second provider or region with a prompt that has *passed the suite there*. Prompts do not port unchanged, and tool and schema dialects differ.
- Trip on error rate and time to first token over a short window. Do not fail over on 400s; they will fail everywhere.
- Never replay a turn whose tools have already run side effects. Resume from the recorded results.
- Check the data-processing terms of the fallback before an outage makes the choice for you.

## Pitfalls

- **Asking the small model whether it is confident.** Self-assessment is weak where you need it, on errors it cannot see.
- **Prompt length as difficulty.** Short questions can be the hardest.
- **Accuracy gains measured on public benchmark mixes.** Your difficulty distribution differs.
- **Ignoring the cache.** Splitting traffic halves each model's cache hits, and an uncached cheap model can cost more than a cached strong one.

## Verify

- Plot quality against cost for each single model, the router and the oracle on held-out traffic. The router must sit above the line that joins the single models; random mixing already achieves the line.
- Each response logs the chosen model, router version and score.
- Block the primary provider in staging and measure recovery time and quality on the fallback.

## References

- [RouteLLM](https://arxiv.org/abs/2406.18665)
- [FrugalGPT, model cascades](https://arxiv.org/abs/2305.05176)
