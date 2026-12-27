---
name: build-security-detection-rules
description: Design, test and tune detections as code for SIEM or log platforms, mapped to ATT&CK, with true-positive tests and health checks. Use when alerts are mostly false positives, a rule has never fired and nobody knows whether it works, Sigma rules need converting, or a post-incident review asks for detection of a technique. Not for service reliability alerts; see write-burn-rate-alerts.
license: MIT
metadata:
  subcategory: operations
  technologies: sigma, siem, aws
  stage: implement
  level: senior
  environment: siem, cloud
  tools: sigma-cli
  outputs: versioned rules, test events, triage notes, telemetry health alerts
  related: investigate-security-incidents, eliminate-alert-fatigue, design-structured-logging, design-tamper-evident-audit-trails, harden-authentication-against-abuse
  version: '1.0'
  provenance: original
---

# Build security detection rules

End state: each rule states the behaviour it catches, has been seen to fire on a generated event this month, and leads an analyst to a decision in minutes.

## Workflow

1. **Start from attacker behaviour in your environment**, chosen from incidents, threat model and exposure, not from a vendor's list of 900 rules.
2. **Check the telemetry exists** with the needed fields, for all accounts and hosts, and measure ingest delay. CloudTrail events reach S3 in about five minutes on average, sometimes longer.
3. **Detect the step that is hard to avoid.** File hashes and addresses change hourly. Creating a persistence credential or disabling logging has to happen somewhere.
4. **Write the rule with context an analyst needs**:

   ```yaml
   title: CloudTrail logging stopped or reduced
   id: 6f0b1c1e-7a5e-4b8a-9d57-2f1f5f0f8f11
   status: test
   logsource:
     product: aws
     service: cloudtrail
   detection:
     selection:
       eventSource: cloudtrail.amazonaws.com
       eventName:
         - StopLogging
         - DeleteTrail
         - PutEventSelectors
     filter_pipeline:
       userIdentity.sessionContext.sessionIssuer.userName: terraform-deploy
     condition: selection and not filter_pipeline
   falsepositives:
     - Planned trail changes outside the pipeline
   level: high
   tags:
     - attack.t1685.002
   ```

5. **Backtest over 30 to 90 days** of data and read every hit. Estimate daily volume before enabling notification.
6. **Test with a real event**: run the action in a sandbox account and time from action to alert.
7. **Attach a triage note**: what it means, three queries to run, benign explanations seen before, when to escalate.
8. **Release as code** with review, and record outcome per alert so precision can be computed.

## Decisions

| Expected precision and impact | Route |
|---|---|
| High precision, high impact | Page |
| High precision, low impact | Ticket or automated response |
| Low precision, useful in combination | Risk score contributing to an entity-level alert |
| Low precision, no combination value | Hunt query or delete |

Base rates decide this. A rule that is right 99.9% of the time still yields a thousand false alarms on a million benign events a day.

## Pitfalls

- **Silence is ambiguous.** An empty dashboard may mean a broken parser, a renamed field or an expired API token. Alert when a log source's volume drops well below its normal level.
- **Scheduled searches on event time with a short window miss late data.** Query by ingest time, or overlap windows and deduplicate.
- **Allowlists by username** become the attacker's hiding place. Pair the principal with source, tool and action, and give entries an expiry.
- **Sigma matching is case-insensitive by default** while some backends are not; inspect the converted query.
- **ATT&CK coverage heat maps** count rules, not effectiveness. Mappings also rot: version 18 replaced data sources with detection strategies, and technique IDs move (disabling cloud logs was T1562.008 and is now T1685.002).
- **Success events ignored.** Failed logins are weather; the success after them is the story.

## Verify

- `sigma check rules/` passes in CI, and each rule ships with one matching and one non-matching sample event.
- A scheduled job performs a harmless version of the behaviour and fails if no alert arrives in the target time.
- Monthly: alerts, true positives and median triage time per rule. Rework or retire anything with no true positive and more than a few alerts per week.

## References

- [Sigma rule documentation](https://sigmahq.io/docs/basics/rules.html)
- [MITRE ATT&CK detection strategies](https://attack.mitre.org/detectionstrategies/)
- [Palantir alerting and detection strategy framework](https://github.com/palantir/alerting-detection-strategy-framework)
