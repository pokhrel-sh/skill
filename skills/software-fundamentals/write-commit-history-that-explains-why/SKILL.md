---
name: write-commit-history-that-explains-why
description: Shape commits into atomic, buildable units whose messages record cause, constraints and rejected options, and keep that history through merge. Use when git blame leads to "fix stuff" or "WIP", before opening a pull request with messy commits, or when bisect and revert are painful because commits mix concerns. Not for deciding how teams branch; see choose-git-branching-strategy.
license: MIT
metadata:
  subcategory: collaboration
  technologies: git
  stage: implement
  level: junior
  environment: any
  tools: git
  outputs: cleaned commit series, commit messages, merge setting that preserves them
  related: structure-reviewable-pull-requests, bisect-regressions-with-git, choose-git-branching-strategy, recover-lost-git-work, write-architecture-decision-records
  version: '1.0'
  provenance: original
---

# Write commit history that explains why

End state: a person running `git blame` in two years learns the reason for a line without finding you, and each commit builds, passes tests and reverts alone.

## Workflow

1. **Commit by reason, not by time.** Stage parts with `git add -p` (press `s` to split a hunk, `e` to edit it). One reason per commit; the test belongs with its code.
2. **Record corrections as fixups while working**, then fold them:

   ```bash
   git commit --fixup=ABC1234
   git -c sequence.editor=: rebase -i --autosquash "$(git merge-base origin/main HEAD)"
   ```

   Setting `sequence.editor=:` accepts the prepared list without opening an editor. Take a safety reference first with `git branch backup/feature`.
3. **To restart a hopeless branch**: `git reset --soft "$(git merge-base origin/main HEAD)"`, then `git restore --staged .` and rebuild commits from the working tree.
4. **Prove that each commit stands alone**:

   ```bash
   git rebase --exec 'make build test' "$(git merge-base origin/main HEAD)"
   ```

   It stops at the first commit that fails, ready to be amended.
5. **Write the message for a reader of the diff.** The diff shows what. The message supplies the rest:

   ```text
   Cap webhook retries at 24 hours

   Retries ran for 7 days, so one dead endpoint kept 40k jobs queued and
   delayed live deliveries. The provider marks endpoints dead after 24h,
   so later attempts can never succeed.

   Considered a per-endpoint queue; rejected because it needs a migration
   and the backlog is hurting now.

   Fixes: #4121
   ```

   Imperative subject around 50 characters, blank line, body wrapped near 72.
6. **Check what the merge button does.** Squash merging replaces the series by one commit whose text comes from repository settings, often a bullet list of "wip". Configure the default message as the pull request title and description, and put the reasoning there.

## Decisions

| Situation | Merge style |
|---|---|
| Commits are clean and each is useful for bisect | Rebase merge, or merge commit with `--first-parent` reading |
| Branch is one logical change with noisy steps | Squash, with an edited message |
| Others have based work on your branch | Do not rewrite it; clean up by squash at merge |

## Pitfalls

- **Rewriting shared commits** makes colleagues merge both versions. Rewrite only what is unpushed or yours alone, and push with `--force-with-lease`, which refuses if the remote moved. A background `git fetch` by an editor defeats that check, so add `--force-if-includes`.
- **Subject that restates the diff**, such as "Change timeout to 30". Thirty seconds because of what?
- **Links as the whole explanation.** Trackers get migrated and chat expires. Summarise the reason and add the link.
- **Reformatting mixed with logic** ruins blame. Commit it alone and list its hash in `.git-blame-ignore-revs`.
- **Trailers must be the last paragraph**, with no blank line between them, or tools such as `git interpret-trailers` and `%(trailers)` will not see them.
- **Secrets in an earlier commit** survive a later deletion. Rewriting an unpushed series removes them; once pushed, rotate the credential.

## Verify

- `git log --oneline origin/main..HEAD` reads as an argument, with no "and" or "more fixes".
- `git diff backup/feature` is empty after the clean-up, so no content changed.
- Pick a random commit and revert it in a scratch branch; it applies and builds.

## References

- [Git: contributing, commit guidelines](https://git-scm.com/book/en/v2/Distributed-Git-Contributing-to-a-Project)
- [git rebase: autosquash and exec](https://git-scm.com/docs/git-rebase)
- [Linux kernel: describe your changes](https://docs.kernel.org/process/submitting-patches.html#describe-your-changes)
