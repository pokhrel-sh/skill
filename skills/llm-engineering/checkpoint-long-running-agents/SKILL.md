---
name: checkpoint-long-running-agents
description: Make agent runs survive crashes, deploys and pauses by persisting steps, resuming without repeating side effects, and pinning versions. Use when a restart loses hours of work, when resuming re-sends emails or re-runs nodes, when a run must wait days for input, or when choosing between a checkpointer, a durable workflow engine and a plain table.
license: MIT
metadata:
  subcategory: agents
  technologies: langgraph, temporal, postgresql
  stage: implement
  level: senior
  environment: backend service
  tools: python, sql client
  outputs: run state schema, resume procedure, crash tests
  related: execute-tool-calls-robustly, orchestrate-workflows-with-temporal, add-human-approval-gates, implement-context-compaction, implement-idempotency-keys
  version: '1.0'
  provenance: original
---

# Checkpoint long-running agents

End state: killing the process at any instant costs at most one step, and no external effect happens twice because of a resume.

## Workflow

1. **Define the state that must survive**: message history including opaque reasoning or compaction items, pending tool calls, budget spent, plan, artefact locations, and versions of prompt, tools and model. Open sockets, clients and file handles are rebuilt, never saved.
2. **Commit at the two dangerous moments**: after the model replies and before any tool runs, then after each tool result. The first commit stops a resume from asking the model again and getting *different* calls for effects that already happened.
3. **Record intent, act, record outcome.**

   ```sql
   CREATE TABLE agent_tool_call (
     run_id      uuid NOT NULL,
     call_id     text NOT NULL,
     tool        text NOT NULL,
     args        jsonb NOT NULL,
     status      text NOT NULL CHECK (status IN ('intended','done','failed','unknown')),
     result_ref  text,
     PRIMARY KEY (run_id, call_id)
   );
   ```

   On resume, `intended` without an outcome means unknown. Query the external system by idempotency key; do not re-execute blindly.
4. **Take a lease on the run** with expiry and a fencing token, so two workers cannot resume it at once after a slow shutdown.
5. **Snapshot the workspace too.** Conversation state that refers to files lost with the container is useless. Commit to a branch or upload an archive, and store its reference in the same checkpoint.
6. **Drain on deploy.** On SIGTERM finish the current step, checkpoint, release the lease, exit.
7. **Pin versions per run.** Old runs finish on the prompt and tool set they started with, or pass through an explicit migration.

## Decisions

| Need | Use |
|---|---|
| Minutes long, one service | A table like the one above |
| Graph-shaped agent already in LangGraph | Its Postgres checkpointer. `InMemorySaver` loses everything on restart |
| Days, timers, many external calls | A durable engine such as Temporal, with model and tool calls as activities |

Engine limits shape the design. Temporal ends a workflow at 51,200 events or 50 MB of history, so pass references to transcripts instead of the text, and continue as new periodically.

## Pitfalls

- **LangGraph restarts the interrupted node from its first line.** Code before `interrupt()` runs again on resume. Put side effects after it or in their own node.
- **Non-deterministic orchestration code in replay engines.** Reading the clock, random values or the model directly inside a workflow breaks replay.
- **Checkpoint growth.** Saving the full history on every step is quadratic. Append messages and store pointers, and set retention.
- **Expired context on resume.** After three days, tokens, prices and branch heads have moved. Insert a note with the elapsed time and re-read volatile facts first.

## Verify

- A test harness kills the worker after every persisted event in turn and resumes. Final state matches the uninterrupted run and a fake ticket API records each creation once.
- Start two resumers together; one is refused.
- Deploy a new prompt version while a run is paused, then resume it.

## References

- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [Temporal workflow execution limits](https://docs.temporal.io/workflow-execution/limits)
