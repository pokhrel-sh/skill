---
name: minimize-and-classify-personal-data
description: Inventory personal data in schemas, events, logs and vendors, label it in code, and cut collection, precision, access and retention to what each purpose needs. Use when nobody knows where PII lives, a form asks for date of birth "just in case", analytics copies whole user rows, a privacy notice must match reality, or a data map is required. Not for replacing identifiers with tokens; see pseudonymize-and-tokenize-data.
license: MIT
metadata:
  subcategory: privacy
  technologies: sql, any
  stage: discover
  level: mid
  environment: backend service, data warehouse
  tools: database client, presidio
  outputs: data inventory, classification labels, removal list, retention rules
  related: pseudonymize-and-tokenize-data, implement-data-subject-requests, conduct-privacy-impact-assessment, design-data-retention-and-archival, track-data-lineage
  version: '1.0'
  provenance: original
---

# Minimise and classify personal data

End state: each personal field has a label, purpose, owner and expiry that live beside the schema, unlabelled fields fail the build, and fields without a purpose are gone.

## Workflow

1. **Search by content as well as name.** Column names find `email`; sampling finds addresses in `notes`, `metadata` JSON, filenames and support attachments.

   ```sql
   SELECT table_schema, table_name, column_name, data_type
   FROM information_schema.columns
   WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
     AND (data_type IN ('json', 'jsonb', 'text')
          OR column_name ~* 'mail|phone|name|addr|birth|geo|device|(^|_)(ip|dob|lat|lon)(_|$)');
   ```

   Run a detector such as Presidio on samples, inside the same security zone as the data.
2. **Follow the copies**: warehouse, search index, caches, message topics, analytics SDKs, session replay, error tracker, email provider, spreadsheets, LLM providers, backups.
3. **Classify with few levels** that change behaviour:

   | Class | Examples | Consequence |
   |---|---|---|
   | Direct identifier | Name, email, phone, account ID | Encrypted, access logged |
   | Linkable | IP address, device ID, precise location, cookie ID | Coarsen or expire early |
   | Special or sensitive | Health, biometrics, religion, exact location, credentials | Separate store, named approvers |
   | Not personal | Aggregates over an adequate group size | Normal handling |

4. **Attach purpose and expiry to each field** in migrations or a schema registry, and fail CI on any new column without a label.
5. **Remove first, then reduce.** For every field ask which decision fails without it. Then lower precision: birth year or an over-18 flag in place of birth date, city in place of coordinates, truncated IP after the fraud window.
6. **Narrow access and egress**: views without identifiers for analysts, explicit field lists in events in place of whole objects.
7. **Enforce expiry with a job**, and measure the age of the oldest row per class.

## Legal anchors

GDPR Article 5(1)(c) requires data to be adequate, relevant and limited to what is necessary, and Article 9 restricts special categories, including inferred ones. In California, CCPA regulations require collection and use to be reasonably necessary and proportionate, and define "sensitive personal information" differently from Article 9. Have counsel confirm purposes and lawful bases; engineering supplies the facts.

## Pitfalls

- **Dropping a column does not erase it** from WAL, replicas, snapshots, downstream tables and old events. Follow each copy with its own expiry.
- **Inference counts.** A "customers who bought" segment can reveal health or religion with no sensitive column in sight.
- **"We hash it, so it is anonymous"** is wrong for emails and phone numbers, which can be enumerated.
- **Third-party scripts collect by default**: page URLs carrying names, form fields in session replay. Inspect network traffic, not vendor settings.
- **A spreadsheet inventory** is stale in a month. Generate it from labels.

## Verify

- Sign up as a synthetic person with a unique marker, use the product for a day, then search every store and vendor for it. Any place absent from the inventory is a gap.
- Compare fields sent to each vendor with the published privacy notice.
- Report the count of personal fields each quarter; it should fall or have an explanation.

## References

- [GDPR, Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- [California Privacy Protection Agency regulations](https://cppa.ca.gov/regulations/)
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework)
- [Microsoft Presidio](https://github.com/microsoft/presidio)
