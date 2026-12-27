---
name: define-release-validation-gates
description: Define the checks a build must pass between merge and full rollout, each with a signal, threshold, time limit, owner and override path, all tied to one immutable artifact. Use when releases depend on someone's judgement, when "all green" still broke production, when required checks were skipped, or when a manual sign-off step nobody understands blocks shipping. Not for statistical canary scoring; see implement-canary-analysis.
license: MIT
metadata:
  subcategory: strategy
  technologies: ci/cd, github actions
  stage: release
  level: senior
  environment: ci, production
  tools: ci system, container registry, monitoring
  outputs: gate table, artifact-bound evidence, override log
  related: implement-canary-analysis, plan-deployment-rollbacks, test-upgrade-and-rollback-paths, quarantine-and-track-flaky-tests, choose-test-portfolio-by-risk
  version: '1.0'
  provenance: original
---

# Define release validation gates

End state: a short table in the repository says what blocks a release, the pipeline enforces it on the exact artifact that ships, and every bypass leaves a name and a reason.

## Workflow

1. **List what has gone wrong after past releases** and mark which signal would have shown it, and when. Gates that map to no past or plausible failure are ceremony.
2. **Write each gate with six fields.**

   | Field | Example |
   |---|---|
   | Question | Does the new version serve the old schema? |
   | Signal | Exit code of the upgrade job |
   | Threshold | Zero failures |
   | Time limit | 10 minutes, then treated as failed |
   | Owner | Team that fixes the gate itself |
   | Override | Who may bypass, and where it is recorded |

3. **Bind evidence to a digest.** Build once, test `image@sha256:...`, promote the same digest. A rebuild from the same commit can pick up a new base image or dependency, so its earlier results describe a different program.
4. **Order by cost of being wrong and speed**: static checks, unit, integration, contract compatibility, migration in both directions, deployed smoke, partial rollout, full rollout. After a deploy starts, a gate must trigger rollback, not merely block.
5. **Give each gate a class.** *Blocking* means deterministic, with an owner and a false-alarm rate below about 1%. *Advisory* means everything else, with a date by which it is promoted or deleted.
6. **Make smoke tests assert the version.** Read a `/version` endpoint and compare it with the digest or commit just deployed. Otherwise the test may be greeting the old pods.
7. **Set bake time from the slowest failure you care about**, not from habit: one full cycle of the hourly job, one cache expiry, or one daily peak for memory growth.
8. **Rehearse the override** for an incident hotfix. It should skip slow gates and keep the smoke test and rollback check.

## Decisions

- Sample size for "no errors seen": zero failures in `n` requests bounds the true error rate at about `3/n` with 95% confidence. A 30-request smoke run cannot exclude a 5% failure rate.
- A human approval stays only if the approver has information that the pipeline lacks, such as a customer commitment. Otherwise convert it to a check or remove it.
- Replace a shared staging gate with contract checks once several teams deploy to it independently.

## Pitfalls

- **Skipped reads as passed.** In GitHub Actions a job skipped by an `if:` reports success to branch protection, while a whole workflow skipped by a path filter leaves its required check pending forever. Add a final job with `if: always()` that inspects `needs.*.result` and make only that one required.
- **`continue-on-error: true`** left from a debugging session turns a gate into decoration.
- **Merge queues test a different commit.** Workflows must also run on `merge_group`, or the queue waits for a check that never reports.
- **Reruns until green.** Two failures and one pass is a finding, not a pass. Record attempts.
- **A gate that never fired.** After six months, either the risk is absent or the gate is broken. Inject a fault to learn which.

## Verify

- Seed one defect per blocking gate on a branch. Each gate stops it, and the message says what to do.
- For the last release, produce the digest, all gate results and any override from records alone in under five minutes.
- Deploy a build whose smoke test must fail. Traffic returns to the previous version without human action.

## References

- [Google SRE book: Release Engineering](https://sre.google/sre-book/release-engineering/)
- [GitHub: troubleshooting required status checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)
