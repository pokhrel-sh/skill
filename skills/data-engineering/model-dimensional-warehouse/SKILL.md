---
name: model-dimensional-warehouse
description: Design fact and dimension tables with a declared grain, conformed dimensions, additive measures and unknown members, and avoid join fan-out. Use when totals double after a join, when two dashboards disagree on revenue, when designing a star schema for BI, or when deciding between star schema and one wide table. Not for history tracking mechanics; see implement-slowly-changing-dimensions.
license: MIT
metadata:
  subcategory: storage
  technologies: sql, dbt
  stage: design
  level: mid
  environment: data warehouse
  tools: sql client
  outputs: grain statements, bus matrix, star schema DDL, reconciliation tests
  related: implement-slowly-changing-dimensions, structure-dbt-projects, define-semantic-metrics-layer, partition-and-cluster-datasets, normalize-relational-schemas
  version: '1.0'
  provenance: original
---

# Model a dimensional warehouse

End state: every fact table has one sentence saying what a row is, analysts can join any fact to its dimensions without changing the row count, and shared dimensions mean the same in every subject area.

## Workflow

1. **Start from the process, not the report**: order placed, payment captured, parcel shipped. Each is usually its own fact table.
2. **Write the grain as a sentence**, "one row per order line per shipment", and list the columns that make it unique. Choose the finest grain the source provides. Aggregates can be built from it; the reverse is impossible.
3. **Draw the bus matrix**: processes as rows, dimensions as columns. A dimension used in several rows must be one table with one definition. This is where disagreements between teams surface, so do it before writing DDL.
4. **Choose the fact type:**

   | Question | Type | Note |
   |---|---|---|
   | What happened? | Transaction | Append-only, additive |
   | What was the level at the end of the day? | Periodic snapshot | Balances and stock are *not* additive over time |
   | How long did each stage take? | Accumulating snapshot | One row per case, updated, with a date column per milestone |
   | Was somebody eligible or present? | Factless | Needed to count what did *not* happen |

5. **Give dimensions a surrogate key** and keep the source key as an attribute. Facts store the surrogate that was valid at the time of the event.
6. **Add an unknown member** (key -1 or a fixed hash) to every dimension and map missing or unmatched keys to it during the load.
7. **Build wide tables on top**, as a presentation layer for one tool or team, generated from the star.

## Pitfalls

- **Joining two facts multiplies rows.** Three payments and two shipments for one order become six rows. Aggregate each fact to the shared grain first, then join the results.
- **An inner join to an incomplete dimension drops revenue without an error.** The unknown member in step 6 prevents this and makes the problem countable.
- **Mixed grain in one table.** Order-level shipping cost repeated on every order line sums wrongly. Allocate it to lines by a documented rule, or keep it in a header-level fact.
- **Ratios stored as measures.** A margin percentage cannot be averaged. Store numerator and denominator.
- **Many-to-many attributes**, such as several account owners, need a bridge table with a weighting factor that sums to 1, or each owner counts the full amount.
- **Hash keys over concatenated columns** need a delimiter and explicit NULL handling. Otherwise `('ab','c')` equals `('a','bc')`, and one NULL makes the entire key NULL.
- **Late-arriving dimensions.** A fact may arrive before its customer. Insert a placeholder row with the natural key and fill in attributes later. Do not send it to the unknown member permanently.

## Decisions: star or one wide table

Columnar engines make wide tables fast, so performance rarely decides. Prefer the star when dimensions are shared by several facts or attributes are corrected afterwards, because one update fixes all uses. A single wide table suits one fact, few consumers and event-like data that never changes.

## Verify

- `count(*) = count(DISTINCT grain columns)` as an automated test on each fact.
- For every fact-dimension join, the row count before and after is equal.
- Sum of the main measure per month equals the source system or ledger, within a stated tolerance.
- The share of rows on the unknown member is tracked, with an alert on a jump.
- Someone outside the team answers three business questions from the model without asking what a row means.

## References

- [Kimball dimensional modeling techniques](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/)
- [Microsoft: star schema guidance for Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)
