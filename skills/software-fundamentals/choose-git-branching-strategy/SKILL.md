---
name: choose-git-branching-strategy
description: Pick a branching, release and hotfix model from deploy frequency, number of supported versions and CI strength, then enforce it with repository settings. Use when long-lived branches cause merge pain, develop and main have diverged, hotfixes reappear as bugs in the next release, or a team debates GitFlow against trunk-based work. Not for splitting repositories; see split-or-merge-repositories.
license: MIT
metadata:
  subcategory: collaboration
  technologies: git, github
  stage: design
  level: senior
  environment: any
  tools: git, ci system
  outputs: branching policy, protection rules, hotfix procedure, migration steps
  related: write-commit-history-that-explains-why, resolve-complex-merge-conflicts, manage-feature-flag-lifecycle, split-or-merge-repositories, define-release-validation-gates
  version: '1.0'
  provenance: original
---

# Choose a Git branching strategy

End state: a one-page policy that says where work starts, what may be deployed and how an urgent fix travels, with the platform enforcing it.

## Discover

- Count versions that receive fixes at the same time. This single number decides most of the answer.
- Measure branch age at merge and the time from merge to production. `git for-each-ref --sort=committerdate --format='%(committerdate:short) %(refname:short)' refs/remotes` exposes the stale ones.
- Ask how often main could not be released last quarter, and why.

## Decisions

| Conditions | Model |
|---|---|
| One live version, deploys daily or could, CI under about 15 minutes and trusted | Trunk-based: branches live a day or two, unfinished work behind flags |
| One live version, deploys weekly, review required | Short feature branches into main; tag to release |
| Several supported versions, or customers install it | Trunk plus `release/x.y` branches cut from main |
| App store or hardware sign-off delays | Trunk plus a release branch for stabilisation |
| Regulated release with separate approval | Main plus promotion of one immutable artefact through environments, not branches |
| Many outside contributors | Forks with pull requests into main |

GitFlow fits explicitly versioned software with parallel releases. Its author added a note in 2020 advising teams that deliver continuously to use something simpler.

## Workflow

1. **Write the policy** with the table row, the maximum branch age, the merge style, and who may bypass.
2. **Fix on main first, then cherry-pick to release branches** using `git cherry-pick -x SHA`, which records the origin. The reverse order is how fixed bugs return in the next version. Exception: the code no longer exists on main; note that in the commit.
3. **Build once and promote.** A branch per environment means that production runs a build nobody tested, and that merges between those branches carry unreviewed combinations.
4. **Enforce it**: protected main, required checks, no force push, automatic deletion of merged branches. Turn on a merge queue when main breaks although each pull request was green, which means that changes conflict logically.
5. **Migrate away from a `develop` branch**: freeze it, merge it to main, retarget open pull requests, change the default branch, then make `develop` read-only for a month before deleting.

## Pitfalls

- **Trunk without flags or fast tests** is only faster breakage. Obtain those two first, or keep short-lived branches for now.
- **Merge queue with unchanged workflows.** On GitHub Actions, required checks never report unless the workflow also triggers on `merge_group`, and the queue stalls.
- **Release branches that receive features** turn into second trunks. Accept fixes only.
- **Squash merging a long-lived branch repeatedly** produces recurring conflicts, because git sees no shared ancestor for the squashed work. Delete the branch after each squash.
- **Backport sets drift.** `git log --cherry-pick --right-only --no-merges --oneline main...release/2.4` compares by patch content and lists fixes that never reached main. Picks that needed conflict resolution still appear, so confirm those by their `-x` line.
- **Copying a large company's model** without its tooling for presubmits and automatic reverts imports the risk alone.

## Verify

- Rehearse a hotfix from alert to production, and time it. Confirm that the fix is on main as well.
- Track the 90th percentile of branch age, and the number of active branches. DORA's guidance is three or fewer active branches, merged at least daily.
- For every supported version, one command lists its fixes that are missing from main; the result is empty.
- Try to push to main directly; the platform refuses.

## References

- [DORA: trunk-based development](https://dora.dev/capabilities/trunk-based-development/)
- [A successful Git branching model, with the 2020 note](https://nvie.com/posts/a-successful-git-branching-model/)
- [GitHub: managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)
