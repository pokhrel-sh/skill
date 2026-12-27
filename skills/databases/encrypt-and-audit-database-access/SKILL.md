---
name: encrypt-and-audit-database-access
description: Enforce verified TLS, least-privilege roles, column encryption where justified, and tamper-resistant audit logs for PostgreSQL, with notes for managed services. Use when a security review asks who read customer data, when applications connect as a superuser or owner, when sslmode is require or prefer, when enabling pgAudit, or when deciding between disk and column encryption.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, pgaudit
  stage: implement
  level: senior
  environment: any
  tools: psql, pgaudit, openssl
  outputs: role model, tls configuration, audit rules, encryption decision
  related: implement-postgresql-row-level-security, implement-envelope-encryption, manage-cloud-secrets-and-rotation, design-tamper-evident-audit-trails, rotate-cryptographic-keys
  version: '1.0'
  provenance: original
---

# Encrypt and audit database access

End state: every connection is authenticated and verified in both directions, each human and service has its own limited role, and reads of sensitive tables leave a record that the reader cannot alter.

## Workflow

1. **Inventory what happens today:**

   ```sql
   SELECT a.usename, a.application_name, a.client_addr, s.ssl, s.version, count(*)
   FROM pg_stat_activity a JOIN pg_stat_ssl s USING (pid)
   WHERE a.client_addr IS NOT NULL
   GROUP BY 1, 2, 3, 4, 5;
   ```

   List superusers and members of powerful roles from `pg_roles` and `pg_auth_members`.
2. **Require verified TLS.** libpq defaults to `sslmode=prefer`, which falls back to plaintext silently. `require` encrypts but normally accepts any certificate. Only `verify-full` checks the name. Give clients the CA file, then permit only `hostssl` lines in `pg_hba.conf`, and set `ssl_min_protocol_version = 'TLSv1.2'` or higher.
3. **Move to `scram-sha-256`.** Existing MD5 hashes cannot be converted, so each password has to be set again after changing `password_encryption`. Set passwords with `\password`, because a plain `ALTER ROLE ... PASSWORD 'x'` can end up in the server log.
4. **Split the roles**: an owner that only migrations use, group roles for read and write, and login roles for each service and person as members.

   ```sql
   CREATE ROLE app_read NOLOGIN;
   GRANT USAGE ON SCHEMA app TO app_read;
   GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_read;
   ALTER DEFAULT PRIVILEGES FOR ROLE app_owner IN SCHEMA app
     GRANT SELECT ON TABLES TO app_read;
   ```

   `FOR ROLE` is essential: default privileges apply only to objects created by that role.
5. **Audit selectively** with pgAudit. Load it through `shared_preload_libraries` (restart needed), log `ddl, role` for all, and use object auditing for sensitive tables: set `pgaudit.role = 'auditor'`, then `GRANT SELECT ON app.patients TO auditor`. Only statements touching what that role was granted are logged.
6. **Ship logs off the host** immediately, to storage that database administrators cannot modify.

## Decisions: which encryption answers which threat

| Threat | Control |
|---|---|
| Stolen disk or snapshot | Volume or managed storage encryption |
| Network capture | TLS with `verify-full` |
| Curious administrator, leaked dump, SQL injection reading a column | Encryption in the application, with keys in a KMS |
| Over-broad service account | Grants and row-level security |

Disk encryption does nothing against anybody who can log in. Column encryption loses range queries, sorting and most indexes, so limit it to fields that are only fetched by key. For equality lookups, store a keyed HMAC next to the ciphertext.

## Pitfalls

- **`pgcrypto` receives the key in the SQL text**, where it can appear in logs, `pg_stat_activity` and `pg_stat_statements`. Encrypt before the data reaches the server.
- **`pgaudit.log = 'all'` on a busy system** can slow it and fill the log volume, which itself may stop the database. `pgaudit.log_parameter` also copies personal data into the logs.
- **A shared pooler login** makes every audit line show the same user. Pass the end user through `application_name` or a transaction-local setting, and record it.
- **Before PostgreSQL 15, everyone could create objects in `public`.** Upgraded databases retain that grant; revoke it.
- **Superusers can turn auditing off.** Alert on configuration changes and on superuser logins.
- **Certificate expiry stops all clients at once.** Alert 30 days ahead.

## Verify

- Connect with `sslmode=disable` and expect a refusal. Connect with `verify-full` to the wrong host name and expect a failure.
- As each service role, attempt a forbidden read, a write and a DDL statement.
- Read a sensitive row as a named person and find the entry in the remote log store.
- Create a new table as the owner and confirm that readers can access it with no manual grant.

## References

- [libpq SSL modes](https://www.postgresql.org/docs/current/libpq-ssl.html)
- [ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html)
- [pgAudit](https://github.com/pgaudit/pgaudit)
