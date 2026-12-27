---
name: resolve-complex-merge-conflicts
description: Resolve large or semantic Git conflicts by recovering the intent of both sides, using zdiff3, rerere, per-commit rebase and regenerated files, then proving that nothing was dropped. Use when a long-lived branch conflicts in dozens of files, the same conflict returns on every rebase, "ours" and "theirs" look swapped, or a clean merge breaks the build. Not for retrieving deleted commits; see recover-lost-git-work.
license: MIT
metadata:
  subcategory: collaboration
  technologies: git
  stage: maintain
  level: mid
  environment: any
  tools: git
  outputs: merged tree, list of non-obvious resolutions, check that both intents survived
  related: recover-lost-git-work, choose-git-branching-strategy, structure-reviewable-pull-requests, break-circular-dependencies
  version: '1.0'
  provenance: original
---

# Resolve complex merge conflicts

End state: the result contains the intent of both sides, the build and tests pass, and each unusual resolution is recorded.

## Workflow

1. **Set up once.** `zdiff3` (Git 2.35 or later) shows the common ancestor, which turns guessing into reading:

   ```bash
   git config merge.conflictStyle zdiff3
   git config rerere.enabled true          # replays resolutions you already made
   git branch backup/feature               # a way back
   ```

2. **Preview without touching the working tree**: `git merge-tree --write-tree --name-only main feature` lists conflicting files and exits 1 if there are any.
3. **Reduce the conflict before solving it.** Merge main in stages: first up to the commit before the big refactor, then through it, then the rest. If one side only reformatted, run the formatter on the other side's tip first.
4. **For each hunk, state what each side changed relative to the base.** Apply the smaller change by hand onto the larger one. If you cannot state both, ask git:

   ```bash
   git log --merge -p -- src/pricing.ts            # only commits that touch the conflict
   git show :1:src/pricing.ts > /tmp/base.ts       # stages: 1 base, 2 ours, 3 theirs
   git checkout --conflict=zdiff3 -- src/pricing.ts   # recreate markers; discards edits to that file
   ```

5. **Regenerate, never hand-merge, derived files.** Take either lockfile and run the package manager; rerun generators for clients and snapshots. For database migrations, renumber yours after theirs.
6. **Check for semantic conflicts**, which git cannot see: a function renamed on main and newly called on the branch, a new enum case, a parameter whose order changed. Search main's removed and renamed symbols in your added lines, then compile and test everything.
7. **Write surprising choices** into the merge commit message.

## Merge or rebase

| Situation | Prefer |
|---|---|
| Many commits touching the same lines | Merge: each conflict is solved once |
| Few clean commits, private branch | Rebase: conflicts arrive in small, meaningful pieces |
| Branch shared by several people | Merge |
| Same conflict at every commit of a rebase | Squash the branch first, or abort and merge |

## Pitfalls

- **"Ours" flips in a rebase.** There, `--ours` is the branch you rebase onto and `--theirs` is your own commit. People discard their own work this way.
- **`-X ours` is not `-s ours`.** The option settles only conflicting hunks. The strategy ignores the other branch completely while recording it as merged.
- **Reverting a merge blocks remerging.** After `git revert -m 1 MERGE`, merging the branch again brings nothing from those commits, since they are already ancestors. Revert the revert first.
- **rerere repeats a wrong resolution** silently. Clear it with `git rerere forget PATH` and resolve afresh.
- **Taking a whole file from one side** drops the other side's non-conflicting edits in it, which never appeared as markers.
- **Deleted by us, modified by them** usually means the code moved. Port the modification to its new home.
- **Line endings.** If a file conflicts from top to bottom, try `-X renormalize` or `-X ignore-space-at-eol`.

## Verify

- `git diff --check` reports no leftover markers.
- `git show --remerge-diff MERGE_COMMIT` (Git 2.36 or later) shows only what you did beyond the automatic merge. Read all of it.
- After a rebase, `git range-diff main backup/feature feature` shows each commit unchanged, except where you expected.
- Run the tests that both branches added, not only yours.

## References

- [git merge: how conflicts are presented](https://git-scm.com/docs/git-merge#_how_conflicts_are_presented)
- [git rerere](https://git-scm.com/docs/git-rerere)
- [Pro Git: advanced merging](https://git-scm.com/book/en/v2/Git-Tools-Advanced-Merging)
