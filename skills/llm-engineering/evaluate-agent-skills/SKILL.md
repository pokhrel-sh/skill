---
name: evaluate-agent-skills
description: Measure whether an agent skill triggers when it should and makes results better than having no skill, using labelled queries, paired runs and cost accounting. Use when deciding whether to ship or keep a skill, when a description edit might have broken triggering, when a skill library has grown and entries compete, or after a model upgrade may have made a skill redundant. Not for writing the skill; see author-agent-skills.
license: MIT
metadata:
  subcategory: mcp-and-skills
  technologies: agent-skills
  stage: test
  level: senior
  environment: ci
  tools: bash, jq
  outputs: trigger query set, output evals, with and without comparison
  related: author-agent-skills, build-llm-evaluation-suites, evaluate-agents-end-to-end, build-llm-judges
  version: '1.0'
  provenance: original
---

# Evaluate agent skills

Two questions with separate data sets: does it load at the right time, and does it help once loaded? A skill can pass either and fail the other.

## Workflow

**Triggering**

1. Write about 20 queries: 8-10 that should load the skill and 8-10 near misses that share vocabulary but need something else. "Write a haiku" is a useless negative for a database skill; "explain this query plan" is a good one for a migration skill.
2. Phrase them as users do, with typos, paths and missing context, and without the skill's name.
3. Run each three times with the *whole* library installed, since siblings compete. Count a query as triggered at a rate of 0.5 or more.
4. Split 60/40. Edit the description against the larger part only, and choose the version that does best on the held-out part.

**Output**

5. Begin with two or three realistic tasks, input files included. Run each with the skill and without it (or with the previous version), every run in a clean session and workspace.
6. Read the first outputs, *then* write assertions. Prefer ones a script can check.
7. Record pass rate, tokens and duration for both arms, and decide on the difference.

One client-specific trigger check, for Claude Code, scans the event stream for a call to the `Skill` tool:

```bash
claude -p "$QUERY" --output-format stream-json --verbose \
  | jq -r 'select(.type == "assistant") | .message.content[]?
           | select(.type == "tool_use" and .name == "Skill") | .input.skill'
```

## Decisions

| With skill versus without | Action |
|---|---|
| Better, at similar cost | Ship |
| Same pass rate, more tokens | Cut the body down, or retire the skill |
| Better on one assertion only | Reduce the skill to the part that earned it |
| Worse | Read transcripts for an over-strict step or stale command |
| Both arms pass everything | The tasks are too easy to show anything; make them harder |

## Pitfalls

- **Forcing the skill by name in output evals, then claiming it works in practice.** Report trigger rate and forced-use benefit separately.
- **Contaminated baselines.** The "without" arm must not find the skill in a parent directory, user-level folder or earlier conversation.
- **Trivial requests as positives.** Agents often skip skills for one-step work they can already do. That is not a description fault.
- **Fixing misses by pasting the failed query's words** into the description. It overfits; name the wider intent instead.
- **Assertions that restate the skill** ("uses the template in section 2") reward obedience over results.
- **Judges who know which arm they are reading.** Hide labels and randomise order.

## Verify

- Swap the description for an unrelated one. Positive trigger rate should collapse; if not, the detector is wrong.
- Compare an arm with itself. The measured difference should be near zero, which also shows how much noise three runs leave.
- Spot-check five transcripts per arm to confirm the skill file was really opened, or absent.
- Results record model, client version, skill commit and the installed skill list, and are rerun when any of them changes.

## References

- [Evaluating skill output quality](https://agentskills.io/skill-creation/evaluating-skills)
- [Optimizing skill descriptions](https://agentskills.io/skill-creation/optimizing-descriptions)
- [Agent Skills specification](https://agentskills.io/specification)
