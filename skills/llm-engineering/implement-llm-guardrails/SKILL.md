---
name: implement-llm-guardrails
description: Add input and output checks to an LLM product with chosen thresholds, streaming behaviour, failure modes and appeal paths. Use when a chatbot must stay on topic, block unsafe or non-compliant replies, or avoid promises it cannot keep, when filters block legitimate users, or when moderation doubles latency. Not for hostile instructions in retrieved content; see defend-against-prompt-injection.
license: MIT
metadata:
  subcategory: safety
  technologies: any
  stage: implement
  level: senior
  environment: backend service
  tools: python
  outputs: policy table, check pipeline, threshold report, monitoring
  related: defend-against-prompt-injection, protect-private-data-in-llm-apps, reduce-llm-latency, build-llm-judges, produce-reliable-structured-outputs
  version: '1.0'
  provenance: original
---

# Implement LLM guardrails

End state: every policy has an owner, a check, a measured error rate on your traffic, and a defined behaviour for violation, uncertainty and outage.

## Workflow

1. **Write policies as testable sentences** with three violating and three permitted near-miss examples each. "No medical advice" must say whether "how do I store this medicine" is allowed.
2. **Choose the cheapest sufficient check**: code (regex, allow-list, amount limit), then a small classifier, then a model judge. Facts your system owns, such as prices or refund eligibility, should be looked up and compared and never judged.
3. **Place it.** Input checks save money and stop obvious abuse. Output checks catch what matters, since harmless questions can produce bad answers. Action checks belong in the tool executor.
4. **Label 300 or more real messages** and draw the trade-off curve. Set the threshold from the cost of each error, per policy.
5. **Run input checks in parallel with generation**, and cancel generation on a hit, so that typical requests gain no latency.
6. **Decide the streaming policy.** Options: hold the first N tokens, check per sentence and release with a one-sentence lag, or buffer everything for high-risk routes. Text already shown cannot be recalled.
7. **Define the response**: rewrite, safe template, narrower answer, or hand to a person. Tell the user what they can do next.
8. **Log verdict, score, policy version and route**, sample both blocked and allowed traffic for review.

## Decisions

Base rates decide whether a check is usable. If 1% of messages violate, a classifier with 95% sensitivity and a 5% false-positive rate blocks about five innocent users for each violator (precision near 16%). Use such a check to *route* to a stronger one and not to block.

| On check outage | Choose |
|---|---|
| Child safety, regulated advice, payments | Fail closed with a clear message |
| Tone, topic, brand | Fail open, alert, review afterwards |

## Pitfalls

- **Stacked filters.** Five independent checks with 2% false positives each block nearly 10% of good traffic. Track the combined rate.
- **Keyword lists.** They block "kill the process" and pass a paraphrase. Keep them for exact things such as competitor names.
- **Checking a message alone.** "Yes, do that" is only a violation in context. Send recent turns to the classifier.
- **English-only evaluation.** Error rates in other languages can be several times worse. Report by language.
- **The refusal reveals the rule.** Detailed reasons help an attacker map thresholds. Be specific about alternatives and vague about scores.
- **Provider refusals unhandled.** They arrive as successful responses with a refusal marker or stop reason, and your code shows an empty bubble.
- **The rule placed only in the system prompt.** It reduces frequency. It does not satisfy a "must never".

## Verify

- Report precision, recall and combined false-block rate per policy and language on held-out traffic.
- Chaos test: make the classifier time out. Each route follows its declared failure mode.
- Shadow mode for at least a week before enforcement, with a review of everything that would have been blocked.
- p95 time to first visible token, before and after.

## References

- [OWASP improper output handling](https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/)
- [OpenAI safety best practices](https://developers.openai.com/api/docs/guides/safety-best-practices)
