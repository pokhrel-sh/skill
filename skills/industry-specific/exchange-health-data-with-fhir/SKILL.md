---
name: exchange-health-data-with-fhir
description: Read, write and bulk-export clinical data through FHIR R4 APIs with SMART on FHIR authorisation, without silently losing or misreading records. Use when a FHIR search returns everything or too little, pages go missing, updates overwrite each other, scopes are rejected, or an EHR integration must pass certification. Not for pipe-delimited interface feeds; see parse-hl7-v2-messages.
license: MIT
metadata:
  subcategory: healthcare
  technologies: fhir, smart on fhir, oauth, rest
  stage: implement
  level: senior
  environment: healthcare integration
  tools: fhir validator, curl
  outputs: fhir client, scope list, conformance tests
  related: parse-hl7-v2-messages, engineer-for-hipaa-safeguards, implement-oauth-authorization-code-with-pkce, build-resilient-api-client, deidentify-health-records
  version: '1.0'
  provenance: original
---

# Exchange health data with FHIR

End state: the client detects ignored filters, follows every page, respects record status, and writes with version checks.

## Discover

- Fetch `[base]/metadata` first. The CapabilityStatement lists the FHIR version, supported search parameters and `versioning` per resource. Do not code from the general specification alone.
- Identify the profile in force. US certified systems expose US Core; the profile version is tied to ONC certification criteria, which the HTI-5 final rule (October 2026) revised. Check the current criteria at the authority rather than trusting a blog table.

## Workflow

1. **Search strictly.** Servers should ignore unknown or unsupported parameters by default, so a typo returns the unfiltered set. Send `Prefer: handling=strict`, and compare the Bundle's `self` link with what you asked, because the self link shows the parameters actually applied.
2. **Page by following `next` verbatim.** The URL is opaque. Do not rebuild it from offsets, and do not stop when a page has fewer entries than `_count`.
3. **Filter on status in every query.** `entered-in-error` resources are still returned. A medication list that includes them shows drugs the patient was never given.
4. **Check `modifierExtension`.** It can negate or alter the meaning of its element. If you do not understand one, do not process that element.
5. **Update with `If-Match: W/"3"`** from the read's `ETag`, and handle `412 Precondition Failed`, or `409`, by re-reading. Create with `If-None-Exist` and a business identifier so that a retry does not duplicate a patient.
6. **Request the narrowest SMART scopes.** Version 2 syntax is `patient/Observation.rs`, where the letters are a subset of `cruds` in that order; version 1's `.read` corresponds to `.rs`.
7. **Move populations through Bulk Data export:** the kick-off returns `202 Accepted` with `Content-Location`; poll it and honour `Retry-After`. Save the response's `transactionTime` and pass it as `_since` next run. Do not use your own clock.

## Decisions

- **User launch or backend service:** use SMART backend services with a signed JWT for unattended jobs. Their access tokens should last at most 300 seconds, so refetch per batch.
- **Store resources whole, index selectively.** Flattening on ingest loses extensions, units and provenance that a later use case needs.

## Pitfalls

- Search dates have implied precision. `date=2025-03` matches the entire month, and a comparison across time zones moves a midnight event to another day.
- `Observation.value[x]` may be absent with `dataAbsentReason`, or live in `component` (blood pressure). Reading only `valueQuantity` drops them quietly.
- Numbers without checking `unit` and `code` are dangerous: glucose in mg/dL and mmol/L differ by about 18 times.
- Matching patients on name and birth date merges twins and typos. Use identifiers with their `system`, or the server's `$match` with a reviewed threshold.
- Group-level bulk exports with `_since` can omit older data for members who joined the group since. Request those patients in full.

## Verify

- Send a misspelled parameter; the client raises an error instead of returning all records.
- Validate written resources with the HL7 FHIR Validator against the exact profile package version.
- Run two concurrent updates to one resource; exactly one receives a conflict.
- Compare the total from `_summary=count` with the number of rows ingested for the same query.
- Have a clinician review a sample of mapped records next to the source chart before go-live.

## References

- [FHIR R4 search](https://hl7.org/fhir/R4/search.html)
- [FHIR R4 RESTful API](https://hl7.org/fhir/R4/http.html)
- [SMART App Launch scopes](https://hl7.org/fhir/smart-app-launch/scopes-and-launch-context.html)
- [FHIR Bulk Data export](https://hl7.org/fhir/uv/bulkdata/export.html)
