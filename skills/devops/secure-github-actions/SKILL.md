---
name: secure-github-actions
description: Harden GitHub Actions against script injection, poisoned caches, hijacked action tags and over-privileged tokens. Use when reviewing workflows that use pull_request_target or workflow_run, when a third-party action was compromised, when checkout refuses a fork pull request, or when pinning actions with a lockfile or SHAs. Not for workflow structure; see design-github-actions-workflows.
license: MIT
metadata:
  subcategory: ci
  technologies: github-actions
  stage: maintain
  level: senior
  environment: github
  tools: gh, gh-actions-lock, zizmor
  outputs: hardened workflows, actions lockfile, repository settings changes
  related: design-github-actions-workflows, federate-workload-identity-without-static-keys, reach-slsa-build-levels, defend-against-malicious-packages, remove-leaked-secrets-from-repositories
  version: '1.0'
  provenance: original
---

# Secure GitHub Actions

End state: code from an untrusted contributor never runs next to a secret, a write token or a shared cache, and every action executes the commit you reviewed.

## Discover

```bash
grep -rnE 'pull_request_target|workflow_run|issue_comment' .github/workflows
grep -rnE '\$\{\{ *(github\.event\.|github\.head_ref|inputs\.)' .github/workflows
grep -rnE 'uses: .+@(main|master|v[0-9.]+) *$' .github/workflows
```

The first list is where to spend review time. These triggers hold secrets and a write token while reacting to outsiders. Then run `zizmor .github/workflows` for the patterns grep misses.

## Workflow

1. **Set the default token to read-only** in repository or organisation settings, put `permissions: {}` at the top of each workflow and grant scopes per job. Naming any scope sets all unnamed ones to `none`, so a job that lists only `packages: write` loses `contents: read` and checkout fails on private repositories.
2. **Separate untrusted build from privileged reaction.** Build and test in `pull_request`; label, comment or publish in a second workflow that treats artifacts from the first as hostile data and never executes them.
3. **Move expressions out of scripts.** Pass `${{ github.event.pull_request.title }}` through `env:` and read `"$TITLE"`. A branch name is attacker-controlled text too.
4. **Lock action code.** On GitHub.com, `gh extension install github/gh-actions-lock`, then `gh actions-lock` writes `.github/workflows/actions.lock`, which pins transitive actions as well. SHA pinning in `uses:` covers only the first level: a pinned composite action can still call `foo@v1`.
5. **Pin reusable workflow calls by full SHA separately.** The lockfile does not cover `jobs.*.uses`.
6. **Replace cloud keys with OIDC** and put production credentials in an environment with required reviewers, so an edited workflow on a feature branch cannot reach them.
7. **Turn off** "Allow GitHub Actions to create and approve pull requests" unless something needs it.

## Decisions

- *`allow-unsafe-pr-checkout: true`*: `actions/checkout` v7 refuses fork code under `pull_request_target` and `workflow_run`. Set it only when the job has no secrets, `permissions: {}` and executes nothing from the checkout, package-manager install hooks included.
- *`cache-mode: write` on a low-trust trigger*: do not. Those runs get read-only access to default-branch caches; let a `push` workflow populate them.
- *Self-hosted runners on public repositories*: only ephemeral, single-job runners. A persistent one keeps whatever a fork PR left behind.

## Pitfalls

- **`pull_request_target` always runs the workflow file from the default branch**, whichever branch the PR targets. Fixing a vulnerable copy on a release branch changes nothing.
- **Masking is not containment.** Secrets are redacted as exact strings, so base64 or a reversed copy prints in clear.
- **An allowlist written with tags stops matching** once a workflow is onboarded to the lockfile, because locked SHAs are compared. Use wildcards or SHAs in the policy.
- **`persist-credentials` defaults to true.** Version 6 moved the token out of `.git/config`, yet later steps in the job can still use it. Set `false` unless the job pushes.
- **`if: github.actor == 'dependabot[bot]'` is spoofable** by whoever re-triggers the event; compare `github.event.pull_request.user.login`.

## Verify

- `gh api repos/OWNER/REPO/actions/permissions/workflow` shows `default_workflow_permissions` as `read`.
- Open a test PR titled `"; echo INJECTED; "`. The word appears only as data in the log.
- Move a tag on a sandbox action you own and re-run. The previously locked commit still executes.
- From a fork, confirm the PR workflow sees an empty string for each secret.

## References

- [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)
- [Workflow dependency lockfiles](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles)
- [Dependency caching and cache-mode](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)
- [actions/checkout release notes](https://github.com/actions/checkout#readme)
