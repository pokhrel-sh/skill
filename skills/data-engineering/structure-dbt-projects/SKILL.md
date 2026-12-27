---
name: structure-dbt-projects
description: Organise a dbt project into staging, intermediate and mart layers with clear materializations, access rules and fast CI builds of changed models. Use when models reference raw tables everywhere, when logic is duplicated across marts, when dbt builds take hours, when custom schemas get odd names, or when preparing a project for dbt v2. Not for test design; see test-and-document-dbt-models.
license: MIT
metadata:
  subcategory: analytics
  technologies: dbt, sql
  stage: design
  level: mid
  environment: data warehouse
  tools: dbt
  outputs: layer layout, dbt_project.yml defaults, CI selection command
  related: test-and-document-dbt-models, define-semantic-metrics-layer, model-dimensional-warehouse, choose-etl-versus-elt, build-incremental-data-loads
  version: '1.0'
  provenance: original
---

# Structure dbt projects

End state: a newcomer can guess where a model lives, each source is cleaned in one place, private models cannot become public by accident, and a pull request builds only what it affects.

## Discover

- `dbt --version`. Version 2 rejects unknown YAML keys and all deprecated syntax that 1.x ignored. On 1.12, `--use-v2-parser` reports those problems before you migrate.
- Models that call `source()` outside staging, and models with raw table names in the SQL.
- The ten slowest models from `target/run_results.json`.

## Workflow

1. **Staging**: one model per source table, the only place that calls `source()`. Rename, cast and deduplicate. No joins, no business rules. Materialise as views.
2. **Intermediate**: named by what it does (`int_payments_pivoted_to_orders`). Create one when two marts need the same logic or a mart has too many steps to read.
3. **Marts**: grouped by business area, named by entity (`fct_orders`, `dim_customers`), materialised as tables.
4. **Set defaults by folder**, so that individual models carry only exceptions:

   ```yaml
   models:
     shop:
       +group: core_data
       staging:
         +materialized: view
         +access: protected
       intermediate:
         +materialized: ephemeral
         +access: private
       marts:
         +materialized: table
   ```

5. **Move materialization upward only with evidence**: view, then table when it is queried often, then incremental when a full rebuild takes too long for the schedule. Incremental logic adds failure modes to buy time, so do not start there.
6. **Build only changes in CI**, using the production manifest:

   ```bash
   dbt build --select "state:modified+" --defer --state prod-artifacts/ --fail-fast
   ```

7. **Migrate an untidy project gradually.** Create the staging model, switch its consumers one per pull request, and compare outputs for each.

## Pitfalls

- **A custom `schema` is appended, not used as given.** With target schema `analytics` and `+schema: finance`, dbt creates `analytics_finance`. That protects developers from overwriting one another. Override `generate_schema_name` for production only.
- **`--defer` reads production for unbuilt parents.** It prefers a relation in your own schema if one exists, so a stale development table changes results silently. Drop it, or add `--favor-state`.
- **`state:modified` selects far too much** when SQL or config contains environment-dependent values such as `target.name`, because rendered config differs between CI and production. dbt 1.9 added the `state_modified_compare_more_unrendered_values` flag for this.
- **Ephemeral models are inlined into each consumer.** They cannot be queried when debugging, and used five times they run five times. Switch heavy ones to tables.
- **`private` access requires a group.** A mart in another group can no longer reference the model, so list current cross-references before splitting one project-wide group into several.
- **One folder per team** ages badly, since teams reorganise more often than business concepts.
- **Hard-coded database names** break development and CI. Only `ref()` and `source()` create dependencies.

## Verify

- `dbt ls --select "source:*+1" --resource-type model` lists only staging models.
- `dbt parse` gives no deprecation warnings.
- A clean clone builds into a new schema with one command.
- For each refactored mart, compare old and new relations with `except` in both directions, or the `audit_helper` package.
- CI time for a one-model change is recorded, and does not grow with the project.

## References

- [How we structure our dbt projects](https://docs.getdbt.com/best-practices/how-we-structure/1-guide-overview)
- [Defer](https://docs.getdbt.com/reference/node-selection/defer)
- [Custom schemas](https://docs.getdbt.com/docs/build/custom-schemas)
- [Model access](https://docs.getdbt.com/docs/mesh/govern/model-access)
