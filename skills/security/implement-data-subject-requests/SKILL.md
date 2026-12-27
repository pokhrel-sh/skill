---
name: implement-data-subject-requests
description: Build access, deletion, correction and portability request handling across databases, vendors, warehouses and backups with identity checks and deadlines. Use when a user asks for their data or to be forgotten, deleted people reappear after a restore or import, requests are done by hand in SQL, or GDPR and CCPA deadlines are at risk. Not for general expiry schedules; see design-data-retention-and-archival.
license: MIT
metadata:
  subcategory: privacy
  technologies: sql, workflow engine
  stage: implement
  level: senior
  environment: backend service, data warehouse
  tools: database client, job queue
  outputs: request workflow, per-system handlers, suppression list, completion evidence
  related: minimize-and-classify-personal-data, design-data-retention-and-archival, pseudonymize-and-tokenize-data, redact-sensitive-data-from-logs, design-tamper-evident-audit-trails
  version: '1.0'
  provenance: original
---

# Implement data subject requests

End state: a request from any channel is identified, dated, run against every registered system, and closed with evidence, well inside the legal deadline.

## Deadlines to encode

| Law | Respond | Extension |
|---|---|---|
| EU GDPR and UK GDPR | One month from receipt | Two further months if complex or numerous, telling the person within the first month |
| California CCPA | Confirm in 10 business days, respond in 45 calendar days | One further 45 days, with notice |
| California Delete Act | Registered data brokers retrieve requests from the state DROP platform at least every 45 days, since August 2026 | See the regulator's rules |

Other jurisdictions differ. Exemptions and refusals are legal judgements; route them to counsel, and encode the outcome rather than the reasoning.

## Workflow

1. **Register systems** from the data inventory. Each entry has an owner, lookup keys, an export handler and a delete handler. Manual vendors get a task with a due date.
2. **Verify identity in proportion.** A signed-in session with recent re-authentication usually suffices. Do not demand a passport copy to release a mailing-list record.
3. **Resolve identities**: old emails, device IDs, guest checkouts, support tickets under another address. Show the operator the matched set before acting.
4. **Run as an idempotent workflow** with status per system, retries, and a clock visible from day one. Aim for completion at half the legal limit.
5. **Export** what a person can read: field meanings, purposes, recipients and retention, plus a machine-readable file for portability. Review free text for other people's data before release.
6. **Delete in dependency order**: stop inflow first, then vendors and derived stores, then the primary record. Removing the primary first loses the keys needed to find the rest.
7. **Keep a suppression record**, minimal and keyed-hashed, so imports, event replays and restores do not resurrect the person.
8. **Close with evidence**: systems, counts, exceptions kept and the legal basis named, without copying the erased data into the ticket.

## Decisions

- Record needed for tax, fraud or an open claim: restrict it, strip fields not required, and set the expiry. Say so in the reply.
- Aggregates or ledgers that must balance: replace the subject reference with an irreversible random value, keep the amounts.
- Append-only stores: rewrite partitions, compact with tombstones, or destroy a per-person key.
- Backups: let them age out on a stated schedule and reapply the suppression list on every restore.

## Pitfalls

- **Soft delete is not erasure.** `deleted_at` leaves everything in place.
- **Requests arrive anywhere**: social media, support chat, sales calls. The clock starts at receipt, not when the form is filled in.
- **An export endpoint is an account-takeover prize.** Require fresh authentication, notify the account, deliver through an expiring authenticated link.
- **Kafka tombstones** remove a key only after compaction, never the active segment, and only on compacted topics.
- **Processors must be told too.** GDPR Article 19 requires informing recipients unless that is impossible or disproportionate.
- **Search indexes and caches** keep serving the profile for hours after the source row is gone.

## Verify

- Seed a synthetic person in every system, run deletion, then scan for the marker in databases, warehouse, index, logs and vendors.
- Restore a backup taken before the deletion into staging; the suppression step removes the person again.
- Dashboard: open requests by days remaining, and alert at ten days.

## References

- [GDPR Articles 12 to 22](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- [EDPB Guidelines 01/2022 on the right of access](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-012022-data-subject-rights-right-access_en)
- [California Attorney General: CCPA](https://oag.ca.gov/privacy/ccpa)
- [California: data brokers and DROP](https://cppa.ca.gov/data_brokers)
