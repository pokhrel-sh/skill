---
name: build-insurance-rating-engines
description: Implement an insurance rating engine that reproduces filed rates exactly, with dated tables, prescribed rounding and an auditable worksheet. Use when quotes differ from the rate manual by a dollar, a rate change must apply to renewals on a different date from new business, or actuaries deliver factor spreadsheets. Not for policy lifecycle or endorsements; see build-policy-administration-systems.
license: MIT
metadata:
  subcategory: insurance
  technologies: any
  stage: implement
  level: senior
  environment: insurance backend
  tools: none
  outputs: versioned rate tables, rating algorithm, worksheet, regression pack
  related: build-policy-administration-systems, handle-money-and-decimal-arithmetic, build-rules-engines, explain-models-with-shap, write-property-based-tests
  version: '1.0'
  provenance: original
---

# Build insurance rating engines

End state: any premium can be recomputed years later from stored inputs and a pinned rate version, and matches the filed manual to the cent.

In the US, rates and rules for most personal lines are filed with each state's insurance department, usually through SERFF. Whether a filing needs approval before use, or may be used on filing, varies by state and line. Only an actuary and the filings team can say which version is approved for which date. Charging anything other than the filed rate is a compliance failure, not a rounding quirk.

## Workflow

1. **Treat the filed manual as the specification.** Transcribe the order of calculation: base rate, factors, additive fees, minimums, caps. Order changes the answer once rounding or an additive step is involved.
2. **Pin a rate version by jurisdiction, program, transaction type and date.** New business and renewals usually take a change on different dates. Choose the version from the term's effective date, not the date the quote ran.
3. **Load tables as data with checks:** full coverage of every key, no overlapping bands, explicit boundary rule (is 25 in `16-25` or `25-29`?), and a checksum against the actuary's file.
4. **Compute in decimal and round only where the manual says.** Typical wording rounds to the whole dollar per coverage, or to a set number of decimals after each factor. Never add a tidy-up round at the end.
5. **Emit a worksheet** for every quote: each step, table name and version, key looked up, factor, running value. Store it with the quote.
6. **Freeze derived inputs.** Territory from a geocoder, credit-based score and vehicle symbol all change over time; store the value used and the source version.
7. **Test against the manual's worked examples and an independent actuarial calculator**, then re-rate a sample of the current book under old and new versions and review the distribution of changes.

## Decisions

- **Missing key:** fail the quote. A default factor of 1.00 produces a plausible, wrong and unfiled price.
- **Interpolation** between listed limits is allowed only if the filed rule provides it.
- **Endorsement mid-term:** rate with the version in force for that term, not the latest one.
- **Models in rating:** a gradient-boosted model may have to be filed with documentation. Exporting it to a fixed factor table keeps filing and runtime identical.

## Pitfalls

- Binary floating point turns 1.15 × 100 into 114.99999999999999; a round-half-up then lands a dollar low. This is the most common "off by one dollar".
- Python's `round()` and IEEE decimal defaults use banker's rounding, while manuals usually expect half-up.
- Excel files from actuaries display two decimals but hold twelve. Ask whether the displayed or the stored value was filed.
- Renewal caps depend on the previous term's premium for the same exposure. Comparing with a total that includes a removed vehicle caps the wrong amount.
- Proxy discrimination: Colorado's Regulation 10-1-1, amended effective 15 October 2025, sets governance duties for external data and algorithms at life, private passenger auto and health benefit plan insurers. Many states adopted the NAIC's 2023 AI model bulletin. Bring in compliance before adding a data source.

## Verify

- Every worked example in the filing passes as an automated test that cites its page.
- Boundary tests on both sides of each band edge and on the first and last effective day.
- Recompute 1,000 stored historical quotes in CI with their pinned versions; zero differences.
- Diff loaded tables against the source workbook cell by cell, not by sampling.

## References

- [NAIC System for Electronic Rates and Forms Filing](https://www.serff.com/)
- [Colorado notice on amended Regulation 10-1-1](https://doi.colorado.gov/announcements/notice-of-adoption-amended-regulation-10-1-1-governance-and-risk-management-framework)
- [Python decimal rounding modes](https://docs.python.org/3/library/decimal.html#rounding-modes)
