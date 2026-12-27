---
name: communicate-during-outages
description: Write status page updates, customer messages and internal briefings during an outage, with timing, wording and approval rules. Use when users are asking "is it down", when deciding whether to post to the status page, when support gives conflicting answers, or when drafting updates while the cause is unknown. Not for directing the technical response; see command-production-incidents.
license: MIT
metadata:
  subcategory: incidents
  technologies: any
  stage: operate
  level: mid
  environment: production
  tools: status page, support desk macros
  outputs: status updates, internal briefing, resolution notice, message templates
  related: command-production-incidents, write-blameless-postmortems, lead-major-incident-recovery
  version: '1.0'
  provenance: original
---

# Communicate during outages

End state: customers hear it from you first, every update says what they can do and when the next one comes, and support, sales and the status page say the same thing.

## Workflow

1. **Post within about 10 minutes of confirmed user impact**, before the cause is known. An early "we are investigating" halts duplicate tickets; a perfect message at minute 50 reads as concealment.
2. **Fill four slots, in this order**: who is affected and what they see, what still works or a workaround, what you are doing in one clause, time of the next update.

   ```text
   Investigating - 14:12 UTC
   Some customers in the EU region cannot complete card payments and see
   "Payment unavailable". Orders already placed are not affected, and
   PayPal checkout is working. We are investigating.
   Next update by 14:40 UTC.
   ```

3. **Keep the promised time even with nothing new.** "No change; still working on failover; next update 15:10" preserves trust. Every 30 minutes suits a severe outage, hourly after mitigation.
4. **Move through states honestly**: Investigating, Identified, Monitoring, Resolved. Post "Monitoring" once the mitigation is in; hold "Resolved" until the indicators and backlogs are normal. Reopening costs more trust than waiting 30 minutes.
5. **Brief support and account teams first or simultaneously** with an internal version containing scope, ticket tag, approved wording, and what must not be said.
6. **Contact severely affected customers directly** when contracts require it, and confirm notification deadlines with legal. Suspected exposure of personal data starts regulatory clocks (72 hours to the supervisory authority under GDPR Article 33), so involve legal and privacy staff at suspicion, not at confirmation.
7. **Close with a resolution notice**: duration in UTC, what users experienced, whether data was lost, any action they must take, and a date for the full review if you publish one.

## Wording

| Instead of | Write |
|---|---|
| "Elevated error rates on the auth tier" | "Some users cannot sign in" |
| "A small number of users" | The number or share, or "customers using SSO" |
| "Our provider is down" | What your users face; name the provider only if public and confirmed |
| "Fixed in 20 minutes" | "Next update in 20 minutes" |
| "No data was affected", unverified | "We have no evidence of data loss and are checking" |
| "We apologise for any inconvenience" | One plain apology naming the actual harm |

## Pitfalls

- **Status page on the same infrastructure**, domain or identity provider as the product. It fails with it. Host separately and keep login credentials outside your own SSO.
- **Automatic status from health checks** stays green during partial failure. A human sets the state; automation only prompts.
- **Guessing at cause.** A wrong early cause gets quoted for years. Say "identified" only after the mitigation confirmed it.
- **Local times** without a zone confuse global users. Use UTC, plus local where the audience is regional.
- **Approval chains.** Pre-approve templates for the first two messages so the communications lead can post without waiting for anyone.
- **Links in emergency mail.** Phishers copy outage notices. Point to the known status address and never ask for credentials.

## Verify

- Rehearse: from page to published draft in under ten minutes, with the single sign-on assumed down.
- Read each update as a customer: can you tell whether you are affected and what to do now?
- Afterwards compare the times of first impact, first ticket and first post, and record the gap in the review.

## References

- [PagerDuty: external communication guidelines](https://docs.pagerduty.com/ops-guides/incident-response-guide/external-comms)
- [Google SRE Workbook: Incident response](https://sre.google/workbook/incident-response/)
