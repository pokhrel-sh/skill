---
name: engineer-for-hipaa-safeguards
description: Turn the HIPAA Security Rule into concrete engineering controls, evidence and vendor boundaries for systems holding US electronic protected health information. Use when a hospital sends a security questionnaire, someone claims encryption is optional because it is addressable, a tool without a BAA receives patient data, or breach timing is unclear. Not for removing identifiers; see deidentify-health-records.
license: MIT
metadata:
  subcategory: healthcare
  technologies: any
  stage: design
  level: senior
  environment: us healthcare
  tools: none
  outputs: phi data map, control matrix with evidence, incident timeline
  related: deidentify-health-records, design-tamper-evident-audit-trails, encrypt-and-audit-database-access, redact-sensitive-data-from-logs, threat-model-with-stride
  version: '1.0'
  provenance: original
---

# Engineer for HIPAA safeguards

End state: a map of where protected health information (PHI) flows, a control for each Security Rule standard with evidence that it operates, and no vendor on the path without a business associate agreement (BAA).

Scope is US federal law, 45 CFR Parts 160 and 164. There is no official HIPAA certification of software. Whether you are a covered entity or business associate, and what your risk analysis concludes, needs a privacy officer or counsel. State law and 42 CFR Part 2 (substance use disorder records) may be stricter.

## Workflow

1. **Map PHI**, including places engineers forget: URLs, push notification text, error trackers, analytics events, support tickets, LLM prompts, queue payloads, backups, laptops.
2. **Cut the path.** For each vendor receiving PHI, either sign a BAA covering that specific service or stop sending. Cloud providers' BAAs apply only to their listed eligible services.
3. **Write the risk analysis** required by § 164.308(a)(1)(ii)(A) before choosing controls. The rest of the rule leans on it.
4. **Implement § 164.312 and collect proof:**

   | Standard | Status | Engineering evidence |
   |---|---|---|
   | Unique user identification | Required | No shared logins, including database and break-glass accounts |
   | Emergency access procedure | Required | Tested break-glass path that alerts |
   | Automatic logoff | Addressable | Session expiry on the server side |
   | Encryption at rest | Addressable | Key policy, storage configuration export |
   | Audit controls | Required standard | Read events as well as writes, with user, patient and time |
   | Transmission encryption | Addressable | TLS scan, internal hops included |

5. **Review access logs on a schedule** and record the review. Logs nobody reads do not show that activity is examined.
6. **Prepare the incident clock.** A business associate notifies the covered entity without unreasonable delay and within 60 calendar days of discovery (§ 164.410). Contracts often demand days, so the contract sets your on-call target.
7. **Keep required documentation six years** (§ 164.316(b)(2)). That covers policies and assessments; it is not a medical record retention rule, which is state law.

## Decisions

- **"Addressable" is not optional.** Under § 164.306(d) you implement it if reasonable and appropriate, or document why not and adopt an equivalent alternative. For a new cloud system there is rarely a defensible reason to skip encryption.
- **Why encrypt anyway:** breach notification covers *unsecured* PHI. Loss of properly encrypted data with keys intact generally avoids notification.

## Changes to track

- A Security Rule overhaul proposed in January 2025, making encryption and multi-factor authentication mandatory, is still a proposal; the federal agenda showed July 2027 for final action. Build to it, but do not call it law.
- The Privacy Rule amendments published 19 November 2026 (91 FR 74848) take effect 19 January 2027, with compliance by 19 July 2027. They cut the time to answer a patient's access request to 15 calendar days, with one 30-day extension. Export tooling should target that.

## Pitfalls

- Patient names in object keys or URL paths leak into CDN and proxy logs outside the encrypted payload.
- A user ID plus the domain of an oncology clinic can itself be PHI. Third-party marketing pixels on logged-in pages are a frequent cause of enforcement.
- Production copies in staging bring staging into scope.
- An audit log that stores full record contents becomes a second, less protected chart.

## Verify

- Seed a synthetic patient with an unusual surname, use the product for a day, then search every vendor and log for it.
- Ask "who viewed patient X in March?" and answer from the audit store within minutes.
- Exercise break-glass and confirm that the alert and the follow-up review both happen.
- Sample five controls and hand their evidence to someone outside the team; they should be able to confirm operation without a meeting.

## References

- [45 CFR 164.312, technical safeguards](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164/subpart-C/section-164.312)
- [45 CFR 164.306, security standards general rules](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164/subpart-C/section-164.306)
- [45 CFR 164.410, notification by a business associate](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164/subpart-D/section-164.410)
- [2026 Privacy Rule amendments](https://www.federalregister.gov/d/2026-23429)
