---
name: automate-dependency-updates
description: Configure Renovate or Dependabot with cooldowns, grouping and automerge so updates land steadily without flooding reviewers or pulling in fresh malware. Use when bot pull requests pile up unread, when Dependabot jobs fail for missing secrets, when lockfile updates fail with ETARGET, or when a security fix is blocked by minimumReleaseAge. Not for hard major upgrades; see upgrade-major-dependency-versions.
license: MIT
metadata:
  subcategory: maintenance
  technologies: renovate, dependabot, npm, pnpm, github actions
  stage: maintain
  level: mid
  environment: github or gitlab
  tools: renovate, dependabot
  outputs: bot configuration, automerge policy, update backlog report
  related: upgrade-major-dependency-versions, defend-against-malicious-packages, triage-dependency-vulnerabilities, secure-github-actions, resolve-dependency-version-conflicts
  version: '1.0'
  provenance: original
---

# Automate dependency updates

End state: routine updates merge themselves after a waiting period and green tests, people see only the ones needing judgement, and the open queue stays near zero.

## Decisions

- **Dependabot** if you are on GitHub, have ordinary manifests and want nothing to operate. **Renovate** for other hosts, for custom files (Dockerfile arguments, tool version files), shared presets across many repositories, or a dashboard to approve updates.
- **Do not run both** on the same manifests.
- **Automerge** a class of update only if tests would catch a break: development tooling first, then patch and minor of runtime dependencies in well-tested services. Majors, `0.x` minors, databases, authentication and build plugins stay manual.

## Workflow

1. **Clear the backlog first.** Close all the bot's pull requests, configure it, and let it open grouped ones. Merging 60 one by one means 60 rebases.
2. **Add a cooldown.** Most malicious releases are found within days. Dependabot on github.com now waits 3 days by default for version updates; state it explicitly, longer for majors. In Renovate, `config:best-practices` includes a minimum age for npm, and `minimumReleaseAge` sets it elsewhere.

   ```yaml
   version: 2
   updates:
     - package-ecosystem: npm
       directory: /
       schedule:
         interval: weekly
       cooldown:
         default-days: 7
         semver-major-days: 30
       groups:
         dev-tooling:
           dependency-type: development
           update-types: [minor, patch]
       open-pull-requests-limit: 5
   ```

3. **Set the same age in the package manager.** The bot sees only direct dependencies; transitive ones arrive during lockfile generation. Use `min-release-age` (days, npm 11.10 or later) or `minimumReleaseAge` (minutes, pnpm).
4. **Group what must move together** (framework families, test tooling), and nothing else. A group of 40 with one failure blocks 39.
5. **Pin GitHub Actions by commit SHA** and let the bot update the SHA and its version comment.
6. **Match the schedule to capacity**: weekly, low concurrency, security updates at any time.
7. **Give someone the queue** and review its age monthly.

## Pitfalls

- **A security fix that cannot install.** Bots skip the cooldown for security updates, but the package manager applies its own age limit and refuses the new version. `npm audit fix` then keeps the vulnerable one, warns, and exits non-zero. Add a temporary entry to `min-release-age-exclude`, or pnpm's `minimumReleaseAgeExclude`.
- **`ETARGET` after enabling a minimum age.** The lockfile already contains younger versions. Wait it out, or exempt them once.
- **Dependabot runs get no Actions secrets** and a read-only `GITHUB_TOKEN`. Store what they need as Dependabot secrets, and do not switch to `pull_request_target` with a checkout of the branch.
- **Automerge without required checks** merges at once. Branch protection has to exist first.
- **Pinning in a published library** pushes exact versions on users. Keep ranges there, and test against the lowest and the newest allowed.
- **Unused dependencies are being updated for years.** Remove before automating.

## Verify

- `npx --package renovate -- renovate-config-validator` for Renovate; for Dependabot, the update log under Insights shows skipped versions and reasons.
- Break a test on purpose in a grouped update branch, and confirm that it does not merge.
- After a month, check the median age of open bot pull requests, the share merged with no human, and incidents traced to an update. Widen automerge only if the last is zero.

## References

- [Dependabot options reference](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference)
- [Renovate: minimum release age](https://docs.renovatebot.com/key-concepts/minimum-release-age/)
- [Renovate: automerge](https://docs.renovatebot.com/key-concepts/automerge/)
- [pnpm dependency resolution settings](https://pnpm.io/settings/dependency-resolution)
