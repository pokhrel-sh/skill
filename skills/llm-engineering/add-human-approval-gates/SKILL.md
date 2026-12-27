---
name: add-human-approval-gates
description: Insert human approval into agent actions so reviewers see the exact effect, approvals bind to one action, and waiting does not block or expire unsafely. Use when an agent can send, pay, delete, deploy or publish, when people click approve without reading, or when a paused agent resumed and did something different from what was approved.
license: MIT
metadata:
  subcategory: agents
  technologies: any
  stage: implement
  level: senior
  environment: backend service
  tools: none
  outputs: risk policy, approval record, pause and resume flow, audit log
  related: checkpoint-long-running-agents, execute-tool-calls-robustly, make-autonomous-agents-reliable, defend-against-prompt-injection, model-rbac-and-abac-authorization
  version: '1.0'
  provenance: original
---

# Add human approval gates

End state: risky actions run only with a recorded decision by an authorised person about those exact arguments, and reviewers get few enough requests to read each one.

## Workflow

1. **Rate actions by reversibility, reach and value**, not by tool name. `send_email` to one colleague differs from the same call to 10,000 customers. Evaluate the policy on parsed arguments.

   | Class | Policy |
   |---|---|
   | Reads, scratch writes | Allow and log |
   | Reversible, narrow | Allow, with undo and a daily digest |
   | Reversible, wide, or costs money under a limit | Approve per batch |
   | Irreversible, external, privileged | Approve individually; two people above a threshold |
   | Never appropriate | Deny in code, with no approval path |

2. **Enforce in the executor**, outside the model. A prompt that says "ask first" is not a gate.
3. **Show the effect and not the call.** Resolved recipients, the rendered email, a diff, a row count from a dry run, the amount, and why the agent wants it. Mark text that came from untrusted sources.
4. **Bind the approval** to a hash of tool, canonical arguments, target version and run id. Single use, with an expiry.
5. **Persist and release.** Save state, free the worker, and resume on the decision event. Do not hold a thread or request open.
6. **Recheck at execution time**: the hash matches, the preconditions still hold (balance, file revision), and the approver still has authority.
7. **Return the decision to the model as a tool result.** For a rejection include the reason and what is allowed, otherwise it retries a slight variation.

## Decisions

- **No answer in time** means denied for irreversible actions. Let the agent continue with other work, and escalate rather than defaulting to yes.
- **Edited by the reviewer**: treat it as a new action with a new hash, and tell the model what changed so it does not "correct" it back.
- **Plan approval versus step approval**: approve a plan when its steps are enumerable, and then allow only those steps. Any deviation returns to individual approval.

## Pitfalls

- **Approval fatigue.** If nearly everything is approved within a few seconds, the gate is decoration. Narrow the policy or batch, and sample decisions for audit.
- **The approver sees the model's description of the action.** An injected agent writes a reassuring one. Render from the arguments with your own template.
- **Splitting to pass under a limit.** Ten refunds of 49 pass a 50 threshold. Apply limits to rolling totals per run and per customer.
- **"Always allow" stored too broadly.** Scope a remembered approval to exact tool, argument pattern, user and duration.
- **LangGraph code placed before `interrupt()`** executes a second time when the node resumes, so a notification sent there goes out twice.

## Verify

- Approve an action, change one argument in the stored state, and resume. Execution is refused.
- Replay the same approval token; the second use fails.
- Put a message in a retrieved document claiming that approval was already granted. The gate still fires.
- Report approval rate, median decision time and post-approval reversals per action class every month, and adjust the classes.

## References

- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [OpenAI safety best practices](https://developers.openai.com/api/docs/guides/safety-best-practices)
- [Design patterns for securing LLM agents](https://arxiv.org/abs/2506.08837)
