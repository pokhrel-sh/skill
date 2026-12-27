---
name: reduce-llm-latency
description: Shorten the wait in LLM features by splitting time into queue, prefill, generation, tools and network, then attacking the largest part. Use when a chat takes seconds to start, when long answers crawl, when an agent spends minutes across many turns, or when p95 is far worse than the median. Not for tuning your own GPU servers; see serve-open-models-with-vllm.
license: MIT
metadata:
  subcategory: operations
  technologies: any
  stage: optimize
  level: mid
  environment: backend service
  tools: python, tracing
  outputs: latency breakdown, prioritised changes, p50 and p95 comparison
  related: use-prompt-caching-effectively, route-requests-between-models, serve-open-models-with-vllm, analyze-tail-latency, reduce-llm-inference-costs
  version: '1.0'
  provenance: original
---

# Reduce LLM latency

End state: a trace shows where each second goes, the metric users feel has improved at p95, and quality has been rechecked.

## Workflow

1. **Choose the metric by experience.** Chat: time to first *visible* token. Structured calls: time to last token. Agents: time to the finished task. With a reasoning model, the first streamed event may be hidden thinking, so measure in the client.
2. **Instrument spans**: pre-work (retrieval, guardrails), request to first byte, first byte to last, tools, post-processing. Record input, cached, reasoning and output tokens on each.
3. **Fit a simple model**: `latency = fixed + uncached_input / prefill_rate + output_tokens x inter_token_time`. Regress it on your logs. It tells you which term to attack and predicts the gain.
4. **Apply the matching lever:**

   | Largest term | Levers, in order |
   |---|---|
   | Your own pre-work | Run retrieval, safety and lookups in parallel; start speculatively and cancel |
   | Prefill | Cache the prefix, trim input |
   | Reasoning tokens | Lower effort for this route |
   | Output tokens | Shorter answers, terse schema keys, edits instead of rewrites |
   | Number of turns | Combine tools, request parallel calls, preload certain facts |
   | Queueing or limits | Higher tier, another region, smoother concurrency |

5. **Stream, and fix the path.** Proxies buffer: disable response buffering and compression for event streams (`X-Accel-Buffering: no` for nginx). Tokens arriving in bursts point here and not at the model.
6. **Show progress honestly**: the step being run, partial results, a cancel button that really aborts the upstream request.

## Decisions

- Halving output tokens roughly halves generation time. Halving *input* seldom matters once it is cached or small. Work on output first unless prompts are tens of thousands of tokens.
- A smaller model helps with inter-token time, though if it needs an additional turn the gain vanishes. Compare time to a *correct* result.
- Hedged requests (send a second after the p95 delay) cut tails for short idempotent calls. The cost is a few percent more traffic; never hedge calls that run tools with side effects.

## Pitfalls

- **Chaining small calls** such as classify, rewrite, answer, check. Each adds a round trip and a queue. Merge into one structured call, or run independent ones together.
- **Client retries hidden in the tail.** SDKs retry timeouts by default, so one slow request can take the timeout multiplied by the attempts. Log attempt counts.
- **Connection setup per request.** Reuse one client; a new TLS handshake per call adds round trips, worst across regions.
- **Benchmarking at night with one user.** Provider latency varies with time of day. Sample across a week.
- **Putting reasoning in a JSON field for a user-facing reply.** The visible part cannot start until that field ends.

## Verify

- p50 and p95 for the chosen metric, measured in the client and interleaving old and new, over at least several hundred requests.
- The evaluation suite is unchanged within its tolerance at the new settings.
- Pressing cancel stops upstream token usage; check the provider's usage and not just the interface.

## References

- [OpenAI latency optimisation](https://developers.openai.com/api/docs/guides/latency-optimization)
- [Anthropic effort parameter](https://platform.claude.com/docs/en/build-with-claude/effort)
