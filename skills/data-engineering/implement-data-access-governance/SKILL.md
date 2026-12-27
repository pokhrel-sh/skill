---
name: implement-data-access-governance
description: Control who reads which rows and columns in a warehouse or lakehouse with classification tags, masking, row policies, role design and access reviews. Use when everyone has read access to everything, when masked columns leak through copies or exports, when per-user rules fail behind a BI service account, or when an auditor asks who read customer data. Not for application databases; see implement-postgresql-row-level-security.
license: MIT
metadata:
  subcategory: governance
  technologies: snowflake, bigquery, databricks
  stage: implement
  level: senior
  environment: data warehouse
  tools: sql client, terraform
  outputs: role model, tag-based policies, access log report, bypass tests
  related: minimize-and-classify-personal-data, implement-postgresql-row-level-security, encrypt-and-audit-database-access, track-data-lineage, conduct-privacy-impact-assessment
  version: '1.0'
  provenance: original
---

# Implement data access governance

End state: access follows from role and data classification, sensitive columns are protected in every copy, and you can show who read a given table last month.

## Discover

- Who really reads what: query history or access logs for 90 days. Unused grants are the easiest to remove.
- Paths around the warehouse: buckets holding the same Parquet files, BI extracts, exports, notebooks with cached results, development clones.
- The identity that reaches the database from the BI tool: the person or a shared account.

## Workflow

1. **Classify first**, with few levels: public, internal, confidential, restricted. Tag columns, not only tables. Scan for obvious patterns, then have owners confirm.
2. **Build two kinds of role.** Access roles hold privileges on data. Functional roles match jobs and receive access roles. People get functional roles only, through identity-provider groups.
3. **Attach policies to tags**, so a new column tagged `restricted` is protected without another change.
4. **Prefer removal to masking.** Give most users a table without the column. Mask when they need the column's shape, and use a keyed token when they need to join on it.
5. **Start in observation.** Log who would lose access for two weeks, tell them, then enforce.
6. **Give an approved route for exceptions**: time-limited, with a reason, expiring automatically.
7. **Review quarterly** from usage: anything unused for 90 days is revoked unless defended.

## Pitfalls

- **Copies keep the data, not the policy.** `CREATE TABLE AS SELECT` run by a privileged pipeline role writes clear values into an unprotected table. Propagate tags through the pipeline, and scan for untagged sensitive columns daily.
- **A shared BI account makes every reader the same user.** Row policies based on the current user see the service account. Pass the user's identity through, or apply the filter in the BI tool and treat its account as highly privileged. Cached extracts have the same defect.
- **Files bypass table policies.** Anyone who can read the bucket reads everything. Give storage access to the engine only.
- **A plain hash of an email or phone number is reversible** by hashing candidate values. Use a keyed hash or tokenisation. BigQuery's SHA-256 masking rule is deterministic, which enables joins and this attack alike.
- **Masked columns still answer questions.** If a user can filter on the real value, `WHERE salary > 100000` reveals it. Test predicates, sorting and joins, not only `SELECT`.
- **Row and column policies interact.** Snowflake evaluates the row access policy first, and a policy that needs a mapping table adds a lookup to each query. It also blocks creating a materialized view over that table.
- **Broad roles accumulate.** Access is the union of all grants, so one old role undoes a new restriction.
- **Time travel and clones** retain values after a column is dropped or masked.

## Verify

- For each functional role, run a scripted matrix of allowed and denied queries, including CTAS, export, join and predicate attempts, in CI.
- Log in as a real analyst through the BI tool, not the SQL console, and check rows and masking.
- Answer "who read `customers.email` last month" from the logs in minutes. Snowflake `ACCESS_HISTORY` requires Enterprise Edition and can lag by up to three hours.
- Remove a test user from the identity provider, and confirm that sessions, tokens and extracts stop working.

Legal requirements depend on jurisdiction and sector. Have the privacy or compliance owner approve the classification and retention.

## References

- [Snowflake row access policies](https://docs.snowflake.com/en/user-guide/security-row-intro)
- [BigQuery column data masking](https://docs.cloud.google.com/bigquery/docs/column-data-masking-intro)
- [Unity Catalog row filters and column masks](https://docs.databricks.com/aws/en/data-governance/unity-catalog/filters-and-masks/)
