---
name: build-kyc-and-aml-workflows
description: Build customer identification, sanctions screening, transaction monitoring and suspicious activity case handling for a regulated US financial product, with pointers for the EU. Use when onboarding must verify identity, screening floods analysts with false positives, or someone asks about SAR deadlines, CTRs, beneficial owners or what support staff may tell a frozen customer. Not for card or account-takeover scoring; see build-fraud-detection-systems.
license: MIT
metadata:
  subcategory: fintech
  technologies: any
  stage: design
  level: senior
  environment: regulated fintech
  tools: none
  outputs: onboarding state machine, screening service, case workflow, retention rules
  related: build-fraud-detection-systems, model-state-machines-explicitly, design-tamper-evident-audit-trails, orchestrate-workflows-with-temporal, design-data-retention-and-archival
  version: '1.0'
  provenance: original
---

# Build KYC and AML workflows

End state: every account opening, alert and filing decision can be replayed from stored evidence, and nothing in the product reveals that a report was filed.

A BSA/AML officer and counsel must own policy, thresholds and filing decisions. If a partner bank holds the licence, its programme governs yours. Rules differ by institution type; the figures below are US federal rules read in December 2026.

## Workflow

1. **Establish the institution type** (bank, money services business, broker-dealer). It selects the CFR part and the thresholds.
2. **Collect before opening.** For banks, 31 CFR 1020.220 requires name, date of birth, address and identification number before the account opens; verification may finish within a reasonable time afterwards. Model `collected`, `verified` and `limited` as separate states, with explicit limits while verification is pending.
3. **Persist verification evidence**: document type, number, issue and expiry details, methods used, results, and how discrepancies were resolved. Under that section identifying information is kept five years after the account closes, but verification records five years after they are made. One retention clock is therefore wrong.
4. **Screen names against OFAC lists** at onboarding, on every list update, and on counterparties before funds leave. Record list version, score and the matched alias.
5. **Aggregate before applying thresholds.** Currency transaction reports cover cash above $10,000 (31 CFR 1010.311), with multiple same-day transactions combined under 1010.313.
6. **Run alerts as cases** with a detection timestamp that never changes. A bank SAR is due within 30 calendar days of initial detection, extendable to 60 only when no suspect is identified (31 CFR 1020.320). Show the remaining days on the case.
7. **Separate SAR data** into its own store with its own access role. Exclude it from data-access exports, CRM notes and general search.

## Decisions

- **SAR amount:** $5,000 for banks, $2,000 for most money services business activity (31 CFR 1022.320). Make it configuration by institution type.
- **Beneficial owners:** FinCEN's order of 13 February 2026 relieves covered institutions from re-identifying the owners of a legal-entity customer at each new account. Identification at first onboarding and risk-based updates remain. Ask compliance whether the programme adopts the relief.
- **EU:** Regulation (EU) 2024/1624 applies from 10 July 2027. Do not hard-code US thresholds in shared services.
- FinCEN proposed a rewrite of AML programme rules in April 2026; check whether it has been finalised before quoting programme requirements.

## Pitfalls

- **Tipping off through the product.** An error such as "account under AML review", a status enum in the public API, or a macro in support tooling can disclose what 1020.320(e) makes confidential. Give support one neutral reason code.
- OFAC treats an entity owned 50 percent or more in aggregate by blocked persons as blocked even though it is not on the list. Name matching alone cannot find it.
- Raising the fuzzy threshold to cut noise silently drops transliterated names. Reduce false positives with date of birth and country instead.
- OFAC records now run 10 years (31 CFR 501.601), not the five years used for most BSA records.

## Verify

- Screen a test set of transliterations, reordered names and initials taken from the published list and record recall before each threshold change.
- Split $12,000 of cash into three same-day deposits at two locations; one aggregate alert appears.
- Request a customer data export for an account with a filed SAR and confirm no trace of it.
- Rebuild a six-month-old onboarding decision from storage alone, including the list version used.

## References

- [31 CFR 1020.220, customer identification for banks](https://www.ecfr.gov/current/title-31/subtitle-B/chapter-X/part-1020/subpart-B/section-1020.220)
- [31 CFR 1020.320, suspicious activity reports by banks](https://www.ecfr.gov/current/title-31/subtitle-B/chapter-X/part-1020/subpart-C/section-1020.320)
- [FinCEN CDD rule page](https://www.fincen.gov/resources/statutes-and-regulations/cdd-final-rule)
- [31 CFR 501.601, OFAC records](https://www.ecfr.gov/current/title-31/subtitle-B/chapter-V/part-501/subpart-C/section-501.601)
