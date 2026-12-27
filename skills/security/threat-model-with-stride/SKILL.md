---
name: threat-model-with-stride
description: Threat model a feature or system with a data-flow diagram, STRIDE per element and a ranked list of mitigations tied to tests. Use when a design adds a trust boundary, a new external integration, file intake, payments or admin powers, when a reviewer asks "what could go wrong here", or before a security review. Not for assessing privacy risk to individuals; see conduct-privacy-impact-assessment.
license: MIT
metadata:
  subcategory: design
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: diagram as code
  outputs: data-flow diagram, threat table, mitigation tickets, accepted-risk record
  related: design-security-boundaries-and-sandboxing, write-security-regression-tests, conduct-privacy-impact-assessment, write-technical-design-docs, scope-authorized-penetration-tests
  version: '1.0'
  provenance: original
---

# Threat model with STRIDE

End state: one diagram that matches what is deployed, a short table of threats each marked mitigate, accept, transfer or remove, and a test or alert behind every "mitigated".

## Discover

- Draw from evidence, not memory: route tables, IaC, queue subscriptions, IAM roles, outbound hostnames. Compare with the design document; the differences are usually the interesting threats.
- Add the flows people forget: webhooks, CI deploying to production, support impersonation, analytics exports, backups, and the vendor with a read replica.

## Workflow

1. **Bound the session** to one feature and about 90 minutes. A whole-company model produces a poster, not tickets.
2. **Draw processes, stores, external entities and flows**, then trust boundaries wherever the identity, privilege or operator changes. A network segment is not automatically a boundary; a tenant change inside one process is.
3. **Walk only flows that cross a boundary first**, applying the categories that fit the element:

   | Element | Apply |
   |---|---|
   | External entity | Spoofing, Repudiation |
   | Process | All six |
   | Data store | Tampering, Information disclosure, Denial of service; Repudiation if it holds logs |
   | Data flow | Tampering, Information disclosure, Denial of service |

4. **Write threats as sentences with an actor and a consequence**: "A partner with valid credentials submits another partner's payout ID and receives its bank details." "Spoofing on API" cannot be fixed or tested.
5. **Rank by reach and consequence** with three buckets. Ask whether the attacker needs an account, an insider role, or nothing. Numeric scoring such as DREAD gives false precision and burns the meeting.
6. **Pick a response.** Prefer removing the asset or the flow to adding a control around it.
7. **Attach evidence**: test name, alert name or config check for each mitigation; owner and expiry date for each acceptance.

## Decisions

- Two components share credentials, host and deployers: treat them as one process, or the diagram invents a boundary that does not exist.
- More than about 15 threats on one flow: the element is too coarse; split it.
- Mitigation belongs to another team: record it as an assumption and get them to confirm it in writing.

## Pitfalls

- **Elevation of privilege gets skipped** because the discussion centres on outsiders. Repeat the walk as an ordinary logged-in customer; most real findings come from that pass.
- **"TLS" as the answer to every flow threat.** It covers the wire, not the honest-looking peer at the end.
- **Repudiation treated as logging.** Logs an administrator can edit do not settle a dispute.
- **Stale models.** Store the diagram as text beside the code and reopen it when a pull request changes a boundary, not on a calendar.

## Verify

- An engineer absent from the session traces one real request through the diagram without finding a missing hop.
- For three "mitigated" rows, disable the control in a test environment and watch the named test fail.
- Every accepted risk names a person who had authority to accept it.

## References

- [OWASP threat modeling cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html)
- [Microsoft: STRIDE threat categories](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats)
- [Threat Modeling Manifesto](https://www.threatmodelingmanifesto.org/)
