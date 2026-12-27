---
name: recover-lost-git-work
description: Recover commits, branches, stashes and staged files after a bad reset, rebase, force push, branch deletion or dropped stash, using the reflog and unreachable objects. Use when "git reset --hard" removed work, a branch vanished, a colleague's force push overwrote commits, or HEAD was detached. Not for removing leaked secrets from history; see remove-leaked-secrets-from-repositories.
license: MIT
metadata:
  subcategory: collaboration
  technologies: git
  stage: operate
  level: junior
  environment: any
  tools: git, gh
  outputs: rescue branch holding the recovered work, cause and prevention setting
  related: resolve-complex-merge-conflicts, write-commit-history-that-explains-why, remove-leaked-secrets-from-repositories, bisect-regressions-with-git
  version: '1.0'
  provenance: original
---

# Recover lost git work

End state: the lost work sits on a named branch, verified by content, before any other git command is run.

## First, stop

Do not run `git gc`, `git prune`, or `git clean`, and do not clone afresh over the directory. Copy the `.git` directory elsewhere, then work. By default unreachable reflog entries last 30 days, reachable ones 90, and loose unreachable objects about two weeks.

## What can come back

| Lost | Recoverable from |
|---|---|
| Committed, on any branch | Reflog: nearly always |
| Deleted branch | HEAD reflog; the branch's own reflog is deleted with it |
| Dropped or cleared stash | Unreachable commits |
| Staged, never committed | Dangling blobs: content without the file name |
| Never staged | Not in git. Try editor history or system backups |
| Removed by `git clean -fdx` | Not in git, `.env` files included |

## Workflow

1. **Undo a reset, rebase or merge** by finding the state before it:

   ```bash
   git reflog --date=relative -30
   git branch rescue 'HEAD@{2}'        # name it first, inspect second
   git log --oneline -5 rescue
   ```

   Immediately after a rebase, merge or reset, `ORIG_HEAD` normally points to the previous tip.
2. **Restore a deleted branch**: `git branch NAME SHA`, where the SHA was printed at deletion or appears in the reflog as the source of a checkout.
3. **Restore a dropped stash.** Stashes are commits whose subject begins with "WIP on" or "On branch":

   ```bash
   git fsck --unreachable --no-reflogs | awk '$2 == "commit" {print $3}' \
     | xargs git log --no-walk --date-order --format='%h %ci %s' | grep -E 'WIP on|On '
   git stash apply SHA
   ```

4. **Restore staged content**:

   ```bash
   git fsck --lost-found
   ls -lt .git/lost-found/other | head
   grep -l 'some text you remember' .git/lost-found/other/*
   ```

5. **Undo a force push.** In order: anyone's clone, where `git reflog show origin/BRANCH` keeps the old tip; the push output, which prints `old...new`; the server. On GitHub, list pushes with their previous SHAs, then create a branch from one:

   ```bash
   gh api 'repos/OWNER/REPO/activity?ref=refs/heads/main' --jq '.[] | [.timestamp, .activity_type, .before] | @tsv'
   gh api repos/OWNER/REPO/git/refs -f ref=refs/heads/rescue -f sha=OLD_SHA
   ```

6. **Bring it back** by merge or cherry-pick from `rescue`. Avoid another `reset --hard` until the content is checked.

## Pitfalls

- **Reflogs are local and per clone.** A new clone has none, and CI checkouts are useless here.
- **`git fsck` alone shows nothing** for a commit that the reflog still references. Add `--no-reflogs`.
- **Commits made on a detached HEAD** are lost only by name. Git prints the hash when you leave; the HEAD reflog has it too.
- **`git checkout -- file` and `git restore file`** destroy unstaged edits with no copy anywhere. Prefer `git stash push -- file`.
- **A removed linked worktree** takes its private HEAD reflog along. Fall back to `git fsck`.
- **Submodules** have their own reflogs; run the search inside them.

## Verify

- `git diff rescue ORIGINAL_BASE --stat` lists the files you expect.
- Build or open the recovered files; a rescued index state may be older than the last edit.
- `git fsck` reports no missing or corrupt objects.
- Prevent a repeat: use `--force-with-lease`, and disallow force pushes on shared branches.

## References

- [git reflog](https://git-scm.com/docs/git-reflog)
- [git fsck](https://git-scm.com/docs/git-fsck)
- [Pro Git: maintenance and data recovery](https://git-scm.com/book/en/v2/Git-Internals-Maintenance-and-Data-Recovery)
- [GitHub REST: list repository activities](https://docs.github.com/en/rest/repos/repos#list-repository-activities)
