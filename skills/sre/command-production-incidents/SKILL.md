---
name: command-production-incidents
description: Run a live production incident as incident commander, covering declaration, role assignment, mitigation-first decisions, hypothesis tracking and handover. Use when production is down now, when ten people are debugging in one channel with nobody deciding, or when defining severity levels and on-call roles. Not for customer messaging (communicate-during-outages) or for multi-day executive-level crises (lead-major-incident-recovery).
license: MIT
metadata:
  subcategory: incidents
  technologies: any
  stage: operate
  level: senior
  environment: production
  tools: incident channel, video bridge, incident document
  outputs: declared incident, role list, decision log, all-clear criteria
  related: communicate-during-outages, write-blameless-postmortems, lead-major-incident-recovery, recover-from-failed-deployment, write-operational-runbooks
  version: '1.0'
  provenance: original
---

# Command production incidents

End state: harm to users stopped by the quickest reversible action, one person deciding at any moment, and a timeline good enough to learn from.

## Workflow

### First ten minutes

1. **Declare.** Say "I am incident commander" in a new dedicated channel. Declaring early and closing in five minutes costs nothing; declaring at minute 40 costs the 40 minutes.
2. **Set severity from user impact**, not from how alarming the graph looks. If unsure between two levels, take the higher and downgrade later.
3. **Assign by name**: one operations lead who makes changes, one communications lead, one scribe. In a small team you may hold two roles, but the person typing commands should not also be commanding.
4. **Ask "what changed?"** Check deploys, flags, config, infrastructure changes, certificate expiry, traffic mix and provider status for the hour before onset.
5. **Mitigate before understanding.** Try in order of speed and reversibility: disable the flag, roll back, shift traffic away, shed or rate-limit, scale up, restart. A recent deploy coinciding with onset is reason enough to roll back.
6. **Capture evidence in parallel if it takes under two minutes**: a thread or heap dump, one instance pulled from rotation and left running.

### Running it

- **Work a loop of about 15 minutes**: current impact, hypotheses with owners, action in progress, next checkpoint time. Say it aloud and post it.
- **One change at a time**, announced before and after. Two simultaneous fixes leave you not knowing which to keep, and one may be making things worse.
- **Assign questions, not topics**: "Ana, is the replica lag on db-3 above 30 s, answer by 14:10", rather than "someone look at the database".
- **Decide with consent, not consensus**: "I plan to fail over at 14:15; any strong objection?" Silence is agreement.
- **Set a pivot time.** If a mitigation shows no effect after its expected delay, revert it and take the next option.
- **Hand over at about four hours**, explicitly: "You are now incident commander", acknowledged in the channel, with a written summary.

## Decisions

| Situation | Choose |
|---|---|
| Roll back or fix forward | Back, unless a migration made the old version incompatible or the rollback path is untested |
| Fail over the database | Only when the primary's fault is confirmed and replica lag is known, since lag is lost data |
| Suspected intrusion | Do not reboot or clean; bring in security and preserve state |
| Data being corrupted | Stop writes even though that raises visible downtime |

## Pitfalls

- **The commander debugging.** Once you open a terminal, nobody is watching the clock. Delegate it or transfer command.
- **Fixating on the first theory.** Ask what evidence would disprove it, and give one person a rival hypothesis.
- **Executives joining and redirecting work.** Send them to the communications lead; anyone overriding the commander takes the role formally.
- **Declaring victory on a dip.** Queues drain, caches refill and retries surge. Hold monitoring for at least one full cycle of whatever triggered it.
- **Leaving temporary changes in place**: raised limits, disabled jobs, silenced alerts. Track each with an owner before closing.

## Verify

- All-clear requires the user-facing indicator back in range for an agreed period, backlogs drained and mitigations listed, not merely alerts green.
- The log holds onset, detection, declaration, each change with its effect, mitigation and resolution times.
- Run a game day each quarter in which a new person commands; measure minutes from alert to declared roles.

## References

- [Google SRE Workbook: Incident response](https://sre.google/workbook/incident-response/)
- [PagerDuty incident response guide: during an incident](https://docs.pagerduty.com/ops-guides/incident-response-guide/during-an-incident)
