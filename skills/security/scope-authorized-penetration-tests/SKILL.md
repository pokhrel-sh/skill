---
name: scope-authorized-penetration-tests
description: Plan and scope an authorised penetration test with written permission, rules of engagement, realistic access, safety limits and usable reporting. Use when buying a pentest for SOC 2 or a customer, a tester asks for scope and credentials, last year's report was just scanner output, or testing touches cloud and third-party systems. Not for handling reports from strangers; see run-coordinated-vulnerability-disclosure.
license: MIT
metadata:
  subcategory: operations
  technologies: any
  stage: test
  level: senior
  environment: any
  tools: none
  outputs: authorisation letter, rules of engagement, target list, test accounts, retest plan
  related: threat-model-with-stride, remediate-reported-vulnerabilities, run-coordinated-vulnerability-disclosure, find-broken-object-level-authorization, build-security-detection-rules
  version: '1.0'
  provenance: original
---

# Scope authorised penetration tests

End state: signed permission from everyone who owns a target, testers spending their days on your real risks, and findings that arrive ready to fix and retest.

## Workflow

1. **Write the question.** "Can one tenant read another's data?" or "what can a stolen support laptop reach?" yields more than "test the app". Take questions from the threat model.
2. **List targets by exact identifier**: hostnames, address ranges, account IDs, app versions, repositories. List exclusions the same way, with reasons.
3. **Get authority in writing** from the legal owner of each asset. A customer, landlord or SaaS vendor cannot be tested on your signature. The letter names testers, source addresses, dates and a 24-hour contact.
4. **Check provider rules.** AWS allows testing of listed services without prior approval but forbids denial of service and other activities; Azure and Google Cloud publish their own terms. Many SaaS and payment vendors require a request.
5. **Choose the access level.** Default to credentialed with documentation and, ideally, source code. Paying experts to guess endpoints for a week is poor value.
6. **Prepare**: two tenants with several roles each, seeded data that looks real but is not, API specification, and an engineer reserved for questions. Missing accounts are the usual reason day one is lost.
7. **Set limits**: no denial of service, no social engineering unless separately agreed, no persistence left behind, request-rate ceiling, stop on first proof of access to real personal data, and call at once on a critical finding or signs of someone else's intrusion.
8. **Agree the deliverable**: reproduction steps, affected component, root cause, impact in your context, retest included, encrypted delivery, and deletion of data by a stated date.

## Decisions

| Goal | Shape |
|---|---|
| Compliance evidence and general assurance | Credentialed application and API test, annual and after major change |
| Validate tenant isolation or payments | Narrow scope, source-assisted, more days |
| Test detection and response | Objective-based exercise, few people informed |
| Cheap broad coverage | Your own scanning; do not buy it as a pentest |

Production or staging? Staging if it matches production in configuration and identity setup. Otherwise production with tighter limits, business-hours testing and a rollback contact.

## Pitfalls

- **Wildcard scope** such as `*.example.com` includes hosts run by vendors, among them your status page and help desk.
- **WAF left in the way, or silently switched off.** Test the application with testers allowlisted, then spot-check top findings through the WAF. State both results.
- **Blue team unaware or over-aware.** Tell a named few; let the rest respond normally, with a code phrase that ends an escalation.
- **Test artefacts survive**: accounts, uploaded files, keys. Require a list and remove them.
- **Severity by CVSS alone.** Agree beforehand that your context can move ratings, with reasoning recorded.
- **Unlawful access statutes** differ by country, and cross-border teams add more. Have counsel review the letter.

## Verify

- Before start, one tester logs in with each account and reaches each target from the declared address.
- Compare test timestamps with your alerts, and log every action that nobody noticed as a detection gap.
- After fixes, the tester retests and issues a dated letter; findings without a code or configuration change remain open.

## References

- [NIST SP 800-115](https://csrc.nist.gov/pubs/sp/800/115/final)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [AWS penetration testing policy](https://aws.amazon.com/security/penetration-testing/)
