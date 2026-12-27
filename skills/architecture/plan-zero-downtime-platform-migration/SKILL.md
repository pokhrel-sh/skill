---
name: plan-zero-downtime-platform-migration
description: Plan moving live workloads to another cloud, cluster, region or runtime with parallel running, waves, data cutover and a tested way back. Use when leaving a data centre, changing cloud provider or Kubernetes cluster, moving off a PaaS, when a cutover must fit seconds of write pause, or when a migration plan has no rollback after the switch. Not for changing the database product itself; see migrate-between-database-engines.
license: MIT
metadata:
  subcategory: evolution
  technologies: kubernetes, postgresql, dns, terraform
  stage: migrate
  level: staff
  environment: production platform
  tools: dns, load balancer, logical replication
  outputs: dependency inventory, wave plan, cutover runbook, rollback criteria
  related: manage-cloud-dns-and-cutovers, migrate-between-database-engines, plan-deployment-rollbacks, connect-private-networks-across-clouds, test-upgrade-and-rollback-paths
  version: '1.0'
  provenance: original
---

# Plan a zero-downtime platform migration

End state: traffic runs on the new platform, users saw at most a write pause of an agreed length, and the old one was kept usable until a stated point of no return.

"Zero downtime" needs a definition first. Agree on the acceptable read errors and write pause, for example under 30 seconds, because truly pause-free moves of a single-writer database cost far more.

## Discover

Build the inventory from traffic, not from diagrams: flow logs, DNS query logs, outbound connections per host. Look especially for:

- IP allowlists held by partners. New egress addresses may take them weeks to approve, so ask first.
- Webhooks, OAuth redirect URIs, email sender records, certificates and pinned keys.
- Scheduled jobs, which would run on both platforms.
- Implicit services of the old platform: log drains, automatic backups, request timeouts, daily restarts that masked a memory leak.
- Clients that ignore TTL, and long-lived connections.

## Workflow

1. **Freeze the variables.** Move the same version with the same behaviour. Upgrades happen before or after.
2. **Build the network link** and measure latency between old and new. If app and database are on different sides for a time, latency x queries per request is added to every page: 40 queries at 15 ms add 600 ms.
3. **Plan waves**: stateless and internal first, then services with their own data, then the core. Put chatty services in the same wave.
4. **Run new beside old** with a small share of real reads. Compare error rate, latency and results for a week that includes the peak.
5. **Lower DNS TTL days ahead**, by at least the old TTL before the change. Then shift by weight at a load balancer where possible, since DNS cannot be drained on demand.
6. **Replicate the data continuously**, and rehearse the cutover at full size until it is boring. For PostgreSQL logical replication, remember what is not copied: schema changes, large objects, and sequence values. PostgreSQL 19 can synchronise sequences with `ALTER SUBSCRIPTION ... REFRESH SEQUENCES` when the publisher also runs 19; on older versions set them by script.
7. **Cut over with a timed runbook**: stop jobs, block writes on the old side, wait for zero lag, compare counts and checksums, set sequences, start **reverse replication**, open writes on the new side, start jobs there.
8. **Make the old side refuse writes**, for example by revoking privileges. A forgotten worker writing to the old database is the most common cause of lost data.

## Decisions

| Situation | Approach |
|---|---|
| Write pause of seconds accepted | Replication plus a short block, as above |
| Queue in front of all writes | Pause consumers, switch, resume. No user-visible pause |
| Many tenants | Move tenant by tenant, with a directory deciding the side |
| Reverse replication impossible | Announce the cutover as final, and extend rehearsal |

Fix abort criteria in advance, such as "lag not at zero after 60 seconds" or "5xx above 1% for five minutes", and name one person who decides.

## Pitfalls

- **Rolling back by DNS alone** abandons all writes made since the switch.
- **Cold caches and unscaled pools** receive full traffic in a minute. Pre-warm, and set minimum capacity to yesterday's peak.
- **Proxies keep old addresses.** Close connections on the old side gradually, or restart clients that resolved the name once.
- **Quotas on a new account** are lower than on the old one. Request increases at the start.
- **Paying for both platforms** for months. Plan the end date of the old contract from the slowest wave.

## Verify

- A full rehearsal, rollback included, finished within the pause budget at least twice.
- Old-side access logs are empty for two weeks, then switch it off without deleting, then delete after a restored backup has been tested.
- Synthetic checks run from outside against both sides throughout, and show no gap.

## References

- [PostgreSQL logical replication restrictions](https://www.postgresql.org/docs/current/logical-replication-restrictions.html)
- [PostgreSQL logical replication of sequences](https://www.postgresql.org/docs/current/logical-replication-sequences.html)
- [Google SRE workbook: canarying releases](https://sre.google/workbook/canarying-releases/)
