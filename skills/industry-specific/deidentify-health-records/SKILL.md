---
name: deidentify-health-records
description: De-identify US health data under HIPAA Safe Harbor or Expert Determination, covering structured fields, free-text notes and DICOM files. Use when patient data must go to researchers, an AI vendor or a test environment, when hashed record numbers are assumed safe, or when dates are shifted and called Safe Harbor. Not for general reversible tokenisation; see pseudonymize-and-tokenize-data.
license: MIT
metadata:
  subcategory: healthcare
  technologies: python, sql, dicom
  stage: implement
  level: senior
  environment: us healthcare
  tools: pydicom
  outputs: field-level transformation spec, de-identified dataset, residual risk report
  related: engineer-for-hipaa-safeguards, pseudonymize-and-tokenize-data, handle-dicom-medical-images, apply-differential-privacy, build-ocr-pipelines
  version: '1.0'
  provenance: original
---

# De-identify health records

End state: a named legal basis for each release, a field-by-field transformation spec, and evidence that identifiers did not survive in text, images or metadata.

The US rule is 45 CFR 164.514. Under GDPR the bar is anonymisation in light of all means reasonably likely to be used, and HIPAA de-identified data often still counts as personal data. The privacy officer approves each release.

## Decisions

| Route | Requires | Fits |
|---|---|---|
| Safe Harbor, § 164.514(b)(2) | Remove 18 identifier types, and no actual knowledge that the rest identifies anyone | Simple extracts that tolerate year-only dates |
| Expert Determination, (b)(1) | A qualified expert documents that the risk is very small for the anticipated recipient | Needs dates, finer geography or notes |
| Limited data set, (e) | Data use agreement; dates, city, state and ZIP may stay | Research, public health, operations. It is still PHI |

If dates or locations matter to the analysis, choose a limited data set or an expert at the start. Teams that begin with Safe Harbor usually discover the date rule after building everything.

## Workflow

1. **Inventory every column, attachment and free-text field**, and classify each as identifier, quasi-identifier, or clinical content.
2. **Apply the Safe Harbor details people miss:**
   - All date elements except year go: admission, discharge, death, and service dates.
   - Ages over 89 collapse to "90 or older", and any year that reveals such an age goes too.
   - A three-digit ZIP may stay only when the combined area holds more than 20,000 people per current Census data; otherwise it becomes `000`. Derive that list from the Census, since old copies are stale.
   - Device serial numbers, URLs, IP addresses, vehicle and licence numbers are listed.
3. **Assign random study IDs** from a crosswalk kept by the covered entity. § 164.514(c) says the code may not be derived from information about the individual, so a hash of the record number, salted or not, does not qualify.
4. **Treat notes separately.** Combine a trained recogniser with dictionaries of the actual patient, provider and facility names in that encounter, then measure recall on annotated notes. Replace with realistic surrogates so that a missed name hides among fakes.
5. **Clean DICOM** using the PS3.15 Annex E confidentiality profile: header attributes, private tags, UIDs replaced consistently within the set, the file preamble, and text burned into pixels. Head scans may permit face reconstruction.
6. **Measure what remains:** group by quasi-identifiers such as age band, sex, region and rare diagnosis, and inspect groups below the agreed size.

## Pitfalls

- **Date shifting is not Safe Harbor.** A shifted date is still a full date. It can support an expert determination, with one random offset per patient to keep intervals.
- Record numbers have a small keyspace. Anyone can hash all of them and join.
- Rare events identify: a named condition, a mass-casualty admission date, or a record birth weight, combined with news reports.
- Identifiers hide in file names, column comments, image overlays, embedded PDF metadata and foreign keys to a retained table.
- Successive releases can be differenced. Track what each recipient already holds.

## Verify

- Search the output for every known name, record number, phone and street of the source patients. Expect zero hits.
- Report name recall on a held-out annotated note set with a confidence interval, not only precision.
- Run OCR over a sample of ultrasound and secondary-capture images, where burned-in text is most common.
- Have a colleague attempt re-identification using public data on a small sample, with approval.
- Archive spec version, code version and approval with each release.

## References

- [45 CFR 164.514](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164/subpart-E/section-164.514)
- [HHS guidance on de-identification methods](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html)
- [DICOM PS3.15 Annex E](https://dicom.nema.org/medical/dicom/current/output/chtml/part15/chapter_E.html)
