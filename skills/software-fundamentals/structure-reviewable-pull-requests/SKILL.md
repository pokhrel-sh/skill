---
name: structure-reviewable-pull-requests
description: Split and order changes so reviewers can verify each one, using preparatory refactors, move-only commits, stacked branches and generated-file marking. Use when reviews take days, a reviewer says the diff is too large, approvals arrive without comments, or a stacked branch shows conflicts after its parent was squash-merged. Not for judging someone else's change; see review-code-for-correctness-risks.
license: MIT
metadata:
  subcategory: collaboration
  technologies: git, github
  stage: release
  level: junior
  environment: any
  tools: git, gh
  outputs: ordered pull requests, description with test evidence, clean stack
  related: review-code-for-correctness-risks, write-commit-history-that-explains-why, decompose-features-into-shippable-slices, resolve-complex-merge-conflicts
  version: '1.0'
  provenance: original
---

# Structure reviewable pull requests

End state: each pull request makes one claim that a reviewer can confirm in a single sitting, and it can be merged and reverted alone.

## Workflow

1. **Put mechanical changes first and apart**: formatting, renames, moves, generated code, dependency bumps. A reviewer checks those by rule. Mixed with logic, they hide it.
2. **Make the change easy, then make the easy change.** The preparatory refactor merges with tests unchanged, which is its proof. The behaviour change afterwards is small, with changed tests as its proof.
3. **Target size**: around 100 to 200 changed lines of logic is comfortable, and near 1,000 is normally too much. Concepts matter more than lines. A 600-line rename across files is easy; 80 lines of locking are not.
4. **Split an existing large branch by content**, without retyping:

   ```bash
   git switch -c part-1-rename main
   git restore --source=big-branch --staged --worktree -- src/models docs/schema.md
   git commit -m "Rename Account to Workspace"
   git diff part-1-rename big-branch --stat     # what remains for later parts
   ```

   When finished, `git diff last-part big-branch` must be empty. That proves nothing was lost.
5. **Stack dependent parts**, each targeting the previous branch. Rebase the stack at once with `git rebase --update-refs main` (Git 2.38 or later).
6. **Write the description for a reviewer with no context**: why now, the approach and the rejected alternative, what to look at hardest, how it was tested with real output, and how to roll back. For UI, attach before and after images.
7. **Review your own diff first** in the web view, leaving comments where you expect questions.
8. **Mark noise** in `.gitattributes`: `src/gen/** linguist-generated=true` collapses those files on GitHub.

## After a squash merge of the parent

The child still contains the parent's original commits, which now conflict with their squashed copy. Transplant only the child's own commits:

```bash
git fetch origin
git rebase --onto origin/main OLD_PARENT_TIP child-branch
git push --force-with-lease
```

`OLD_PARENT_TIP` is the parent branch's last commit before merging; the reflog has it.

## Decisions

- Parts cannot be released separately without breaking: merge dark behind a flag, or keep one pull request with a commit-by-commit reading order.
- Review will take over a day: stack instead of waiting, at most three or four deep, because each correction low in the stack ripples upward.
- Reviewer asks for unrelated cleanup: open a follow-up ticket and link it, rather than growing the diff.

## Pitfalls

- **Force-pushing in mid-review** loses the reviewer's place. Add fixup commits during review, squash at the end. If you must rewrite, post the `git range-diff` output.
- **Renames with edits** drop below git's 50% similarity threshold and show as delete plus add. Move in one commit, edit in the next.
- **Tests in a separate later request** leave the first unverifiable, and the second often never arrives.
- **Lockfile and snapshot churn** can hide a real change. Say in the description why each one changed.
- **A silent approval in two minutes** on a large diff means it was not reviewed. Treat it as a signal to split.

## Verify

- Each branch in the stack passes CI alone, not just the top.
- The title needs no "and".
- Reverting the merged commit in a scratch branch applies cleanly and builds.
- `git diff --color-moved=dimmed-zebra` on a move-only commit shows no undimmed lines except imports.

## References

- [Google engineering practices: small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html)
- [git rebase: --onto and --update-refs](https://git-scm.com/docs/git-rebase)
- [GitHub: customising how changed files appear](https://docs.github.com/en/repositories/working-with-files/managing-files/customizing-how-changed-files-appear-on-github)
