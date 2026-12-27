---
name: eliminate-alert-fatigue
description: Audit a noisy on-call rotation and cut its pages by deleting, demoting, grouping and fixing alerts using firing data. Use when on-call is woken for things that resolve themselves, people mute the channel, one outage sends two hundred notifications, or real incidents are missed among noise. Not for designing SLO-based paging; see write-burn-rate-alerts.
license: MIT
metadata:
  subcategory: alerting
  technologies: alertmanager, prometheus, pagerduty
  stage: maintain
  level: mid
  environment: any
  tools: amtool, paging provider export
  outputs: alert audit table, pruned rules, routing and inhibition config
  related: write-burn-rate-alerts, write-operational-runbooks, command-production-incidents, write-promql-queries
  version: '1.0'
  provenance: original
---

# Eliminate alert fatigue

End state: at most two incidents per shift, each requiring a human now, with everything else a ticket, a dashboard or gone.

## Workflow

1. **Export 30 to 90 days of pages** and compute per alert name: count, share acknowledged, share where someone acted, median time to auto-resolve, share out of hours. Without the paging tool, Prometheus knows how long each fired:

   ```promql
   sort_desc(sum by (alertname) (count_over_time(ALERTS{alertstate="firing",severity="page"}[30d])))
   ```

   This counts evaluation samples, so it ranks by time spent firing, not by number of notifications.
2. **Expect concentration.** A handful of names usually produce most of the volume. Fix those before touching the rest.
3. **Decide each one**

   | Evidence | Action |
   |---|---|
   | Nobody acted in 90 days | Delete. If that feels unsafe, demote to a ticket with a removal date |
   | Resolves in under 10 minutes unaided | Longer window or burn-rate form |
   | Always the same manual step | Automate the step, then alert only when the automation fails |
   | Cause-based (CPU high, pod restarted) while a symptom alert exists | Dashboard only |
   | Real but not urgent | Ticket queue reviewed daily |
   | Fires alongside others in the same incident | Group or inhibit |

4. **Group and inhibit.**

   ```yaml
   route:
     receiver: tickets
     group_by: [alertname, cluster, service]
     group_wait: 30s
     group_interval: 5m
     repeat_interval: 4h
     routes:
       - matchers: ['severity="page"']
         receiver: pager
   inhibit_rules:
     - source_matchers: ['alertname="ClusterUnreachable"']
       target_matchers: ['severity=~"page|ticket"']
       equal: [cluster]
   receivers:
     - name: pager
     - name: tickets
   ```

5. **Set the entry bar for new pages**: names a user-visible symptom or an imminent hard limit, has a runbook link, states the action, and has run as a ticket for two weeks.
6. **Reserve time after each shift** to fix the noisiest alert of that shift, and report pages per shift as a team metric alongside delivery.

## Pitfalls

- **Raising thresholds blindly.** Moving CPU from 80% to 95% only delays the same useless page. Ask what a user would notice.
- **Grouping by `instance`** defeats grouping. `group_by: ['...']` disables aggregation entirely.
- **Flapping.** Alerts near a threshold resolve and refire, each a new page. Use `keep_firing_for` in the rule, or a lower clear threshold, before lengthening `for`.
- **`equal` with a missing label.** Alertmanager treats labels absent on both sides as equal, so a mistyped label name can inhibit everything.
- **Silences as storage.** A permanent silence is an undeleted alert. List them with `amtool silence query` and cap their duration.
- **Deleting an alert that nobody acts on because the runbook is missing.** Check whether the ignored alert preceded an incident before removing it.

## Verify

- `amtool config routes test --config.file=alertmanager.yml severity=page service=checkout` returns the intended receiver, for one example per team.
- Replay past incidents against the new set: every user-visible one must still page at least once.
- Compare pages per shift and the share acted upon four weeks later. If pages fell but customer-reported incidents rose, you removed signal.
- A deliberately failing dead-man alert (always firing, checked by an external service) proves the notification path itself works.

## References

- [Google SRE Workbook: Being on-call](https://sre.google/workbook/on-call/)
- [Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/)
- [Prometheus alerting practices](https://prometheus.io/docs/practices/alerting/)
