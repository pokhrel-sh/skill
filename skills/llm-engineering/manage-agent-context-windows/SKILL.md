---
name: manage-agent-context-windows
description: Decide what enters, stays in and leaves an agent's context, using budgets per source, offloading to files, just-in-time loading and tool-result clearing. Use when an agent forgets earlier constraints, slows as sessions grow, hits context length errors, or drowns in logs and file dumps. Not for summarising history once it is full; see implement-context-compaction.
license: MIT
metadata:
  subcategory: agents
  technologies: any
  stage: optimize
  level: senior
  environment: any
  tools: token counter
  outputs: context budget, offloading rules, clearing policy
  related: implement-context-compaction, build-agent-memory, use-prompt-caching-effectively, manage-large-tool-catalogs, orchestrate-multi-agent-systems
  version: '1.0'
  provenance: original
---

# Manage agent context windows

End state: at any turn you can say what occupies the window and why, and the largest consumer is evidence for the current step rather than leftovers.

## Workflow

1. **Profile real sessions.** Tokenise by source at turns 5, 20 and the last: system, tool definitions, user text, assistant text, tool results by tool. Tool results are usually the bulk, concentrated in one or two tools.
2. **Fix it at the source.** Make the test runner print failures only, give file reads line ranges, page search results. This beats any later clean-up because the tokens never arrive.
3. **Offload large outputs.** Above a threshold, for example 5k tokens, save to a file and return the path, size, a preview and how to query it. The model can `grep` a file; it cannot un-read a dump.
4. **Load just in time.** Keep identifiers (paths, URLs, query names) in context and fetch bodies when needed. Preload only what nearly every session uses.
5. **Clear old tool results in batches.** Keep the call and replace its result with a stub naming how to get it back. Do it rarely and in bulk, since each clearing rewrites the prefix and forces a cache write.
6. **Restate what must not be lost.** Goal, constraints and current plan live in a file or note the agent rereads and are re-appended after any reduction. Middle positions are recalled worst.
7. **Send exploration elsewhere.** A sub-agent that reads forty files returns one paragraph.

## Decisions

| Situation | Technique |
|---|---|
| Results can be refetched cheaply | Clear them |
| Results are expensive or change over time | Offload to a file, then clear |
| Decisions and rationale scattered in dialogue | Compaction |
| Facts useful in future sessions | Memory store |
| Phase boundary, such as plan finished | Start a fresh context from a written hand-over |

Anthropic's server-side clearing (`clear_tool_uses_20250919`, beta) triggers at 100,000 input tokens and keeps the 3 most recent tool uses by default. Set `clear_at_least` so a clearing that would save little does not cost you the cache.

## Pitfalls

- **"The window is a million tokens, so it fits."** Quality on multi-fact recall declines well before the limit, and every turn pays for the whole prefix. Set a working ceiling from your own measurements.
- **Trimming the oldest messages.** That deletes the task statement first. It can also orphan a tool result from its call, which the API rejects.
- **History edits on reasoning models.** Several current models discard or reject reasoning whose preceding history changed. Check the provider's rules and prefer append-only designs with explicit compaction points.
- **Counting with the wrong tokenizer.** `tiktoken` counts are for OpenAI models. Use each provider's counting endpoint.
- **Clearing the evidence for work in progress.** Exclude tools whose output the agent is still editing against.

## Verify

- Plant a constraint at turn 2 and test it at turn 60 after a clearing event.
- Plot tokens per turn: it should look like a sawtooth under the ceiling, not a ramp.
- Success rate on long tasks holds or improves while tokens per completed task fall. If refetches spike, clearing is too eager.

## References

- [Effective context engineering for agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- [Context editing](https://platform.claude.com/docs/en/build-with-claude/context-editing)
- [Lost in the middle](https://arxiv.org/abs/2307.03172)
