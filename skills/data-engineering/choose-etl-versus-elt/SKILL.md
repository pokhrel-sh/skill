---
name: choose-etl-versus-elt
description: Decide where transformation runs, before or after loading into the warehouse, per source rather than per company. Use when planning ingestion, when raw personal data must not land in the warehouse, when warehouse compute bills grow from transformations, or when a team debates replacing Spark or Informatica jobs with dbt.
license: MIT
metadata:
  subcategory: pipelines
  technologies: any
  stage: design
  level: senior
  environment: data warehouse or lakehouse
  tools: warehouse query history
  outputs: per-source placement decision, retention rule for raw data, migration order
  related: structure-dbt-projects, build-incremental-data-loads, implement-data-access-governance, build-lakehouse-with-iceberg-or-delta, design-data-retention-and-archival
  version: '1.0'
  provenance: original
---

# Choose ETL versus ELT

End state: a table listing each source, what happens before the load, what happens after it, how long raw data is kept, and the fact that decided it.

## Discover

- Which fields of each source are personal, regulated or contractually restricted, and whether the warehouse and its backups are approved to hold them.
- Whether the source can be read again. An API with 30 days of history, or a queue, cannot rebuild what you discarded.
- Current transformation cost, from query history grouped by job rather than by user.
- Which languages the people who will maintain the logic can read.

## Decisions

Default to load first, transform in the warehouse, and keep the raw copy. Move a step ahead of the load only when one of these conditions holds:

| Condition | What to move forward |
|---|---|
| The field may not be stored in the warehouse at all | Drop, tokenise or hash that field only |
| The payload is not tabular: images, PDFs, audio, binary protocols | Parsing or feature extraction |
| Volume shrinks by an order of magnitude and the detail has no user, for example per-second telemetry | Aggregation, with the detail in object storage |
| The consumer needs an answer in seconds | Stream processing |
| The logic needs a library SQL cannot express | That one step, in Spark or a container |

The usual outcome is a mix: a thin pre-load step that only does what must happen there, then SQL for the rest. Business rules such as "what counts as an active customer" belong after the load, because they change and need to be replayed over history.

## Workflow

1. Fill in the table per source. Reject any pre-load transformation whose only reason is habit.
2. Load raw data append-only with three added columns: extraction time, source identifier and batch ID.
3. Store loosely typed sources as a semi-structured column and cast in the first model. A cast failure then breaks one model rather than losing the batch.
4. Set raw retention separately from modelled data, and include raw in the deletion process for data-subject requests.
5. Estimate cost with one real day of data before migrating. Run the slowest three transformations in the candidate engine.
6. Migrate per output table: run both paths, reconcile, switch readers, then remove the old path.

## Pitfalls

- **Dropping "unused" columns before the load is irreversible.** Someone asks for the column a year later and there is no history. The storage is normally much cheaper than the regret.
- **Hashing an email is not anonymisation.** An unsalted hash of a low-entropy value can be reversed by guessing, and it still identifies a person under the GDPR.
- **Per-second warehouse billing has a minimum.** Snowflake charges at least 60 seconds each time a warehouse resumes, so hundreds of tiny scheduled loads cost more than a few batched ones.
- **Loader tools change types silently.** An integer column that receives one decimal may become a string or a second column. Compare the loaded schema with the source on every run.
- **Reverse ETL creates a loop.** If modelled data is written back to the CRM and the CRM is a source, mark those fields so they are not ingested as original facts.

## Verify

- Delete a modelled table in a scratch environment and rebuild it from raw alone. If that fails, a transformation is hidden in the loader.
- Search raw tables for the restricted patterns, for example an email regex, and get zero hits.
- Reconcile row counts and one summed measure per day between old and new paths for a full business cycle including month end.

## References

- [dbt: how we structure projects, staging](https://docs.getdbt.com/best-practices/how-we-structure/2-staging)
- [Snowflake: virtual warehouse credit usage](https://docs.snowflake.com/en/user-guide/cost-understanding-compute)
- [GDPR text, Article 4 definitions](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
