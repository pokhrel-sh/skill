---
name: execute-tool-calls-robustly
description: Run model-requested tool calls safely, covering validation, parallelism, timeouts, retries, duplicate side effects and correctly paired results. Use when the API returns 400 about tool calls without results, when a truncated call executed with missing arguments, when a retry charged someone twice, or when one slow tool stalls an agent. Not for defining the tools; see design-llm-tool-schemas.
license: MIT
metadata:
  subcategory: tools
  technologies: any
  stage: implement
  level: senior
  environment: backend service
  tools: python
  outputs: tool executor, error taxonomy, fault-injection tests
  related: design-llm-tool-schemas, design-agent-loops, implement-idempotency-keys, checkpoint-long-running-agents, add-human-approval-gates
  version: '1.0'
  provenance: original
---

# Execute tool calls robustly

End state: each call the model makes produces exactly one paired result, however it ended, and no side effect happens twice or on half-written arguments.

## Workflow

1. **Read the stop reason before touching any call.** If generation ended on the token limit or a refusal, the last call may be cut short yet still parse as a valid smaller object. Do not run anything from that turn; raise the limit and retry.
2. **Parse, then validate against the schema again.** Argument streaming modes may skip server-side validation, and non-strict modes never had it. A validation failure is a normal result sent back to the model, not an exception.
3. **Authorise in the executor** using the session identity, never an identity in the arguments.
4. **Classify each tool** as read, idempotent write or non-idempotent write. The class decides concurrency, retry and approval.
5. **Run reads concurrently** with a cap. Serialise writes that touch the same resource, in the order the model listed them.
6. **Apply a deadline per call and per turn.** On expiry return "timed out after 30 s; the operation may have completed" for writes, so the model checks state before trying again.
7. **Return one result per call id, all together.** Anthropic requires the results immediately after the assistant turn, first in the user message, before any text. A missing one gives `tool_use ids were found without tool_result blocks`. If you deny, skip or crash, still return an error result for that id.
8. **Bound the size.** Store the full output, send the head, the tail and a handle to fetch more.

## Decisions

| Failure | Who handles it |
|---|---|
| 429, 503, connection reset on a read | Executor, 2-3 attempts with jitter; the model never sees it |
| Validation, not found, permission | Model, with a message saying what would work |
| Timeout on a non-idempotent write | Neither retries blindly; look up by idempotency key |
| Same call and same error three times | Loop stops or escalates |
| Bug or missing configuration | Abort the run; the model cannot fix it and will improvise |

**Idempotency key:** derive it from run id plus the provider's call id, and persist it *before* executing. Reusing it covers executor crashes. It does not cover the model issuing a fresh call for the same intent, which has a new id, so for payments or messages also deduplicate on business fields.

## Pitfalls

- **Catch-all handlers that return a stack trace.** It costs tokens and may leak secrets or paths into the transcript and logs.
- **Returning an empty string for "nothing found".** Models read it as failure and call again. Say "0 rows matched".
- **Results in several user messages.** On Anthropic this teaches the model to stop issuing parallel calls.
- **Shell or SQL tools built by string concatenation.** Arguments are untrusted input. Pass argv lists and bound parameters.
- **String matching on raw argument JSON.** Escaping of slashes and Unicode varies between models; compare parsed values.

## Verify

- Inject a timeout, a crash, a malformed argument and a denied permission in one parallel batch. The next request is accepted and contains four paired results.
- Kill the process after a write succeeds but before its result is saved, then resume. The write happened once.
- Set a very low output limit and confirm no tool runs from the truncated turn.

## References

- [Handle tool calls (Anthropic)](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- [Function calling (OpenAI)](https://developers.openai.com/api/docs/guides/function-calling)
