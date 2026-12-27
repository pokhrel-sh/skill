---
name: reduce-llm-inference-costs
description: Cut LLM API or serving spend by profiling tokens per completed task, then applying savings in order from free to quality-affecting. Use when the model bill jumped, when finance asks for cost per customer, when reasoning or tool output dominates usage, or when a cheaper model turned out to cost more. Not for cache mechanics; see use-prompt-caching-effectively.
license: MIT
metadata:
  subcategory: operations
  technologies: any
  stage: optimize
  level: mid
  environment: backend service
  tools: python, provider usage export
  outputs: cost profile, ranked savings plan, before and after measurements
  related: use-prompt-caching-effectively, route-requests-between-models, manage-agent-context-windows, reduce-llm-latency, model-infrastructure-unit-economics
  version: '1.0'
  provenance: original
---

# Reduce LLM inference costs

End state: cost per *completed task* is known by route, the largest contributors have been cut in order of risk, and quality on the evaluation set is unchanged.

## Workflow

1. **Attribute the bill.** Tag each call with route, tenant, prompt version and model. Sum four buckets priced separately: uncached input, cache writes, cached input, output including reasoning tokens. Reconcile with the provider's export; a gap means untagged callers.
2. **Find the shape.** A few routes usually dominate, and the dominant bucket names the lever:

   | Dominant bucket | Lever |
   |---|---|
   | Uncached input, repeated | Caching |
   | Uncached input, unique | Shorter retrieval, smaller tool results |
   | Cache writes | Unstable prefix, or caching things never reread |
   | Output text | Ask for less: ids not copies, diffs not files |
   | Reasoning | Lower the effort setting per route |

3. **Stop waste before trading quality**: retries that resend whole conversations, duplicate requests, abandoned streams that keep generating, evaluation jobs at full price, loops without a budget.
4. **Turn on caching**, then verify through usage fields.
5. **Move asynchronous work to batch.** OpenAI and Anthropic both discount it by 50% for completion within 24 hours. Anthropic's batch and cache discounts can combine, though hits are best effort.
6. **Shrink output.** It is typically several times dearer per token than input. Return labels and references; never let the model repeat its input.
7. **Only now trade quality**: lower reasoning effort on the current model first, then a smaller model for routes that pass evaluation, then routing.

## Decisions

Compute `cost per success = (cost per attempt x attempts + review cost) / success rate`. A model at a fifth of the price that needs three attempts and human checking on 15% of tasks can be the dearer one.

Self-hosting pays only when the GPU stays busy. Compare the hourly GPU price with tokens per hour at your *actual average* load, not at benchmark throughput, and add engineering time.

## Pitfalls

- **Quadratic conversations.** Each turn resends history, so a 60-turn session costs far more than twice a 30-turn one. Look at the tail of session length before the average prompt.
- **Token counts carried between models.** Tokenisers differ, so the same text can be a third more tokens on a new model, and a lower list price may not be a saving. Count with the provider's tool.
- **Tightening `max_tokens` to save money.** You pay for the truncated answer and then for the retry.
- **Removing few-shot examples that sat in a cached prefix.** They cost almost nothing there; dropping them may lengthen outputs.
- **Trusting list prices for tiers and long context.** Some models charge more beyond a prompt-length threshold.

## Verify

- A before and after table of cost per completed task, success rate and p95 latency for each changed route, over the same weekdays.
- Alerts exist on cost per task and on daily spend per tenant, with a hard cap that has been tested.
- The evaluation suite ran for each step separately, so a regression can be traced to one lever.

## References

- [OpenAI batch processing](https://developers.openai.com/api/docs/guides/batch)
- [Anthropic batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing)
- [Anthropic token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting)
