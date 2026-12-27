---
name: write-blameless-postmortems
description: Turn an incident into a factual timeline, a causal analysis beyond "human error", and a few owned changes that prevent recurrence. Use after an outage, data loss or near miss, when postmortems produce long action lists nobody finishes, when the same incident repeats, or when the draft names a person as the root cause.
license: MIT
metadata:
  subcategory: incidents
  technologies: any
  stage: maintain
  level: mid
  environment: any
  tools: incident log, metrics backend, issue tracker
  outputs: postmortem document, prioritised action items, follow-up review
  related: command-production-incidents, operate-error-budget-policies, write-operational-runbooks, prevent-cascading-failures
  version: '1.0'
  provenance: original
---

# Write blameless postmortems

End state: a reader who was not there understands why each decision looked sensible at the time, and the two or three changes with real preventive power have owners and dates.

## Workflow

1. **Draft within 48 hours.** Chat history scrolls, metrics are downsampled and memory rewrites itself. Export graphs as images with their query, because retention will delete the data.
2. **Build the timeline from systems first, people second.** Use UTC and link evidence for every entry. Mark five moments: trigger, first user impact, detection, mitigation, resolution. The gaps between them show where improvement pays.
3. **Quantify impact**: users or requests failed, minutes, orders lost, share of error budget, data affected. "Some errors" cannot be prioritised.
4. **Interview individually before the meeting.** Ask "what did you see, and what did you expect to happen?", not "why did you?". The second question invites justification.
5. **Analyse conditions, not one root cause.** Separate the trigger (a deploy, a config push) from the latent conditions that let it hurt (no canary, shared database, misleading dashboard). Ask at every step:
   - Why did this make sense to the person at that moment?
   - What normally stops this, and why did it not?
   - Would a different person have done the same? If so, it is the system.
6. **Cover what worked and where luck helped.** "It happened at 10:00 on a weekday" is a finding: the same fault at 03:00 has another outcome.
7. **Choose few actions and rank by strength**

   | Strength | Example |
   |---|---|
   | Strong | Make it impossible: script refuses production without a change ID; permission removed |
   | Medium | Contain or detect: canary halts at 1%, burn-rate page in 2 minutes |
   | Weak | Training, a warning in the wiki, "be more careful" |

   Include at least one strong or medium item. Each gets one named owner, a ticket and a date. Five completed beat twenty open.
8. **Review in a meeting of up to an hour**, with the document read beforehand, and publish widely inside the company.

## Pitfalls

- **Blame in disguise.** "The engineer failed to check" is counterfactual reasoning. Write what they did and what the tool displayed.
- **Stopping at the first cause.** Five whys follows one branch, and different facilitators find different roots. Branch where several conditions were jointly necessary.
- **"Add an alert" as every fix.** If ten postmortems each add alerts, on-call is the next incident.
- **Hiding names so carefully that the story fails.** Use roles such as "the on-call engineer", consistently.
- **Actions fed to a backlog.** Without a slot in the next sprint, most never ship. Tie them to the error budget policy.
- **Performance consequences.** If a review feeds an appraisal even once, later timelines turn vague. Agree this with management in advance.

## Verify

- Give the draft to someone in another team: can they explain why the trigger caused an outage and why it lasted that long?
- Search the text for "should have", "failed to" and "human error", and rewrite each occurrence.
- After 30 days check completion. After 90, test the strongest item by reproducing the trigger in staging and confirming it is now stopped.
- Tag postmortems by contributing condition and look for repeats every quarter.

## References

- [Google SRE Book: Postmortem culture](https://sre.google/sre-book/postmortem-culture/)
- [Google SRE Book: example postmortem](https://sre.google/sre-book/example-postmortem/)
- [Google SRE Workbook: Postmortem culture](https://sre.google/workbook/postmortem-culture/)
