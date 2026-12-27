---
name: author-agent-skills
description: Write a SKILL.md package that an AI agent finds at the right moment and that improves its work, using the open Agent Skills format. Use when turning a team procedure or repeated correction into a reusable skill, when a skill never triggers or triggers on unrelated work, when it is a wall of advice the model already knew, or when its files are never opened. Not for measuring a finished skill; see evaluate-agent-skills.
license: MIT
metadata:
  subcategory: mcp-and-skills
  technologies: agent-skills
  stage: implement
  level: mid
  environment: any
  tools: skills-ref
  outputs: skill directory with SKILL.md, optional references and scripts
  related: evaluate-agent-skills, engineer-prompts-against-test-cases, manage-agent-context-windows
  version: '1.0'
  provenance: original
---

# Author agent skills

## Workflow

1. **Do the task with the agent first, without a skill.** Write down each correction you make. Those corrections are the content; anything it got right unaided is padding.
2. **Fix the scope to one job** with a recognisable end state. If the description needs "and also", split it.
3. **Write the description before the body.** It is all the agent sees when choosing, at roughly 100 tokens per installed skill. State what it does, then "Use when" with the words, file types and error text users bring, then what it is not for.
4. **Write the body as instructions to a capable colleague new to this project.** Give a default instead of a menu, and a reason wherever a rule looks odd, so the agent can judge exceptions.
5. **Match strictness to fragility.** Exact commands for a migration that breaks when reordered; goals and constraints for a code review.
6. **Move bulk out.** Keep SKILL.md under 500 lines and about 5,000 tokens. Put long tables in `references/`, and say *when* to open each: "Read `references/errors.md` if the API returns a 4xx".
7. **Bundle a script** when transcripts show the agent rewriting the same helper every run.

```text
release-notes/
  SKILL.md
  references/label-map.md
  scripts/collect_prs.py
```

```yaml
name: release-notes
description: Draft customer release notes from merged pull requests. Use when preparing a release, writing a changelog entry, or summarising what shipped. Not for internal incident reports.
compatibility: Needs git and network access to the code host
```

## Decisions

| Content | Where it belongs |
|---|---|
| Applies to every task in the repository | The project instruction file, not a skill |
| Needed for some tasks, mostly judgement | A skill |
| Must happen every time without exception | A hook, CI check or permission rule |
| Live data or actions in another system | A tool or MCP server; a skill may explain its use |

## Pitfalls

- **Name rules that fail validation**: at most 64 characters, lowercase letters, digits and single hyphens, identical to the directory name. The description limit is 1,024 characters.
- **"When to use" in the body.** It loads only after the choice has been made.
- **Gotchas hidden in a reference file.** The agent does not know it needs them. Keep surprises in SKILL.md.
- **References that point to further references.** Agents often read those partially. Stay one level deep.
- **Scripts that prompt for input** hang a non-interactive agent. Take arguments, offer `--help`, and print errors that say what to change.
- **`allowed-tools` relied on as a security control.** The field is experimental and clients differ in how they treat it.
- **Installing unread skills.** They are instructions and code run with your privileges; review them like a dependency.

## Verify

- `skills-ref validate ./release-notes` passes.
- In a fresh session, a request that never names the skill loads it, and a neighbouring request does not.
- Delete a paragraph and rerun. If the result is unchanged, leave it deleted.
- A teammate's agent, on another machine, completes the job without extra explanation.

## References

- [Agent Skills specification](https://agentskills.io/specification)
- [Skill creation best practices](https://agentskills.io/skill-creation/best-practices)
- [Optimizing descriptions](https://agentskills.io/skill-creation/optimizing-descriptions)
