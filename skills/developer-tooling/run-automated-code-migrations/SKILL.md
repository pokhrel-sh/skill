---
name: run-automated-code-migrations
description: Run a large mechanical code change across many teams or repositories to completion, with sharded pull requests, a ratchet against new usage and a tracked tail. Use when a codemod exists but the pull request has 2,000 files, when a framework migration has stalled at 80 percent, or when git blame would be ruined. Not for writing the transform itself; see write-codemods-with-ast-tools.
license: MIT
metadata:
  subcategory: codegen
  technologies: git, github, eslint, openrewrite
  stage: migrate
  level: staff
  environment: any
  tools: git, codemod tool, linter
  outputs: shard plan, burn-down query, enforcement rule, blame ignore file
  related: write-codemods-with-ast-tools, write-custom-eslint-rules, structure-reviewable-pull-requests, upgrade-major-dependency-versions, manage-cross-team-dependencies
  version: '1.0'
  provenance: original
---

# Run automated code migrations

End state: usage of the old API is zero, it cannot come back, and the old code is deleted. A migration without the last two steps is only paused.

## Workflow

1. **Define the counter.** One command that prints remaining old usages per owner, run daily and graphed. Every decision below uses it. If the pattern cannot be counted mechanically, refine it until it can.
2. **Let old and new coexist.** Ship the new API and make both work in one process before converting any caller. A migration that needs all callers to switch in one commit is a different, riskier project.
3. **Stop new usage first.** Turn on a lint rule or a build check that fails on additions while tolerating the existing list. ESLint has this built in:

   ```bash
   npx eslint . --suppress-rule no-restricted-imports    # records today's violations
   npx eslint . --prune-suppressions                     # shrinks the file as they are fixed
   ```

   Only rules set to `error` are suppressed. Do this before sending pull requests, or the total stays flat while you work.
4. **Pilot on three owners**: one easy, one with odd idioms, one with weak tests. Feed what breaks back into the transform.
5. **Shard by owner and by risk.** Keep each pull request to one owner and one kind of change. Start at 50 to 100 files, fewer where humans must check semantics. Send identical trivial edits to a central approver instead of 40 teams, if policy allows.
6. **Regenerate instead of rebasing.** When a shard conflicts, reset the branch to main and rerun the transform. This is why the script and its arguments belong in the pull request description.
7. **Pace to capacity.** Hold the number of open shards at what CI and reviewers clear in a day. A hundred open pull requests go stale together.
8. **Work the tail by hand.** The last few percent are the cases the tool refused. Assign names and a date, and pair with owners; reminders alone do not move them.
9. **Remove the old API**, the compatibility layer, the suppression file and the counter.

## Decisions

- **Convert automatically or ask the owner?** If types or tests would catch a wrong conversion, convert. If a wrong conversion compiles and passes, for example changed defaults or ordering, have the owner confirm.
- **Abandoned code**: ask for deletion before converting. It is often the cheapest reduction in the count.
- **When to stop at less than 100 percent**: only with a named owner for the old path and a written cost of keeping it. "Mostly migrated" means two systems to maintain.

## Pitfalls

- **Blame destroyed by a bulk commit.** Put the full 40-character SHA in `.git-blame-ignore-revs`; GitHub reads that file from the repository root, and local users need `git config blame.ignoreRevsFile .git-blame-ignore-revs`. Add it *after* merging, because a squash merge creates a new SHA.
- **Mixing manual fixes into generated commits.** Reviewers cannot tell which lines need thought, and a rerun wipes them. Separate commits, tool output first.
- **Green CI on untested code** is not evidence. List converted files without coverage and look at them, or release those shards behind a slower rollout.
- **Release coupling.** Fifty shards in one deploy make a regression hard to bisect. Spread them over several.
- **Vendored, generated and template files** keep producing the old pattern after you fix the output. Fix the generator.

## Verify

- The counter reads zero from a clean clone of the default branch and in each other repository in scope.
- A test pull request that adds one old usage fails, with a message naming the replacement.
- Deleting the old implementation compiles everywhere, including rarely built targets such as mobile, scripts and examples.
- Error rates for converted services match the pre-migration baseline over a full weekly cycle.

## References

- [ESLint bulk suppressions](https://eslint.org/docs/latest/use/suppressions)
- [Git blame `--ignore-revs-file`](https://git-scm.com/docs/git-blame#Documentation/git-blame.txt---ignore-revs-filefile)
- [Software Engineering at Google: Large-Scale Changes](https://abseil.io/resources/swe-book/html/ch22.html)
