---
name: remediate-reported-vulnerabilities
description: Take a vulnerability report from confirmation to a complete fix, including variant search, exploitation review, backports, private patching and proof. Use when a pentest finding, bug bounty submission or scanner result lands on your code, a past fix was bypassed, or a security patch must be prepared without tipping off attackers. Not for third-party CVEs; see triage-dependency-vulnerabilities.
license: MIT
metadata:
  subcategory: operations
  technologies: git, any
  stage: maintain
  level: senior
  environment: any
  tools: git, semgrep
  outputs: confirmed root cause, patch with regression test, variant list, exploitation review, release note
  related: run-coordinated-vulnerability-disclosure, write-security-regression-tests, triage-dependency-vulnerabilities, investigate-security-incidents, review-code-for-correctness-risks
  version: '1.0'
  provenance: original
---

# Remediate reported vulnerabilities

End state: the root cause is removed everywhere it occurs, supported versions are patched, you know whether anyone used it, and the reporter agrees it is fixed.

## Workflow

1. **Acknowledge and restrict.** Move the report to a private tracker, limit access, and give the reporter a named contact and a date for the next update.
2. **Reproduce in an isolated environment** with your own data. Stop at proof; do not explore further into production. If you cannot reproduce it, ask for the request ID, account and time.
3. **Rate by worst credible use**, not by the demonstration. Reporters often show a harmless variant of something serious.
4. **Contain while you fix** if exposure is real: disable the feature, narrow the route, add an edge rule. State openly in the ticket that this is temporary; filters get bypassed.
5. **Name the root cause as a missing invariant**: "exports are fetched by ID without the requester's tenant", not "endpoint lacks a check".
6. **Hunt variants before writing the patch.**
   - Same function, other callers.
   - Same mistake, other modules; write a semgrep rule for the pattern.
   - Same author, same week, same copied snippet.
   - Older API versions, mobile endpoints, background jobs.
7. **Write the failing test first**, then fix at the lowest layer that enforces the invariant for all callers.
8. **Look for past exploitation** in logs across the whole period the flaw was live. `git log -S` finds when it was introduced. Evidence of use hands over to incident response.
9. **Prepare the release privately.** Backport to supported branches, use neutral commit messages until release, and avoid pushing the fix to a public branch days before the build ships: the diff is the advisory.
10. **Ask the reporter to retest**, then disclose.

## Decisions

| Situation | Response time to start from |
|---|---|
| Being exploited, or trivially exploitable without login | Contain in hours, fix within days |
| Needs an account; crosses tenants or roles | Fix within one to two weeks |
| Needs unusual conditions, limited data | Normal cycle, within a quarter |
| Hardening suggestion with no path to harm | Backlog; tell the reporter why |

Contracts and regulation may set shorter clocks. In the EU, manufacturers of products with digital elements must report actively exploited vulnerabilities under the Cyber Resilience Act; get legal review early.

## Pitfalls

- **Fixing the payload.** Blocking the submitted string leaves the flaw and invites a second bounty for the same bug.
- **Disputing severity with the reporter** before understanding the mechanism. Ask what else they think it enables.
- **Data already harmed.** Stored scripts, forged records and leaked tokens remain after the code is corrected; plan cleanup and rotation.
- **A regression through refactor or merge.** Fixes on a release branch that never reach main are rediscovered a year later.
- **Cached or old clients** still using the vulnerable path, especially mobile versions you cannot recall.

## Verify

- The new test fails on the vulnerable commit and passes after the fix, on every supported branch.
- The variant rule returns zero unexplained matches and stays in CI.
- Reproduction steps from the original report fail against production after deployment.
- The ticket records the live window, the log query used, and its result.

## References

- [OWASP vulnerability disclosure cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Vulnerability_Disclosure_Cheat_Sheet.html)
- [NIST SP 800-218 Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final)
- [EU Cyber Resilience Act, Regulation 2024/2847](https://eur-lex.europa.eu/eli/reg/2024/2847/oj)
