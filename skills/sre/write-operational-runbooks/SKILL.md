---
name: write-operational-runbooks
description: Write runbooks that a tired, unfamiliar on-call engineer can execute, with triage branches, copy-paste commands, expected output and rollback. Use when an alert has no runbook, when only one person knows how to fix something, when existing docs are stale architecture essays, or when preparing a service for on-call handover.
license: MIT
metadata:
  subcategory: alerting
  technologies: markdown, any
  stage: operate
  level: mid
  environment: any
  tools: shell, wiki or git
  outputs: runbook per alert, tested commands, review schedule
  related: eliminate-alert-fatigue, command-production-incidents, plan-deployment-rollbacks, build-grafana-dashboards
  version: '1.0'
  provenance: original
---

# Write operational runbooks

End state: someone who has never touched the service can stop user harm within 15 minutes from the alert link alone, or knows exactly whom to call and what to tell them.

## Workflow

1. **One runbook per alert, linked from `runbook_url`.** Name it after the alert, not after the component, since the alert name is what the reader has in hand.
2. **Watch the expert do it.** Have them handle a real or simulated case while you record each command and each *reason*. Interviews omit the check they perform without thinking.
3. **Order by the reader's needs**

   ```text
   1. Impact: what users see while this fires; how bad if ignored for an hour
   2. Confirm: one query or command that tells real from false alarm
   3. Mitigate: fastest safe action to stop harm, before any diagnosis
   4. Branch: "if you see X, go to A; if Y, go to B; neither, escalate"
   5. Escalate: named rota, after how many minutes, with what evidence
   6. Undo: how to reverse every action above
   7. Background: links only
   ```

4. **Make each command safe to paste.** Set variables at the top, use placeholders that fail loudly, print the target before acting, and give the read-only form first:

   ```bash
   : "${CLUSTER:?set CLUSTER first}" "${NS:?set NS first}"
   kubectl --context "$CLUSTER" -n "$NS" get deploy checkout -o wide
   kubectl --context "$CLUSTER" -n "$NS" rollout undo deploy/checkout
   kubectl --context "$CLUSTER" -n "$NS" rollout status deploy/checkout --timeout=180s
   ```

5. **Show expected output beside each command**, including what a healthy result looks like. Without that, the reader cannot tell whether step 2 worked.
6. **Label side effects in the step itself**: "drops about 200 in-flight uploads", "takes 8 minutes, do not interrupt", "cannot be undone, get a second person".
7. **Promote to automation** any branch that has run unchanged three times. A runbook with no judgement in it is a script waiting to be written.

## Pitfalls

- **Diagnosis before mitigation.** Long investigative sections at the top extend outages. Preserve one piece of evidence (heap dump, one bad instance removed from rotation), mitigate, then investigate.
- **Commands that depend on the author's shell**: aliases, a default kube context, VPN state, personal permissions. State the required role and how to get break-glass access.
- **Stored inside what failed.** A wiki hosted on the affected cluster or behind the broken SSO is unreachable when needed. Keep an offline or second-provider copy.
- **Restart as the universal answer** without a limit. Write "once; if it recurs within an hour, escalate", or a leak is masked for months.
- **Screenshots of consoles** go stale and cannot be searched or pasted.
- **Hard-coded hostnames.** Give the lookup command, not last year's primary.

## Verify

- Run a drill: a newcomer executes it in staging while the author stays silent. Every question asked is an edit.
- CI checks that each alert rule has a `runbook_url` and that the target exists.
- After each use, the incident review asks one question: which step was wrong or missing? The fix is due within the week.
- Show "last executed" with a date at the top. Older than six months means schedule a drill.

## References

- [Google SRE Workbook: On-call](https://sre.google/workbook/on-call/)
- [Google SRE Workbook: Incident response](https://sre.google/workbook/incident-response/)
