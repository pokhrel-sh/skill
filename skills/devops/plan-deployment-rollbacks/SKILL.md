---
name: plan-deployment-rollbacks
description: Design a release so it can be reversed, covering schema, data, messages, config and clients, and define triggers and time limits before deploying. Use when a change includes a migration, someone asks "can we roll this back", a rollback plan is required for approval, or two versions must coexist. Not for an outage already in progress; see recover-from-failed-deployment.
license: MIT
metadata:
  subcategory: delivery
  technologies: any
  stage: release
  level: senior
  environment: any
  tools: none
  outputs: rollback plan, compatibility matrix, trigger thresholds
  related: recover-from-failed-deployment, test-upgrade-and-rollback-paths, design-postgresql-online-schema-migrations, manage-feature-flag-lifecycle, define-release-validation-gates
  version: '1.0'
  provenance: original
---

# Plan deployment rollbacks

End state: for every step of the release you know how to return, how long it takes and who decides, and the one step that cannot be reversed is identified and done last and alone.

## Workflow

1. **List what the release changes**, not only code: schema, data written in a new shape, message and cache formats, config, infrastructure, third-party settings, published clients.
2. **Fill in the compatibility matrix.** During a rolling update both directions happen at once, so every cell must work:

   | | Old schema or data | New schema or data |
   |---|---|---|
   | Old code | Works today | Needed for rollback |
   | New code | Needed during rollout | The goal |

   A "no" in the top right cell means there is no rollback, whatever the deployment tool offers.
3. **Split until each release is reversible** with expand and contract:
   1. Add the new column or field, nullable, with nothing reading it.
   2. Write both, read old.
   3. Backfill and compare.
   4. Read new, still write both.
   5. Stop writing old.
   6. Drop old, at least one full release later.
4. **Mark the point of no return** in the plan, usually step 5 or 6. Before it, reverse by redeploying. After it, the plan is roll-forward plus a restore, with the data loss written down.
5. **Define triggers as numbers with a window**: "5xx above 1% for 3 minutes, or checkout completions 20% under the same hour last week". Name one person who decides, and give a default for silence: if unclear after 10 minutes, roll back.
6. **Keep the way back open**: the previous artifact by digest, its config version and its secrets. Confirm that registry retention keeps it and that credentials rotated by this release do not lock out the old version.

## Decisions

| Situation | Plan |
|---|---|
| Stateless code only | Redeploy the previous digest |
| Behaviour behind a flag | Turn the flag off first; seconds rather than minutes |
| Additive migration | Roll back code, **leave the schema** |
| Destructive or type-changing migration | Not in the same release as code that depends on it |
| Public API or mobile client already released | Cannot be recalled; the server must accept both versions |
| Security fix | Roll forward, or roll back with a compensating control |

## Pitfalls

- **Down migrations are rarely the answer.** They run untested, under stress, and drop columns that now hold customer data. Treat them as development tools.
- **Messages in flight outlive the version that produced them.** After rollback, old consumers meet new events in the queue. Deploy tolerant consumers one release ahead of producers.
- **Shared caches poison the old version.** Put a schema version in cache keys so each version reads only its own entries.
- **Rolling back several releases** goes across more than one migration. The plan covers only one version back unless you have tested more.
- **Rollback time is dominated by the pipeline.** If it needs a full build and test run, prepare a path that deploys an existing digest directly.
- **Configuration is not versioned with the code** in many setups, so the old binary starts with new settings.

## Verify

- In staging: deploy new, produce writes, roll back, then read, edit and delete those records with the old version.
- Time the rollback from decision to the last old pod serving. Compare it with the error budget consumed in that time.
- Someone who did not write the plan can execute it from the document alone.
- Check that the previous artifact can still be pulled: `docker buildx imagetools inspect "$REPO@$PREVIOUS_DIGEST"`.

## References

- [Parallel change pattern](https://martinfowler.com/bliki/ParallelChange.html)
- [Release engineering, Google SRE book](https://sre.google/sre-book/release-engineering/)
- [Ensuring rollback safety during deployments, Amazon Builders' Library](https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/)
