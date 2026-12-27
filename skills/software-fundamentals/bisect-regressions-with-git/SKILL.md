---
name: bisect-regressions-with-git
description: Locate the exact commit that introduced a bug, slowdown or size increase using scripted git bisect with correct skip handling. Use when something worked in an earlier version, a benchmark regressed somewhere in the last hundreds of commits, or bisect lands on an absurd commit. Not for shrinking the failing input; see reduce-bugs-to-minimal-reproductions.
license: MIT
metadata:
  subcategory: debugging
  technologies: git
  stage: debug
  level: mid
  environment: any
  tools: git
  outputs: first bad commit, bisect log, reusable test script
  related: reduce-bugs-to-minimal-reproductions, debug-heisenbugs-and-intermittent-failures, write-commit-history-that-explains-why, plan-deployment-rollbacks
  version: '1.0'
  provenance: original
---

# Bisect regressions with git

End state: a named first bad commit, confirmed by reverting it on the current tip, with a log someone else can replay.

## Workflow

1. **Verify both ends by running the test**, not from memory. A "good" version that was never good sends the whole search astray.
2. **Rule out the environment.** Check out the good commit on the machine you are using now. If it fails there, the cause is a dependency, data, clock or service, and no commit will be found.
3. **Write the test outside the repository** so that checkouts do not change it:

   ```bash
   #!/usr/bin/env bash
   # /tmp/check.sh   0 = good, 1-124 = bad, 125 = cannot tell
   npm ci --silent && npm run build --silent || exit 125
   timeout 60 node scripts/repro.js 2>&1 | grep -q "TypeError: total" && exit 1
   exit 0
   ```

   Test for the specific symptom. "The script exited non-zero" also matches unrelated breakage from older commits.
4. **Run it**:

   ```bash
   git bisect start --first-parent HEAD v2.3.0     # bad first, then good
   git bisect run /tmp/check.sh
   git bisect log > /tmp/bisect.log
   git bisect reset
   ```

   `--first-parent` tests only commits on the main line, which are the ones CI built. It returns the merge; bisect again inside that branch if needed.
5. **Confirm**: revert the found commit on the tip, or apply just that commit to its parent, and see the symptom follow it.
6. **Explain the mechanism** before fixing. The commit may only expose an older defect.

## Exit codes

| Script exits | Bisect does |
|---|---|
| 0 | Marks good |
| 1-127 except 125 | Marks bad, and that includes 127, "command not found" |
| 125 | Skips |
| 128 or more | Aborts, for example when the process is killed by a signal |

A segfault returns 139 through a shell, which stops the run. Map it to `exit 1` if the crash is the bug.

## Variations

- **Performance**: take the median of several runs and compare with a threshold midway between good and bad values. If the ranges overlap, increase repetitions first.
- **Flaky failure**: loop up to N times, bad on the first failure. With failure rate p, a good verdict needs about 3/p clean runs for 95% confidence. One wrong "good" ruins the result.
- **Find a fix instead of a break**: `git bisect start --term-old=broken --term-new=fixed`.
- **A patch is needed to build old commits**: `git apply /tmp/fix.patch`, test, then `git checkout -- .` before exiting.
- **Suspect area known**: append `-- src/parser` to visit only commits that touched it.

## Pitfalls

- **Stale artefacts.** Incremental builds and `node_modules` carry over between checkouts. Clean what matters, or use a separate `git worktree` so that your own work is untouched.
- **Database migrations run forward** at a newer commit break older ones. Recreate the database per step.
- **Skips next to the culprit** make git report a range, not a commit. Inspect those by hand.
- **Squashed 3,000-line commits** end the search with little gained; then bisect the change itself by applying half of its files.

## Verify

- The parent of the found commit passes and the commit fails, each run twice from clean checkouts.
- `git bisect replay /tmp/bisect.log` leads another person to the same commit.
- The script becomes a regression test in the fix.

## References

- [git bisect manual](https://git-scm.com/docs/git-bisect)
- [Fighting regressions with git bisect](https://git-scm.com/docs/git-bisect-lk2009)
