---
name: test-upgrade-and-rollback-paths
description: Prove that a new version can be installed over an old one, run beside it, and be rolled back after it has written data. Use when rollback has never been tried, a deploy could not be reverted because the old code crashed on new rows, customers skip versions, or mixed versions during a rolling deploy cause errors. Not for deciding the rollback strategy; see plan-deployment-rollbacks.
license: MIT
metadata:
  subcategory: reliability
  technologies: any, kubernetes, helm, sql
  stage: test
  level: senior
  environment: ci, staging
  tools: ci system, docker, helm
  outputs: version matrix job, mixed-version test, rollback rehearsal record, list of one-way changes
  related: plan-deployment-rollbacks, test-database-code-and-migrations, define-release-validation-gates, recover-from-failed-deployment, evolve-protobuf-schemas-safely
  version: '1.0'
  provenance: original
---

# Test upgrade and rollback paths

End state: CI has shown that release N works on data from N-1, that N-1 works on data written by N, that both can run together, and any exception is announced before release.

## What to cover

| Path | Defect it finds |
|---|---|
| N-1 to N, with old data | Migration fails on real rows, new code rejects old formats |
| N-1 and N running together | New enum value or message unknown to the old instance; cache entries in the new format |
| **N back to N-1 after N wrote data** | The rollback everyone assumes works |
| Oldest supported version directly to N | A migration removed or edited in between |
| Upgrade interrupted halfway, then repeated | Non-idempotent steps, a lock never released |
| N to N-1 to N again | Down-migrations that lose data; repeated backfills |

The third row fails most often, because usual tests stop when N starts successfully.

## Workflow

1. **Use the released artifact of N-1**, by digest. Rebuilding the old tag with today's dependencies tests something no customer has.
2. **Create old data with the old version**, through its own API, and include every stateful feature: sessions, queued jobs, cached objects, uploaded files, local app storage. Rows inserted by the new fixtures already have the new form.
3. **Run the sequence as one job.**

   ```bash
   set -euo pipefail
   docker compose up -d db cache queue
   APP_IMAGE="$OLD_DIGEST" docker compose up -d --wait app && ./seed.sh
   ./migrate.sh "$NEW_DIGEST"
   ./smoke.sh "$OLD_DIGEST"          # old code, new schema: the rolling-deploy window
   APP_IMAGE="$NEW_DIGEST" docker compose up -d --wait app && ./journeys.sh write
   APP_IMAGE="$OLD_DIGEST" docker compose up -d --wait app && ./journeys.sh read
   ```

   `journeys.sh read` must open the records that `write` created with the new version, not only its own.
4. **Test the mix with both versions behind one load balancer.** Write through one and read through the other, both ways. Include messages: publish with N, consume with N-1.
5. **Interrupt the upgrade.** Kill the migration process at the middle of a backfill and start it again.
6. **List one-way changes** found by the job: dropped column, rewritten encoding, new required field. Split each into expand and contract releases, or label the release "forward fix only" and require a backup check first.
7. **Time the rollback** in staging, by the on-call person, with the runbook alone.

## Pitfalls

- **`helm rollback` restores manifests only.** It does not reverse schema migrations or external state, and Helm does not update or remove CRDs from a chart's `crds/` directory. Hooks may run again.
- **Down-migrations in production.** A down step that drops the new column deletes what users wrote since. Prefer old code that tolerates the new schema.
- **Cached serialised objects.** The old version reads an entry written by the new one and crashes until it expires. Put a format version in the key.
- **Feature flag state.** After a code rollback, a flag that is still on may enable a half-present feature.
- **Clients that cannot be rolled back**: mobile apps and browser tabs keep running the new version against the old server.
- **An empty database** makes each row of the table pass.

## Verify

- Add a new enum value written by N and unknown to N-1 on a branch. The rollback step fails.
- The most recent rehearsal is dated within the quarter, with its measured duration.
- Every release note states either "rollback tested from digest X to Y" or "forward fix only".

## References

- [Parallel change (expand and contract)](https://martinfowler.com/bliki/ParallelChange.html)
- [Kubernetes version skew policy, a worked example](https://kubernetes.io/releases/version-skew-policy/)
- [Helm: custom resource definitions](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)
