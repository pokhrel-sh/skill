---
name: design-data-retention-and-archival
description: Define how long each data class is kept, remove or archive it without harming the database, and honour legal holds and erasure requests. Use when tables grow forever, when a purge job causes lag or bloat, when legal asks for a deletion policy, when deleted users reappear after a restore, or when old rows must move to cheap storage but stay queryable.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, mysql, parquet, object storage
  stage: design
  level: senior
  environment: any
  tools: sql client, object storage cli
  outputs: retention schedule, purge and archive jobs, hold mechanism, deletion evidence
  related: partition-large-postgresql-tables, conduct-privacy-impact-assessment, verify-backups-by-restoring, choose-archive-formats, encrypt-and-audit-database-access
  version: '1.0'
  provenance: original
---

# Design data retention and archival

End state: each table has an owner, a period, a trigger date and an end action; the jobs run unattended; and you can show what was deleted, when and under which rule.

## Workflow

1. **Classify by purpose, not by table.** One order holds accounting data with a statutory period and marketing data with a short one. Record per class: legal basis, period, start event (creation, contract end, last login), and action (delete, anonymise, archive).
2. **Get the periods from counsel.** They vary by jurisdiction and sector. Under the EU GDPR, Article 5(1)(e) limits storage to what is necessary, and Article 17 gives a right to erasure with exceptions such as legal obligations. Engineering implements the schedule and does not decide it.
3. **Pick the removal mechanism:**

   | Shape | Mechanism |
   |---|---|
   | Uniform age across the table | Time partitions; drop them |
   | Mixed ages by customer or status | Batched deletes by primary key |
   | Row must remain for integrity | Overwrite the personal columns with fixed values |
   | Data scattered over many stores | Per-subject encryption key that is destroyed |

4. **Archive in a safe order**: export, write a manifest with row count and checksum, read the archive back and compare, and only then delete. Use Parquet partitioned by date, and store the schema version alongside.
5. **Implement legal hold as a check inside the purge**, joined at deletion time. A hold recorded in a spreadsheet will be overlooked by the job.
6. **Keep an erasure ledger** with subject identifier (hashed), date and scope. After any restore, replay it before the database takes traffic, since backups still contain erased people.
7. **Follow the copies**: replicas, search indexes, caches, warehouse tables, event topics, logs, exports and test databases.

## Batched delete

```sql
DELETE FROM sessions
WHERE id IN (
  SELECT id FROM sessions
  WHERE expires_at < now() - interval '30 days'
    AND NOT EXISTS (SELECT 1 FROM legal_holds h WHERE h.user_id = sessions.user_id)
  ORDER BY expires_at LIMIT 5000
);
```

Repeat until no rows are affected, with a commit and a health check between rounds.

## Pitfalls

- **Deleting does not shrink files.** Space is reused, not returned, in both PostgreSQL and InnoDB, so the disk alert that started the project stays red. Partition drops do return it.
- **Unindexed foreign keys** make each parent delete scan the child table. Check them before the first run.
- **Cascades exceed the batch size.** Five thousand parents may remove millions of children in one transaction.
- **CDC spreads or omits deletions.** Consumers may treat a purge as business deletions, while a dropped partition emits no row events at all, so downstream copies stay.
- **Pseudonymised is not anonymised.** A hashed email address can be reversed by guessing, and remains personal data under GDPR.
- **Soft delete is not deletion** until something removes the row.
- **An archive nobody can read** fails when it is needed. Test a query on the oldest file yearly, including access to its key.

## Verify

- Run each job in report-only mode for one cycle, and have the data owner review counts by class.
- Seed a synthetic subject, request erasure, and search every listed store for it.
- Place a hold and confirm that those rows survive the purge.
- Alert when the oldest row of any class exceeds its period by more than one cycle; a job that stopped is the common failure.

## References

- [GDPR, Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- [PostgreSQL partition maintenance](https://www.postgresql.org/docs/current/ddl-partitioning.html#DDL-PARTITIONING-DECLARATIVE-MAINTENANCE)
- [Apache Parquet documentation](https://parquet.apache.org/docs/)
