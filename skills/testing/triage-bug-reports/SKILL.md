---
name: triage-bug-reports
description: Turn incoming bug reports into decisions by separating observation from diagnosis, setting severity from measured impact, finding duplicates and requesting the one missing fact. Use when a bug backlog is unmanageable, everything is marked high priority, tickets are closed as "cannot reproduce", support escalations bypass the queue, or a report just says it does not work. Not for community contributions and maintainer load; see triage-open-source-issues.
license: MIT
metadata:
  subcategory: reliability
  technologies: any
  stage: operate
  level: mid
  environment: any
  tools: issue tracker, error tracking, logs
  outputs: severity table, triaged reports with next action, closed duplicates
  related: reduce-bugs-to-minimal-reproductions, triage-open-source-issues, bisect-regressions-with-git, symbolicate-and-triage-mobile-crashes, turn-vague-requests-into-testable-requirements
  version: '1.0'
  provenance: original
---

# Triage bug reports

End state: every report has one of five outcomes within a working day (fix now, scheduled, needs one named fact, duplicate, will not fix), and the reason is written down.

## Workflow

First pass, two minutes per report:

1. **Look for harm that cannot wait**: data loss or corruption, exposure of someone else's data, money moved wrongly, no way to sign in. These skip the queue. Suspected security reports leave the public tracker immediately.
2. **Separate what was seen from what was concluded.** "The cache is broken" is a theory. "Saved an address, reloaded, saw the old one" is a report. Keep the reporter's words and add yours below.
3. **Find it in telemetry before asking questions.** Account id and time with zone usually locate the request, version and stack trace. Asking for details you already hold costs a day each time.
4. **Search for duplicates by top application frame or error code**, not by title. Link to the oldest report that contains a reproduction, and carry over any new environment detail.

## Severity from impact

| Severity | Condition | Response |
|---|---|---|
| 1 | Irreversible harm, or a core journey unusable without a workaround | Work starts now; roll back first if a release caused it |
| 2 | A core journey fails for a segment, or the workaround is painful | This iteration |
| 3 | A secondary function fails, workaround acceptable | Scheduled or declined within a month |
| 4 | Cosmetic, or a rare condition with no loss | Fix while nearby, or close |

Severity describes harm and changes only with facts. Priority describes order and belongs to the product owner. Merging the two is why everything becomes "high".

**Count affected users from logs, not from tickets.** Few users complain; a defect with one ticket can affect thousands, and ten tickets may come from one loud account.

## When information is missing

Ask for one thing, and say how to get it: "Which of these two screens did you see?" or "Open Help, About, and paste the version line." State when the ticket will close without a reply, and that a reply reopens it.

"Cannot reproduce" is acceptable only with a record of what was tried: version, account type, data, platform. If telemetry confirms that the failure occurs, the right outcome is "add logging at X", not closure.

## Is it a regression?

Check whether the previous release behaves the same. A regression in the newest release outranks an older bug of equal severity: the cause is recent, the author remembers it, and rollback is possible.

## Reducing a large backlog

1. Close items whose feature no longer exists.
2. Group by component and error signature. Fix the signature, close the group.
3. Close severity 4 items older than a year with an honest message. They remain searchable.
4. Reproduce the remaining severity 1 and 2 items on the current version. A surprising number are already fixed.

## Pitfalls

- **Severity set by who shouted.** Record the customer's importance in a separate field.
- **"Fixed in the latest version"** without confirming the cause closes bugs that return.
- **Reassigning in circles.** After two transfers, the current holder keeps it until the cause is known.
- **Bundled reports.** Split them, or the ticket never closes.
- **Screenshots of text** lose the request id. Ask for the text once and put it in the template.

## Verify

- Give ten reports to two people independently. Severities agree on at least eight; otherwise the table is ambiguous.
- Median time to first decision is under one working day, and tickets waiting for the reporter have an expiry date.
- For last month's severity 1 defects, check how long the first report waited unnoticed.

## References

- [How to Report Bugs Effectively](https://www.chiark.greenend.org.uk/~sgtatham/bugs.html)
- [Chromium: triage best practices](https://www.chromium.org/for-testers/bug-reporting-guidelines/triage-best-practices/)
