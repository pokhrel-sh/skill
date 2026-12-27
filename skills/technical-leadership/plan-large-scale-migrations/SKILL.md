---
name: plan-large-scale-migrations
description: Plan an organisation-wide migration across many teams through derisk, enable and finish phases, with a countable remaining-work metric and a ratchet against new usage. Use when a migration is stuck at 80%, two systems have run side by side for years, or dozens of teams must adopt a replacement. Not for zero-downtime cutover mechanics (plan-zero-downtime-platform-migration) or codemods (run-automated-code-migrations).
license: MIT
metadata:
  subcategory: planning
  technologies: any
  stage: migrate
  level: staff
  environment: any
  tools: git grep
  outputs: migration plan, remaining-work burndown, usage ratchet
  related: plan-zero-downtime-platform-migration, run-automated-code-migrations, migrate-with-strangler-fig, upgrade-major-dependency-versions, decide-rewrite-versus-refactor
  version: '1.0'
  provenance: original
---

# Plan a large-scale migration

End state: the old system is switched off. Until that happens the organisation pays for both, so 95% migrated is close to the worst position on the curve.

## Discover

- Build one command that counts remaining usages, and run it on history to see the trend before you intervene.

  ```bash
  git grep -lE 'import legacy_log|legacy_log\.' -- '*.py' | cut -d/ -f1-2 | sort | uniq -c | sort -rn
  ```

- Compare the count with runtime evidence: calls per client identity over 35 days, so month-end jobs appear. Static search misses reflection, scripts on hosts and external callers.
- Ask why the previous attempt stopped. Usually nobody was staffed for the tail.
- Price delay: old-system licences, on-call hours, and the double implementation of each new feature.

## Workflow

1. **Derisk with the hardest one or two teams,** embedding engineers to migrate alongside them. Starting with easy volunteers yields a good chart and a design that later fails.
2. **Check the target against the next 6-12 months of roadmap** so adopters do not have to move twice.
3. **Stop new usage early.** Commit a ratchet in CI: the allowed list may only shrink.

   ```bash
   set -euo pipefail
   { git grep -lE 'legacy_log' -- '*.py' || [ $? -eq 1 ]; } | LC_ALL=C sort > current.txt
   new=$(LC_ALL=C comm -13 allowed.txt current.txt)
   if [ -n "$new" ]; then printf 'New legacy_log usage:\n%s\n' "$new"; exit 1; fi
   ```

4. **Automate the common cases.** The migrating team opens the pull requests; owners review them. Asking 40 teams to read a guide costs 40 readings and 40 different results.
5. **Publish per-team remaining counts weekly,** beside a projected finish: `remaining / median weekly removals over the last 4 weeks`.
6. **Set dated stages:** new use blocked, warnings, read-only or scheduled brownouts, off. Name the executive who will back the final date before announcing it.
7. **Finish the tail yourselves.** Reserve about as much effort for the last 10% as for the first 50%, then correct that ratio from the burndown.
8. **Delete:** code, dashboards, credentials, DNS, contracts, documentation and the ratchet itself.

## Decisions

| Tail case | Choice |
|---|---|
| No owner | Leadership assigns one, or you announce removal and switch it off reversibly |
| Genuine missing capability | Build it, or approve a time-limited exception with a named payer |
| System due for retirement soon | Leave it, only with a written retirement date before yours |
| Team says "next quarter" twice | Escalate as a priority decision, attaching the running cost |

## Pitfalls

- **Percent of teams as the metric.** Thirty small teams done and three large ones untouched reads as 91%. Count usages or traffic.
- **Compatibility shim without expiry.** It makes adoption easy and completion optional.
- **Celebrating launch.** Rewarding the start teaches people to begin migrations. Hold the recognition for shutdown.
- **Overlapping migrations.** Teams receiving four mandates comply with none; keep a single calendar of central asks and total their cost per team.

## Verify

- The static count and the runtime count are both zero for one full business cycle.
- A brownout of the old system during working hours triggers no unexpected page.
- Introduce a banned usage on a branch: CI fails and prints the file.
- The next invoice or resource inventory confirms the old spend has gone.

## Rollback

Keep each team's step individually reversible. Before the final shutdown, write how long restoring the old system takes and until which date its data stays in sync; after that date the only path is forward.

## References

- [Migrations: the sole scalable fix to tech debt](https://lethain.com/migrations/)
- [Software Engineering at Google: deprecation](https://abseil.io/resources/swe-book/html/ch15.html)
- [Software Engineering at Google: large-scale changes](https://abseil.io/resources/swe-book/html/ch22.html)
