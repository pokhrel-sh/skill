---
name: conduct-privacy-impact-assessment
description: Run a data protection or privacy impact assessment that changes the design, covering triggers, data flows, necessity, risks to people, measures and sign-off. Use when launching profiling, biometrics, location tracking, employee monitoring, children's features or AI on personal data, when legal asks for a DPIA, or when a customer questionnaire requires one. Not for security threats to the system; see threat-model-with-stride.
license: MIT
metadata:
  subcategory: privacy
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: none
  outputs: screening decision, data-flow description, risk register, measures with owners, sign-off record
  related: minimize-and-classify-personal-data, threat-model-with-stride, implement-data-subject-requests, pseudonymize-and-tokenize-data
  version: '1.0'
  provenance: original
---

# Conduct a privacy impact assessment

End state: before personal data flows, a named decision-maker has accepted a specific remaining risk to specific people, and the measures relied on exist as tickets with tests.

## Does it apply?

- **EU and UK GDPR, Article 35**: required where processing is likely to result in high risk. Always for systematic evaluation with legal or similarly significant effects, large-scale special-category data, and large-scale monitoring of public places. Authorities publish further lists. The WP248 guidance adds nine indicators, and two or more normally call for an assessment.
- **California**: CCPA regulations in force since 1 January 2026 require risk assessments for listed activities, such as selling or sharing data, processing sensitive data, and some automated decisions. Processing already under way must be assessed by 31 December 2027.
- **Elsewhere**: several US states, Brazil, Canada and others have their own duties.

Record the screening result even when the answer is no. The controller is responsible, and the data protection officer, where there is one, must be consulted. Engineers supply facts; counsel decides whether the law is met.

## Workflow

1. **Start while the design can still change.** An assessment written the week before launch is documentation of a decision already taken.
2. **Describe processing concretely**: fields, sources, purposes, recipients, countries, retention, models trained, who can look. Attach the diagram and generate field lists from the schema.
3. **Challenge necessity**: is there a way to reach the purpose with less data, on the device, for less time, or by choice? Write down the alternative you rejected and why.
4. **Name risks to people, not to the company.** "A person wrongly rejected cannot open an account and has no appeal" belongs here. "Fine from the regulator" does not. Consider those who never signed up: contacts, bystanders, children.
5. **Rate likelihood and severity** in words, before and after measures.
6. **Attach a measure, owner, ticket and test** to each risk: deletion job, human review route, threshold tuned per group, access restriction.
7. **Seek the views of those affected** or record why not. Five interviews often surface the harm the team missed.
8. **Decide**: proceed, change, or stop. If high risk remains under the GDPR, consult the supervisory authority before starting (Article 36). It has up to eight weeks, extendable by six, so plan for it.

## Decisions

- Similar processing already assessed: extend that document and note the differences.
- Vendor does the processing: their paper is input, yours is still needed for your purpose and configuration.
- Machine learning feature: assess training, inference and monitoring data separately, since purposes and retention differ.

## Pitfalls

- **Consent as the universal answer.** It is weak where refusal has consequences, as with employees, and must be as easy to withdraw as to give.
- **Averages hide harm.** A matcher with 99% accuracy overall can fail far more often for one group. Report error rates by group.
- **"Encrypted" listed against every risk** does nothing for misuse by authorised staff or unfair outcomes.
- **Scope drift.** A new purpose for old data reopens the assessment. Make a purpose change in the schema registry trigger review.
- **Biometric templates** are special-category data when used to identify someone uniquely, even without the photo.

## Verify

- Trace one real record in staging and compare fields, destinations and expiry with the document.
- Every listed measure links to merged code or configuration, checked before launch.
- Set a review date and triggers: new recipient, new data category, incident, or model change.

## References

- [GDPR Articles 35 and 36](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- [WP248 rev.01 DPIA guidelines](https://ec.europa.eu/newsroom/article29/items/611236)
- [California Privacy Protection Agency regulations](https://cppa.ca.gov/regulations/)
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework)
