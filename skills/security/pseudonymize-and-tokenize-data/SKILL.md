---
name: pseudonymize-and-tokenize-data
description: Replace direct identifiers with keyed pseudonyms, vault tokens or format-preserving values so teams can join and analyse data without seeing identities, and assess what can still be re-identified. Use when analysts need user-level data without emails, someone calls SHA-256 of a phone number anonymous, a dataset goes to a vendor, or card and ID numbers must leave most systems. Not for clinical records; see deidentify-health-records.
license: MIT
metadata:
  subcategory: privacy
  technologies: sql, hmac, aes-ff1
  stage: design
  level: senior
  environment: data warehouse, backend service
  tools: database client
  outputs: method decision per field, key separation plan, re-identification assessment, detokenisation service
  related: minimize-and-classify-personal-data, implement-envelope-encryption, deidentify-health-records, apply-differential-privacy, scope-pci-dss-card-handling
  version: '1.0'
  provenance: original
---

# Pseudonymise and tokenise data

End state: working datasets hold no direct identifiers, the means to reverse them sits with different people, and you have measured who is still recognisable from what remains.

## Workflow

1. **Write down the operations consumers need**: join within one dataset, join across datasets, group, sort, recover the original, keep the format. This selects the method.
2. **Choose per field** (table below), normalising input first: trim, lowercase, E.164 for phone numbers. Skipping this produces two pseudonyms for one person.
3. **Separate the secret.** Keys or vault live in another account with other administrators. The analytics role must not hold decrypt permission.
4. **Use a different key per recipient or purpose** so that two datasets cannot be joined against each other without your consent.
5. **Treat the remaining columns as the real risk.** Count how many people are alone in their combination:

   ```sql
   SELECT count(*) AS unique_people
   FROM (
     SELECT 1 FROM people
     GROUP BY birth_date, postcode, gender
     HAVING count(*) = 1
   ) t;
   ```

   Generalise or drop columns until small groups are gone or access is restricted to match.
6. **Broker re-identification** through a service that checks purpose, rate-limits and logs every lookup.
7. **Plan key destruction**, the step that turns a finished project's data as close to unlinkable as it will get.

## Decisions

| Need | Method | Watch for |
|---|---|---|
| Joinable, never reversed | HMAC-SHA-256 with a secret key | Key leak reverses every low-entropy value |
| Reversible for a few users | Random token in a vault | Vault availability; back it up |
| Reversible without a vault | Deterministic AEAD such as AES-SIV | Equal inputs stay visibly equal |
| Must fit an old 16-digit column | FF1 format-preserving encryption | Small domains are weak |
| Statistics only | Aggregates or differential privacy | Repeated queries |

FF1 comes from NIST SP 800-38G. NIST's 2025 draft revision removes FF3 because of published attacks, so do not start with FF3 or FF3-1. A domain of at least one million values is the recommended floor.

## Pitfalls

- **Plain SHA-256 of an email or phone number is reversible in practice.** Every possible phone number can be hashed in minutes, and email lists are widely available. A public salt changes nothing.
- **Rotating the HMAC key breaks history joins.** Store a key version, and decide beforehand whether to recompute or cut over.
- **Frequency gives people away.** The most common employer or the only account in Iceland survives any tokenisation.
- **Free text, photos, exact timestamps and location trails** identify people with no identifier present.
- **Tokens that pass a Luhn check** are mistaken for real card numbers by scanners and staff.

## Legal status

Under the GDPR, pseudonymised data remains personal data for whoever can reverse it (Article 4(5), Recital 26). The EU Court of Justice held in C-413/23 P, EDPS v SRB (September 2025), that it is not automatically personal data for every recipient; that depends on means reasonably available to them. The original controller must still disclose such recipients. Get legal review before calling any dataset anonymous. US state laws define "deidentified" with their own contractual conditions.

## Verify

- Give a colleague the output plus public data and one hour to name anyone.
- With the analyst role, attempt decryption and vault lookup; both are denied and logged.
- Join two recipients' extracts on the pseudonym; there are no matches.

## References

- [EDPB Guidelines 01/2025 on pseudonymisation (consultation version)](https://www.edpb.europa.eu/our-work-tools/documents/public-consultations/2025/guidelines-012025-pseudonymisation_en)
- [CJEU case C-413/23 P](https://eur-lex.europa.eu/case/EN/C_413_23_P)
- [NIST SP 800-38G Rev. 1 second draft](https://csrc.nist.gov/pubs/sp/800/38/g/r1/2pd)
- [NIST SP 800-188: de-identifying government datasets](https://csrc.nist.gov/pubs/sp/800/188/final)
