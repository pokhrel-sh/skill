---
name: scope-pci-dss-card-handling
description: Reduce and document PCI DSS scope for card payments, choosing between redirect, iframe and direct card handling under PCI DSS v4.0.1. Use when deciding between SAQ A, SAQ A-EP and SAQ D, when card numbers appear in logs or tickets, or when asked about payment page scripts and requirements 6.4.3 and 11.6.1. Not for provider retries and webhooks; see integrate-payment-provider-safely.
license: MIT
metadata:
  subcategory: fintech
  technologies: any
  stage: design
  level: senior
  environment: web application
  tools: none
  outputs: card data flow diagram, scope decision, script inventory
  related: integrate-payment-provider-safely, segment-networks, redact-sensitive-data-from-logs, deploy-content-security-policy, pseudonymize-and-tokenize-data
  version: '1.0'
  provenance: original
---

# Scope PCI DSS card handling

End state: a card data flow diagram, the smallest defensible assessment scope, and written confirmation from your acquirer that the chosen questionnaire applies.

PCI DSS is a contractual standard published by PCI SSC and enforced by card brands and acquirers, not by the Council. This skill describes v4.0.1. The standard is a free download behind a licence click-through; check the current version there. A QSA or your acquirer makes the final scope call.

## Workflow

1. **Trace the card number, not the architecture diagram.** Include phone orders, support tickets, call recordings, crash reports, session replay, WAF request bodies, and any page that can alter the payment page.
2. **Pick the integration by who serves the card fields:**

   | Integration | Usual questionnaire | What stays yours |
   |---|---|---|
   | Full redirect or emailed pay link to a compliant provider | SAQ A | The page that performs the redirect |
   | Every card field inside the provider's iframe | SAQ A, if the script criterion is met | The parent page and its scripts |
   | Your page builds the form and posts straight to the provider | SAQ A-EP | The whole web tier |
   | Your server receives card numbers | SAQ D or a full assessment | Everything connected to it |

3. **Handle the script criterion.** The SAQ A revision effective 31 March 2025 removed Requirements 6.4.3, 11.6.1 and 12.3.1 from the form but added an eligibility condition: the merchant confirms the site is not susceptible to script attacks affecting its e-commerce systems. PCI SSC FAQ 1588 gives two routes for embedded forms: protect the page with techniques such as those in 6.4.3 and 11.6.1, or obtain confirmation from the compliant provider that its solution, installed as instructed, does so. The criterion does not apply to pure redirects.
4. **Inventory payment page scripts** with owner and justification, enforce the list with a Content Security Policy, and alert on changes to scripts and security headers as the browser receives them.
5. **Collect provider evidence:** a current Attestation of Compliance covering the service you use, and a responsibility matrix that states who meets each requirement.
6. **Search for stored card data** in databases, logs, object storage and analytics exports. Match 13 to 19 digits, then filter by Luhn check to remove most false hits.

## Decisions

- If one tokenised iframe can replace direct card handling, do that before spending on segmentation. Eliminating data removes systems from scope; segmentation only limits it and must be tested.
- Encrypted card data is generally still in scope for whoever can decrypt it. Holding only provider tokens you cannot reverse is what takes a database out.
- Being assessed with a Report on Compliance rather than an SAQ? Do not mark requirements not applicable by borrowing SAQ criteria. PCI SSC revised FAQ 1331 in August 2026 to direct merchants to the entities that accept their compliance reports.

## Pitfalls

- The card verification code may not be stored after authorisation, even encrypted. Debug request logging is the usual way it happens.
- A tag manager lets marketing add code to checkout without a deploy, which defeats any inventory kept in source control.
- SAQ A is not "no work". It still includes items such as external vulnerability scans by an Approved Scanning Vendor for e-commerce merchants.
- Deleting a card number from a log index leaves it in backups and vendor copies. Treat a finding as an incident and trace every sink.

## Verify

- Run a test-card purchase, then search logs, traces, replay tools and error trackers for that number. Expect zero hits.
- Add an unlisted script to the staging payment page. It must be blocked or alerted on.
- Load checkout from outside your network and compare actual script hosts with the inventory.
- File the acquirer's written agreement on questionnaire type with the diagram and its date.

## References

- [PCI SSC on the January 2025 SAQ A changes](https://blog.pcisecuritystandards.org/important-updates-announced-for-merchants-validating-to-self-assessment-questionnaire-a)
- [PCI SSC FAQ 1588 clarification](https://blog.pcisecuritystandards.org/faq-clarifies-new-saq-a-eligibility-criteria-for-e-commerce-merchants)
- [PCI SSC document library](https://www.pcisecuritystandards.org/document_library/)
