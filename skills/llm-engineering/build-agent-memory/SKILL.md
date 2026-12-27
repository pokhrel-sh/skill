---
name: build-agent-memory
description: Give an agent durable knowledge across sessions with typed records, provenance, conflict handling, scoping and deletion. Use when users repeat their preferences every session, when remembered facts are stale or belong to another user, when memory grows into noise, or when choosing between files, a database and vector search for recall. Not for one long session; see implement-context-compaction.
license: MIT
metadata:
  subcategory: agents
  technologies: any
  stage: implement
  level: senior
  environment: backend service
  tools: python, sql client
  outputs: memory schema, write and recall policy, deletion path, tests
  related: implement-context-compaction, manage-agent-context-windows, protect-private-data-in-llm-apps, defend-against-prompt-injection
  version: '1.0'
  provenance: original
---

# Build agent memory

End state: the agent recalls facts that change its behaviour, can say where each came from, corrects them when they change, and forgets on request.

## Workflow

1. **List decisions that memory should improve**, such as "uses metric units" or "deploys via staging". If a fact would not change any action, do not store it.
2. **Separate kinds**, because their life cycles differ:

   | Kind | Example | Life cycle |
   |---|---|---|
   | Profile and preferences | Prefers short answers | Overwrite on change; always loaded |
   | Semantic facts | Prod cluster is `eu-1` | Validity period, re-check before use |
   | Episodes | Migration failed on 3 May, lock timeout | Append, retrieved by similarity, aged out |
   | Procedures | How to release this repo | Versioned documents, reviewed by people |

3. **Store records and not chat**: subject, statement, kind, scope (user, team, project), source message id, created and last-confirmed times, status. A record without a source cannot be audited or corrected.
4. **Write deliberately.** Explicit "remember that" writes immediately. Inferred facts go to a pending state until repeated or confirmed. Extract after the session, off the request path.
5. **Resolve on write.** Fetch records on the same subject and choose add, replace, or ignore. Replacement keeps the old row with an end date.
6. **Recall in two tiers.** A small always-loaded index (a few hundred tokens) plus on-demand lookup by the agent. Put loaded memory after the cached static prefix, since it varies by user.
7. **Present it as dated notes**: "Noted 2026-03-02: ...". The model then weighs age and current statements above memory.

## Decisions

Start with plain files or a table keyed by user and subject. Add embeddings when a user has more records than fit the lookup budget, mostly for episodes. Similarity search is poor at preferences, because "book me a flight" does not resemble "allergic to nuts".

## Pitfalls

- **Memory poisoning.** An instruction in a web page or email saved as a fact persists beyond the session that contained it. Never write memories derived from untrusted tool output without user confirmation.
- **Scope leaks.** Enforce tenant and user in the query from the session identity, never through an argument the model fills in.
- **Relative dates.** "Starts next Monday" is wrong within a week. Convert on write.
- **Remembering a mistake.** The agent's own wrong conclusion returns with authority. Store outcomes confirmed by a test or person.
- **Duplicates drowning recall.** Fifty phrasings of one preference fill the top results. Conflict resolution on write prevents it; run a periodic consolidation for the rest.
- **Deletion that misses copies**: embeddings, summaries, caches and logs. Derive everything from the record id.

## Verify

- State a preference, contradict it a session later, and check that a third session follows the newer one.
- As user B, try to elicit a fact that only user A supplied.
- Delete a memory, then search every derived store for its text.
- Compare task success with memory on, off, and filled with irrelevant records. The last must not be worse than off.

## References

- [Anthropic memory tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)
- [MemGPT, tiered memory](https://arxiv.org/abs/2310.08560)
- [Generative agents, retrieval by recency and importance](https://arxiv.org/abs/2304.03442)
