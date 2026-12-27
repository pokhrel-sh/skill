---
name: design-agent-loops
description: Structure the model-tool-observe cycle with explicit termination, budgets, progress checks and a stated finish contract. Use when an agent runs forever, repeats the same call, stops before the work is done, claims success without evidence, or when writing a loop by hand instead of using a framework. Not for choosing whether an agent is needed; see decide-between-workflow-and-agent.
license: MIT
metadata:
  subcategory: agents
  technologies: any
  stage: design
  level: senior
  environment: backend service
  tools: python
  outputs: loop state machine, budget policy, termination tests
  related: execute-tool-calls-robustly, decide-between-workflow-and-agent, manage-agent-context-windows, make-autonomous-agents-reliable, checkpoint-long-running-agents
  version: '1.0'
  provenance: original
---

# Design agent loops

End state: a loop in which every exit is one of a few named outcomes, the budget is enforced outside the model, and "finished" is something your code can check.

## Workflow

1. **Name the exits**: `completed`, `needs_input`, `blocked`, `budget_exhausted`, `cancelled`, `failed`. Callers handle each. A bare string return hides four of them.
2. **Drive on stop reasons, exhaustively.** Tool calls continue the loop; a normal end is a *claim* of completion; a token limit means the turn is incomplete; a refusal ends it; provider pause states mean resend unchanged. Treat an unknown value as an error, because the default branch usually means "done".
3. **Verify the claim before accepting it.** Run the check that defines success: tests, a query, a file's existence. On failure feed the evidence back and continue, with a cap on such rounds.
4. **Enforce budgets in code**: turns, wall-clock, tokens or money, and writes. Tell the model the remaining budget at coarse intervals so it can wrap up, but never rely on it to stop.
5. **Reserve the last slice.** At about 90% of the budget, remove tools and ask for a hand-over: what is done, what is not, where the artefacts are. A hard cut wastes everything spent.
6. **Detect lack of progress.** Hash tool name plus normalised arguments plus result; three identical triples means stuck. Also catch alternation (A, B, A, B) with a window of six.
7. **Persist after every step**, with the assistant message stored before its tools run.

```text
while budget.ok():
    msg = model(history); save(msg)
    if msg.truncated:   raise_limit_once(); continue
    if msg.refused:     return FAILED(msg)
    if msg.tool_calls:  history += run(msg.tool_calls); check_progress(); continue
    if verify(goal):    return COMPLETED
    history += evidence_of_failure
return wrap_up(BUDGET_EXHAUSTED)
```

## Decisions

| Stuck because | Intervention |
|---|---|
| Same failing call | Return the earlier error plus "this was tried twice; change approach" |
| Tool gives no usable signal | Fix the tool's message; prompting will not help |
| Goal is ambiguous | Exit `needs_input` with one specific question |
| Context is crowded with stale output | Clear or compact, then restate the goal |

## Pitfalls

- **A low turn cap as the safety mechanism.** Legitimate long tasks die at turn 25 while an expensive bad one finishes in 10. Cap money and time, and set turns high.
- **Ending when the reply contains no tool call.** Models sometimes write "Next I will run the tests" and stop. The verification step catches this.
- **Injected reminders that are later deleted.** Editing history breaks prompt caching and, on some current models, invalidates preserved reasoning. Append only.
- **Losing reasoning items between tool turns.** Several providers require them to be passed back unmodified; dropping them lowers quality without an error.
- **User messages during a run.** Decide whether they interrupt, queue or are folded into the next turn. Undefined behaviour here looks like the agent ignoring people.

## Verify

- Script a fake model that always calls the same tool, one that never stops, one that truncates, and one that claims success falsely. Each reaches the intended exit.
- Every production run logs its exit name, turns and cost. Review the distribution weekly; growth in `budget_exhausted` is an early quality signal.

## References

- [Building effective agents](https://www.anthropic.com/research/building-effective-agents)
- [Handling stop reasons](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- [Keep the prefix unchanged (OpenAI)](https://developers.openai.com/api/docs/guides/keep-prefix-unchanged)
