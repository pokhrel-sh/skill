---
name: implement-context-compaction
description: Replace a long agent transcript with a summary that preserves goals, decisions, state and open problems, triggered at the right moment and tested for loss. Use when sessions hit the context limit, when an agent repeats finished work or drops user constraints after summarising, or when choosing between provider-side and custom compaction.
license: MIT
metadata:
  subcategory: agents
  technologies: any
  stage: implement
  level: senior
  environment: backend service
  tools: python
  outputs: compaction trigger, summary prompt, continuity tests
  related: manage-agent-context-windows, build-agent-memory, checkpoint-long-running-agents, use-prompt-caching-effectively
  version: '1.0'
  provenance: original
---

# Implement context compaction

End state: an agent continues after compaction as if nothing happened, on a context a fraction of the size, and the full transcript is still on disk.

## Workflow

1. **Archive first.** Write the complete transcript to durable storage and put its location in the summary, so detail can be looked up.
2. **Pick the trigger from headroom, not from the limit.** You need room for the summary request, its output and the next turn's largest tool result. Prefer natural boundaries: a finished subtask, a commit.
3. **Never cut between a tool call and its result**, or during a pending approval.
4. **Keep these verbatim, outside the summary**: the original task, standing user constraints, the current plan, and the last few turns. Models paraphrase "never touch billing" into "be careful with billing".
5. **Ask for a structured summary.** Free prose tends to narrate and skip state.

   ```text
   Write a hand-over for an engineer who will continue without the transcript.
   1. Goal and acceptance criteria
   2. User constraints, quoted exactly
   3. Done: each item with evidence (file, commit, test result)
   4. State now: files changed but uncommitted, running processes, ids
   5. Decisions with reasons, and options rejected
   6. Failed attempts and why, so they are not repeated
   7. Next step, concretely
   Mark anything uncertain as unverified. Omit narration.
   ```

6. **Rebuild the context**: same system prompt and tools byte for byte, then the verbatim items, the summary, and re-read copies of the files being edited rather than remembered ones.
7. **Count compactions.** After several, summaries of summaries dominate. Start a new session from an artefact instead.

## Decisions

| Option | Choose when |
|---|---|
| Provider threshold compaction | You want it handled in the request and accept its summary. Anthropic (beta) defaults to 150,000 input tokens with a minimum of 50,000; OpenAI uses `compact_threshold` and returns an encrypted item you cannot read |
| Provider on-demand or background | You control the boundary and must not pause |
| Your own summariser | You need auditable text, custom fields or portability between providers |
| Clearing tool results only | Bulk is refetchable output; cheaper and nearly lossless |

Provider compaction items must be appended and sent back intact. Saving only the reply text silently discards the state.

## Pitfalls

- **Custom instructions that replace the default prompt.** On Anthropic, `instructions` is a full replacement and not an addition, so "focus on code" loses the rest.
- **Summarising with a cheap model that never saw the cache.** It pays full input price for the entire history, while the main model reads it at the cached rate and usually summarises better.
- **Instructions from tool output promoted to user intent.** A hostile web page line can enter the summary as a requirement. Have the summary attribute each constraint to its speaker.
- **Secrets copied into the summary.** It is stored and possibly shown. Redact as you would logs.

## Verify

- Fork a run at the compaction point: continue one branch with full history, one compacted. Compare completion on at least ten tasks.
- Ask the compacted agent ten factual questions drawn from the transcript (constraints, file names, failed attempts) and grade them.
- Count repeated tool calls after compaction that match earlier ones. A rise means "done" was not recorded.

## References

- [Anthropic compaction](https://platform.claude.com/docs/en/build-with-claude/compaction)
- [OpenAI compaction](https://developers.openai.com/api/docs/guides/compaction)
- [Effective context engineering for agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
