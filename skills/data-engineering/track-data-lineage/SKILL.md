---
name: track-data-lineage
description: Collect table and column lineage across Spark, Airflow, dbt and BI with OpenLineage so impact analysis and incident tracing work. Use when nobody knows what breaks if a column is dropped, when lineage graphs show the same table twice, when Spark jobs emit no lineage, or when tracing personal data through the warehouse. Not for changing schemas; see evolve-dataset-schemas.
license: MIT
metadata:
  subcategory: governance
  technologies: openlineage, spark, airflow, dbt
  stage: implement
  level: senior
  environment: data platform
  tools: openlineage, dbt
  outputs: lineage coverage report, integration configuration, naming rules, impact query
  related: evolve-dataset-schemas, monitor-data-freshness-and-volume, implement-data-access-governance, structure-dbt-projects, author-reliable-airflow-dags
  version: '1.0'
  provenance: original
---

# Track data lineage

End state: for the published tables, a query returns all upstream and downstream datasets, jobs and reports, and a known share of real reads is covered.

## Workflow

1. **Choose the question first.** Impact analysis needs downstream including BI. Incident tracing needs run-level lineage with times. Privacy tracing needs columns. Table-level is enough for the first two and far cheaper.
2. **Inventory the engines** that move data, including notebooks, stored procedures and reverse ETL. The unlisted ones will be the gaps.
3. **Use what exists before building.** Warehouse access history gives reads and writes with no instrumentation. dbt's `manifest.json` has the model graph.
4. **Add OpenLineage where engines cross.** For Spark:

   ```bash
   spark-submit \
     --packages "io.openlineage:openlineage-spark_2.13:1.56.0" \
     --conf spark.extraListeners=io.openlineage.spark.agent.OpenLineageSparkListener \
     --conf spark.openlineage.transport.type=http \
     --conf spark.openlineage.transport.url="$LINEAGE_URL" \
     --conf spark.openlineage.namespace=prod-spark \
     job.py
   ```

   The default transport is `console`. Without a type and URL, events go only to the driver log and the backend stays empty. The artifact's Scala suffix must match the cluster.
5. **Agree on dataset names before the second integration.** Nodes join only when namespace and name are identical.
6. **Add reports and exports** as dbt exposures, or from the BI tool's metadata API. Without them the graph ends one step before the people you want to warn.

## Naming rules

| Store | Namespace | Name |
|---|---|---|
| PostgreSQL | `postgres://HOST:PORT` | `database.schema.table` |
| BigQuery | `bigquery` | `project.dataset.table` |
| S3 | `s3://BUCKET` | object key |
| Kafka | `kafka://BOOTSTRAP_HOST:PORT` | topic |

Duplicate nodes usually come from a DNS alias in one tool and the real host in another, from upper and lower case in Snowflake, or from one table seen both as an S3 path and as a catalog name.

## Pitfalls

- **Static and runtime lineage answer different questions.** Parsed SQL shows what could run, events show what ran. A yearly job is missing from 90 days of events.
- **Python tasks are opaque.** An Airflow `@task` with pandas code reports no datasets. Declare its inlets and outlets by hand.
- **Date-partitioned paths create a dataset per day.** Strip them with `spark.openlineage.dataset.removePath.pattern`.
- **Column lineage has direct and indirect kinds.** A column used only in a `WHERE` or `JOIN` is `INDIRECT`. For privacy you usually want direct, for impact both. Set `spark.openlineage.columnLineage.datasetLineageEnabled=true`, or every output column lists every filter column.
- **dbt column lineage** in v2 is produced only with `--static-analysis strict`.
- **A listener can slow or fail jobs** when the backend is unreachable. Test with the backend stopped before a wide rollout.
- **A complete-looking picture without a coverage figure** leads people to drop columns that are in use.

## Verify

- Pick five columns with known consumers. The lineage finds all of them, including reports.
- Coverage: tables read according to the warehouse's access log, divided by those with a downstream edge in the graph.
- Each run has a `COMPLETE` or `FAIL` event for its `START`. Unmatched starts show killed jobs or lost events.
- Before removing a column, confirm with 90 days of query logs. Lineage proposes, the log confirms.

## References

- [OpenLineage dataset naming](https://openlineage.io/docs/spec/naming/)
- [OpenLineage Spark configuration](https://openlineage.io/docs/integrations/spark/configuration/spark_conf)
- [Column lineage facet](https://openlineage.io/docs/spec/facets/dataset-facets/column_lineage_facet)
- [Snowflake ACCESS_HISTORY](https://docs.snowflake.com/en/sql-reference/account-usage/access_history)
