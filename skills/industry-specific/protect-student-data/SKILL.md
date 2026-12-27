---
name: protect-student-data
description: Design an education product to handle student records under US FERPA, the amended COPPA rule and state student privacy laws, with pointers for other regions. Use when a school district sends a data agreement, children under 13 use the product, someone wants to train models or show ads on student data, or a parent asks for records. Not for general personal data mapping; see minimize-and-classify-personal-data.
license: MIT
metadata:
  subcategory: education-research
  technologies: any
  stage: design
  level: senior
  environment: education technology
  tools: none
  outputs: data inventory by legal basis, access model, retention schedule, vendor list
  related: minimize-and-classify-personal-data, implement-data-subject-requests, integrate-learning-tools-with-lti, conduct-privacy-impact-assessment, design-data-retention-and-archival
  version: '1.0'
  provenance: original
---

# Protect student data

End state: each data element has a permitted purpose and deletion date, staff see only the students they serve, and the school can retrieve or delete everything it entrusted to you.

Read against US federal rules in December 2026. State laws, for example California's SOPIPA and New York Education Law 2-d, frequently go further and are written into district contracts. Education counsel must review contracts and any consent model.

## Workflow

1. **Determine your role for each school.** Under FERPA, 34 CFR 99.31(a)(1)(i)(B), a vendor may receive records without parental consent as a "school official" if it performs a service the school would otherwise staff, remains under the school's direct control regarding the records, and follows the limits on redisclosure in § 99.33(a). Your terms must make that true.
2. **Inventory data by source:** from the school, from the student, or generated. Include inferred data such as skill estimates and risk flags, which can become part of the education record.
3. **Restrict access technically.** Section 99.31(a)(1)(ii) requires schools to use reasonable methods so that officials reach only records in which they have a legitimate educational interest. Scope by current class roster, and withdraw access when enrolment ends.
4. **Apply COPPA where children under 13 are concerned** (16 CFR Part 312). Compliance with most of the 2025 amendments was due by 22 April 2026. Build for:
   - a written retention policy with purpose, business need and deletion timeframe, provided in the online notice; indefinite retention is prohibited (§ 312.10);
   - a written security programme with annual assessment, and written assurances from recipients of the data (§ 312.8).
5. **Provide export and deletion per student and per school.** Schools must give parents or eligible students access within 45 days (§ 99.10), so your turnaround has to be far shorter.
6. **List subprocessors with purpose**, and pass on the same restrictions.
7. **At contract end**, return or destroy data on the agreed schedule, including backups by expiry, and issue a certificate.

## Decisions

- **School consent instead of parental consent:** FTC guidance has let schools authorise collection solely for educational use. The 2025 rule did *not* write that into the regulation. For any commercial purpose, obtain verifiable parental consent or do not collect.
- **Product improvement and model training:** use data de-identified to the standard of § 99.31(b), which involves a reasonable determination considering other available information, not only removal of names. Many districts forbid it regardless, so make it a switch per contract that defaults to off.
- **Age unknown:** in a school deployment for primary grades, assume under 13.

## Pitfalls

- Analytics and advertising SDKs on student pages share identifiers with third parties. Persistent identifiers count as personal information in COPPA.
- Small cells reveal people: "the only grade 7 student with a hearing accommodation". Suppress small groups in reports.
- Teacher-uploaded spreadsheets carry more than requested, including health plans. Reject unknown columns at import.
- Leaderboards and shared classroom links display names and results to others.
- When a student turns 18 or enters postsecondary education, FERPA rights pass from parent to student. Parent accounts need a rule for that.
- Outside the US: GDPR sets the age for a child's own consent between 13 and 16 by member state, and the UK has a children's design code.

## Verify

- As a teacher, request a student outside your roster by ID through the API; it is refused and logged.
- Record network traffic from a student session and list every external host. Each must be on the subprocessor list.
- Delete a test student and search production, analytics, logs and vendor consoles after the stated period.
- Produce a complete export for one student and check it with a school administrator.

## References

- [FERPA regulations, 34 CFR Part 99](https://www.ecfr.gov/current/title-34/subtitle-A/part-99)
- [COPPA rule, 16 CFR Part 312](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-312)
- [2025 COPPA amendments with FTC explanation](https://www.federalregister.gov/documents/2025/04/22/2025-05904/childrens-online-privacy-protection-rule)
