---
name: normalize-relational-schemas
description: Find the functional dependencies in a relational schema, split tables to remove update anomalies, and migrate the data without loss. Use when the same fact is stored in several rows and they disagree, when columns look like phone1, phone2 or comma-separated IDs, or when a new schema needs a sanity check before launch. Not for adding redundancy on purpose; see denormalize-for-read-performance.
license: MIT
metadata:
  subcategory: modeling
  technologies: postgresql, mysql, sql
  stage: design
  level: mid
  environment: any
  tools: sql client
  outputs: dependency list, revised ddl, data migration, constraint set
  related: denormalize-for-read-performance, choose-primary-keys-and-identifiers, model-polymorphic-associations, design-postgresql-online-schema-migrations
  version: '1.0'
  provenance: original
---

# Normalize a relational schema

End state: each fact lives in one row, the database itself rejects contradictions, and the existing contradictions have been resolved by someone who owns the data rather than by `DISTINCT`.

## Discover

- List suspected dependencies (`zip -> city`, `sku -> product_name`) and test each against real data. One query both confirms the rule and measures the mess:

  ```sql
  SELECT sku, count(DISTINCT product_name) AS variants, count(*) AS n
  FROM order_lines
  GROUP BY sku
  HAVING count(DISTINCT product_name) > 1
      OR (count(product_name) > 0 AND count(product_name) < count(*));
  ```

  The second condition matters: `count(DISTINCT x)` ignores NULLs, so a half-populated column looks consistent without it.
- Read the write paths. A column updated by two different features is usually two facts sharing a name.

## Workflow

1. **Write down every candidate key**, not only the surrogate `id`. A table whose sole key is a generated number is trivially in high normal form and can still hold duplicates. Declare the natural key as `UNIQUE`.
2. **Separate "copied" from "recorded at the time".** `order_lines.unit_price` duplicates `products.price` only on the day of sale. It is a historical fact and must stay. Ask: if the source changes tomorrow, should this row change? If no, it is not redundancy.
3. **Split on each violated dependency.** Move the determinant and its dependents to a new table, and leave the determinant behind as a foreign key.
4. **Turn repeating groups into rows.** For delimited lists, create the child table with a composite primary key `(parent_id, value)`, plus a `position` column if order carried meaning.
5. **Carry shared scope into composite foreign keys.** If orders and addresses both belong to a tenant, `FOREIGN KEY (tenant_id, address_id) REFERENCES addresses (tenant_id, id)` prevents cross-tenant links that two single-column keys allow.
6. **Resolve conflicts explicitly.** Export the variants from the discovery query, choose a survivor rule (latest edit, verified source), and keep the rejected values in a side table until sign-off.
7. **Migrate in expand/contract order**: new table, dual write, backfill, switch reads, then drop the old column in a later release.

## Decisions

| Situation | Choice |
|---|---|
| Violates 3NF and users can edit the duplicated value | Split now |
| Reference data that never changes, such as country codes | Keep the natural code as the key; a join to fetch the code adds nothing |
| Attributes vary per row and are only displayed | One JSON column beats an entity-attribute-value table |
| Attributes vary but are filtered or constrained | Real columns or subtype tables |

## Pitfalls

- **Entity-attribute-value tables are not "more normalized".** They discard types, NOT NULL and foreign keys, and reassembling one entity takes a self-join per attribute.
- **`SELECT DISTINCT` into the new parent table** creates two parents for one key whenever spellings differ, then fails on the primary key or, without one, doubles rows at join time.
- **Three-way link tables** `(supplier, part, project)` are right only if the fact is about the triple. If they are independent pairs, inserts must invent combinations.
- **Nullable columns inside a composite foreign key** disable the check under the default `MATCH SIMPLE`. Declare them NOT NULL.

## Verify

- Rejoin the new tables and compare with the original in both directions using `EXCEPT`. Both results must be empty apart from the rows you resolved by hand.
- Attempt the original anomaly, such as two names for one SKU, and confirm a constraint error rather than an application check.
- Compare the plan and latency of the hottest read before and after. One extra primary-key join is rarely the bottleneck; confirm it instead of assuming.

## References

- [PostgreSQL constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)
- [MySQL foreign key constraints](https://dev.mysql.com/doc/refman/8.4/en/create-table-foreign-keys.html)
