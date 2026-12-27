---
name: design-github-actions-workflows
description: Structure GitHub Actions triggers, job graphs, matrices, concurrency groups and required checks so runs are predictable and merges are not blocked by mistake. Use when a required check stays "Expected - waiting for status to be reported", runs are cancelled unexpectedly, deployments overlap, or a workflow never triggers. Not for token and supply-chain hardening; see secure-github-actions.
license: MIT
metadata:
  subcategory: ci
  technologies: github-actions
  stage: design
  level: mid
  environment: github
  tools: gh, actionlint
  outputs: workflow files, required-check configuration
  related: secure-github-actions, build-reusable-github-actions, speed-up-ci-pipelines, debug-ci-only-failures
  version: '1.0'
  provenance: original
---

# Design GitHub Actions workflows

End state: every pull request reports exactly one required status whatever files changed, stale PR runs are cancelled, and deployments run one at a time without being dropped.

## Discover

- List what branch protection or rulesets require: `gh api repos/OWNER/REPO/rulesets` and `gh api repos/OWNER/REPO/branches/main/protection`. The required name is the *job* name (plus matrix values), not the file name, so renaming a job silently orphans the requirement.
- Check whether a merge queue is on. If so, workflows behind required checks also need `on: merge_group`, or the queue waits until it times out.

## Workflow

1. **Split by trigger and trust, not by tool.** Pull request validation, default-branch build and deployment need different permissions and concurrency rules, so give them separate files.
2. **Filter at job level, not with `on.pull_request.paths`.** A workflow skipped by a path filter leaves its required check pending forever; a job skipped by `if:` reports success. Detect changes in a first job and gate the others on its outputs.
3. **Require a single aggregate job** and make it inspect results explicitly:

   ```yaml
   gate:
     if: always()
     needs: [lint, unit, integration]
     runs-on: ubuntu-latest
     timeout-minutes: 2
     steps:
       - if: contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled')
         run: exit 1
   ```

   Without `if: always()` a failed dependency makes `gate` *skipped*, which branch protection counts as passing.
4. **Set concurrency per purpose.** For PRs use `group: ${{ github.workflow }}-${{ github.ref }}` with `cancel-in-progress: true`. For deployments use a fixed group per environment and never cancel in progress.
5. **Give every job `timeout-minutes`.** The default is 360, so one hung process holds a runner for six hours.
6. **Pass data deliberately**: job outputs for strings, artifacts for files, cache only for things that can be rebuilt.

## Decisions

| Need | Use |
|---|---|
| Deploy every commit in order | `concurrency` with `queue: max` (up to 100 waiting; GitHub.com, invalid together with `cancel-in-progress: true`) |
| Deploy only the newest commit | Default queueing: one pending run, replaced by each newer one |
| Same steps, several versions | `strategy.matrix`, at most 256 jobs, `fail-fast: false` when you need the whole picture |
| Same job graph in many repositories | A reusable workflow |

## Pitfalls

- **Pending deployments vanish.** The default concurrency group keeps one running and one pending run; a third arrival cancels the pending one, which looks like somebody pressed cancel.
- **`github.sha` on `pull_request` is a temporary merge commit.** Tagging images or posting statuses with it gives a SHA nobody can find later. Use `github.event.pull_request.head.sha`.
- **Pushes made with `GITHUB_TOKEN` start no workflows**, apart from `workflow_dispatch` and `repository_dispatch`. A bot commit that needs CI must use a GitHub App token.
- **Pipelines hide failures.** An unspecified shell runs bash with `-e` but no `pipefail`, so `pytest | tee log` passes on red tests. Set `defaults.run.shell: bash`, which adds it.
- **Scheduled workflows run only from the default branch** and are disabled in public repositories after 60 days without activity.

## Verify

- Run `actionlint` and fix every finding.
- Open a documentation-only PR. The gate reports success and the merge button unlocks.
- Break one matrix leg on purpose. The gate fails instead of being skipped.
- Push three deploy commits within a few seconds and confirm the runs that execute match the policy you chose.

## References

- [Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [Control workflow concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
- [Troubleshooting required status checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)
