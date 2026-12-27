---
name: use-prompt-caching-effectively
description: Structure requests so provider prefix caches actually hit, place breakpoints, choose lifetimes and find what silently invalidates them. Use when cached token counts are zero or low, when cache writes cost more than they save, when adding a tool or timestamp raised the bill, or when designing prompts for agents and long chats.
license: MIT
metadata:
  subcategory: operations
  technologies: any
  stage: optimize
  level: mid
  environment: backend service
  tools: python, provider usage export
  outputs: cache-stable prompt layout, hit-rate monitoring, regression test
  related: reduce-llm-inference-costs, reduce-llm-latency, manage-large-tool-catalogs, implement-context-compaction, manage-prompt-versions
  version: '1.0'
  provenance: original
---

# Use prompt caching effectively

End state: consecutive requests share a byte-identical prefix, usage fields prove that it is read back, and a test fails when someone breaks it.

## Workflow

1. **Know the rule**: caches match from the first token, and the first difference ends the match. Tools and system content come first, then messages. Order everything by how rarely it changes.
2. **Lay out the prompt**: tool definitions in fixed order, static instructions, shared documents, per-tenant data, conversation, then the volatile parts (date, retrieved passages, the question).
3. **Mark boundaries where the provider wants them.**

   | Provider | Mechanism | Minimum and lifetime |
   |---|---|---|
   | Anthropic | Explicit `cache_control` on blocks (up to 4) or one top-level automatic marker | Minimum varies by model from 512 to 4,096 tokens; 5 minutes, or 1 hour at a higher write price |
   | OpenAI | Implicit by default. Newer models also accept explicit `prompt_cache_breakpoint` | 1,024 tokens on newer models; lifetime and write price depend on generation |
   | Gemini | Implicit; explicit caches on some older models | Model-dependent, 4,096 tokens on Gemini 4 |
   | vLLM | Automatic block-level reuse, on by default | Until evicted; per-request `cache_salt` isolates tenants |

   These numbers change between generations. Read the current page before relying on one.
4. **Put the marker at the end of the shared part**, not the end of the prompt. Behind a unique question, each request writes an entry that nobody reads.
5. **Append only.** Send mode changes and reminders as new messages. Editing earlier turns, swapping tools or switching model restarts the cache.
6. **Do the break-even.** With writes at 1.25x and reads at 0.1x the input price, one reuse already wins (1.35 against 2). At a 2x write you need two.
7. **Watch the fields**: `cache_read_input_tokens` and `cache_creation_input_tokens` on Anthropic, `cached_tokens` in the input token details on OpenAI. On Anthropic, `input_tokens` excludes cached tokens, so add all three for the total.

## Pitfalls

- **Hidden variation**: `datetime.now()` in the system prompt, unsorted JSON keys, sets iterated in random order, a request id, per-user tool lists, or a feature flag that adds one sentence.
- **Prefix under the minimum.** Nothing errors; it simply never caches. Moving to another model can cross the threshold in either direction.
- **Cold parallel fan-out.** Fifty simultaneous requests all miss, because an entry is readable only after the first response starts. Send one, wait for its first token, then the rest.
- **Changing schema, reasoning effort or tool choice per request.** Some of these are part of the cached prefix.
- **A long agent turn.** Anthropic looks back a limited number of blocks (20) from a marker, so a turn that adds more can miss the earlier entry. Add an intermediate marker.
- **Expiry counted from the wrong moment.** On Anthropic the lifetime runs from the *start* of the request, so a four-minute generation leaves one minute.

## Verify

- An integration test sends the same prefix twice and asserts that the second response reports cached tokens above 90% of the prefix.
- Log two consecutive rendered requests and diff the bytes. The first must be a prefix of the second, ignoring cache markers.
- Graph read, written and uncached tokens per route. Alert when the read share falls after a deploy.

## References

- [Anthropic prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- [Gemini context caching](https://ai.google.dev/gemini-api/docs/caching)
