---
name: investigate-security-incidents
description: Investigate a suspected compromise by scoping, building an evidence-backed timeline, containing in the right order and confirming eviction. Use when a credential was abused, an unknown IAM user or process appears, GuardDuty or EDR raises a serious alert, data turns up online, or someone asks "were we breached and what did they get". Not for outages; see command-production-incidents.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, linux, cloud
  stage: operate
  level: senior
  environment: cloud, linux
  tools: aws cli, log search
  outputs: incident timeline, scope statement, containment log, eviction evidence, notification facts
  related: preserve-forensic-evidence, command-production-incidents, build-security-detection-rules, write-blameless-postmortems, remove-leaked-secrets-from-repositories
  version: '1.0'
  provenance: original
---

# Investigate security incidents

End state: you can say how they got in, what they touched, when it ended and how you know, with a source behind each statement and gaps labelled as gaps.

## Workflow

1. **Open a private channel and a log.** Every action and finding gets a UTC time, author and evidence link. Assume the attacker can read normal chat and email until shown otherwise.
2. **Preserve before you change.** Extend log retention now, and snapshot affected systems as described in `preserve-forensic-evidence`. Deleting the rogue user first destroys leads.
3. **Pivot from the first fact.** From the indicator, list everything that identity, address and session did, then everything that touched those objects. Repeat until a round adds nothing.
4. **Keep hypotheses with disconfirming tests.** "Key leaked from the laptop" predicts use from other addresses only after a certain date; check it.
5. **Contain as one coordinated move** once you know the main footholds, unless damage is under way. Then act at once and accept losing visibility.
   - Disable credentials and also invalidate sessions already issued.
   - Isolate hosts at the network; do not power them off.
   - Block persistence: new users, keys, OAuth grants, mail-forwarding rules, trust policies, scheduled tasks, CI workflow files.
6. **Bound the scope.** For each data store ask three things: could they reach it, did they access it, can the logs prove it? No logs means "cannot exclude", not "no".
7. **Evict, rebuild from known-good sources, rotate everything the compromised hosts held**, then watch for return for several weeks.

First queries on AWS for a suspicious principal:

```bash
aws cloudtrail lookup-events \
  --lookup-attributes AttributeKey=Username,AttributeValue="$NAME" \
  --start-time "$START" --max-results 50
aws iam list-access-keys --user-name "$NAME"
```

Run them in every region; `lookup-events` is regional and holds only 90 days of management events.

## Decisions

- Active exfiltration or destruction: contain now, investigate afterwards.
- Quiet, long-lived access: spend hours scoping before moving, because partial eviction teaches the intruder what you know.
- Ransomware signs or nation-state indicators: bring in an external responder through counsel or the insurer before touching systems.

## Notification clocks

Give legal the facts early; they decide. Under EU and UK GDPR, a personal-data breach likely to pose a risk goes to the authority within 72 hours of becoming aware. NIS2 entities in the EU owe an early warning within 24 hours of becoming aware, a notification within 72 hours and a final report within a month of that notification (Article 23). US listed companies file within four business days of judging an incident material, and US states have their own laws.

## Pitfalls

- **Deactivating an AWS access key leaves temporary sessions alive.** For roles, attach the revoke-sessions policy that denies tokens issued before now (`aws:TokenIssueTime`). Password resets likewise leave OAuth refresh tokens working in many products.
- **Mixed time zones and clock drift** reorder cause and effect. Convert at entry.
- **The first malicious event found is rarely the first that happened.**
- **`sourceIPAddress` may be an AWS service name**, when a service acted for the principal.
- **Attribution talk** consumes the people you need for scoping.

## Verify

- An independent reviewer rebuilds the timeline from linked evidence and reaches the same entry point.
- Attempting to use each revoked credential and session fails.
- New detections exist for the techniques seen, and fire when replayed safely.

## References

- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final)
- [AWS: revoke IAM role sessions](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)
- [GDPR Articles 33 and 34](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
