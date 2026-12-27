---
name: lead-major-incident-recovery
description: Lead a recovery lasting days across many teams after region loss, ransomware, mass data corruption or a failed platform, with a restore order, throughput arithmetic, shifts and exit criteria. Use when services must be rebuilt rather than rolled back, or backlogs and inconsistent data remain after mitigation. Not for the first hours of command; see command-production-incidents.
license: MIT
metadata:
  subcategory: organization
  technologies: any
  stage: operate
  level: staff
  environment: production
  tools: none
  outputs: recovery board, restore order, shift plan, exit report
  related: command-production-incidents, exercise-disaster-recovery, investigate-security-incidents, communicate-during-outages, write-blameless-postmortems
  version: '1.0'
  provenance: original
---

# Lead a major incident recovery

End state: services return in dependency order with verified data, people are rested enough to make decisions, and the organisation knows exactly what is still degraded or lost.

## Discover

- Establish the last known-good point for each datastore and *how you know*. After an intrusion or silent corruption, the newest backup may be contaminated.
- Ask whether an attacker could still have access. If so, isolate, preserve evidence and involve security, legal and the insurer before restoring anything. Rebuilding on the same credentials invites a repeat.
- Measure restore throughput with one real restore in the first hours. `40 TB / 500 MB/s` is about 22 hours before replay, index builds and checks.

## Workflow

1. **Separate roles for the long haul:** recovery lead (order and trade-offs), one lead per workstream, communications, a scribe, and someone responsible only for staffing and rest.
2. **Open one board and make it the sole truth:**

   ```text
   Capability: card payments      Priority: 1     Lead: NAME / relief: NAME
   Depends on: identity, secrets, orders DB
   State: lost | restoring | restored | validated | serving
   Data: good to 02:14 UTC; 41 min missing; replay source: provider report
   Next decision: accept the gap or wait 6 h      By: 14:00, by NAME
   ETA: 18:00-23:00
   ```

3. **Derive the order from dependencies, then business value.** Typically network and DNS, identity, secrets, observability and the deploy path, then datastores, then services. Look for cycles: the secrets store needs identity, which needs the database, whose password is in the secrets store. Break them with documented break-glass access.
4. **Restore beside the damaged copy, never over it.** It may hold the only recent writes, and it is evidence.
5. **Validate before serving:** row counts, latest timestamp per critical table, balance totals, a read-only trial by the business owner.
6. **Reopen gradually.** Cold caches and client retries can topple a healthy system. Admit traffic in steps, with retries limited and batch work paused.
7. **Calculate backlog drain:** `backlog / (processing rate - arrival rate)`. With 9M messages, 2,000/s processed and 1,500/s arriving, it takes 5 hours. Decide which messages have expired and should be discarded.
8. **Rotate on a schedule from day one.** Shifts of 8-12 hours, with a 30-minute overlap; the lead has a deputy who also sleeps. Written handover: state, open decisions, what not to touch.
9. **Update at fixed times,** even without progress: what works, what does not, next update. Give ranges for estimates.

## Decisions

| Choice | Rule |
|---|---|
| Accept data loss or wait for replay | The business owner decides, given both the count of affected records and hours of delay |
| Restore or rebuild from code | Rebuild when compromise is possible; restore when only hardware or operator error is involved |
| Partial service | Offer it if users can tell what is missing and writes will not worsen the inconsistency |

Personal data may start legal clocks. GDPR Article 33, for example, sets 72 hours from awareness to notify the authority where feasible. Counsel makes that determination; your duty is to supply timestamps early.

## Pitfalls

- **Everyone awake on the first night.** By hour 20 there is no fresh team, and exhausted people run destructive commands. Send half home immediately.
- **Restored announced as recovered.** Backlogs, reconciliation and disabled safeguards remain.
- **Temporary firewall rules, admin grants and skipped reviews.** Log each at creation, with a removal owner.
- **Executives requesting updates from engineers.** Direct all of them to the fixed bulletin.

## Verify

- Each capability moved to "serving" has a named business validator and timestamp.
- Records written during the gap are reconciled against an external source, with an itemised residue.
- A new backup of the restored system completes, and a test restore of it succeeds.
- Exit only when error rates hold at normal for a full daily peak, queues are at baseline, emergency access is revoked, and remaining work has owners outside the incident.

## References

- [Google SRE workbook: incident response](https://sre.google/workbook/incident-response/)
- [PagerDuty: complex incidents](https://docs.pagerduty.com/ops-guides/incident-response-guide/complex-incidents)
- [NIST SP 800-184, cybersecurity event recovery](https://csrc.nist.gov/pubs/sp/800/184/final)
