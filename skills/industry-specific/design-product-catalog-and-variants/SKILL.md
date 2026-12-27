---
name: design-product-catalog-and-variants
description: Model products, variants, options, bundles and category-specific attributes so that search, orders and channel feeds stay consistent. Use when size and colour combinations explode, each category needs different fields, barcodes lose leading zeros, past orders change when a product is edited, or marketplaces reject the feed. Not for stock counts; see prevent-inventory-overselling.
license: MIT
metadata:
  subcategory: commerce
  technologies: sql, postgresql
  stage: design
  level: mid
  environment: commerce backend
  tools: none
  outputs: catalog schema, attribute definitions, feed mapping
  related: prevent-inventory-overselling, build-pricing-and-promotion-engine, query-and-index-postgresql-jsonb, model-polymorphic-associations, manage-elasticsearch-mappings-and-shards
  version: '1.0'
  provenance: original
---

# Design a product catalog and variants

End state: one sellable unit has one stable identifier, merchandising can change without touching history, and every category's attributes are validated.

## Workflow

1. **Collect the ten strangest products first**: made to measure, sold by weight, gift card, bundle, configurable with 500 combinations, digital. They decide the model; T-shirts do not.
2. **Separate the levels:**
   - `product`: what the customer browses, with marketing copy and category.
   - `variant`: what is bought. Price, stock, tax code, weight and barcode hang here.
   - `option` and `option_value`: the axes, with a sort order (S, M, L does not sort alphabetically).
   A product without options still gets one variant. Special-casing "simple products" doubles every later query.
3. **Enforce unique combinations** with a stored, sorted key of option value IDs per product and a unique index.
4. **Define attributes as data**: per category a name, type, unit, allowed values and required flag. Store values in `jsonb` validated against that definition on write.
5. **Snapshot onto the order line:** title, options, SKU, unit price, tax code and image reference. The variant ID is for analytics only.
6. **Publish through a version or status**, so half-edited products are never visible to search or feeds.
7. **Project to search**: index one document per product with nested variants. If filters apply to variants ("red and in size M"), nested matching is required, or red-in-L plus blue-in-M matches wrongly.

## Decisions

| Situation | Model |
|---|---|
| Difference affects stock or price | Variant axis |
| Difference is chosen at purchase and made to order (engraving) | Line-item customisation, not a variant |
| More than roughly 100 combinations, few ever sold | Generate the variant on first purchase or configure at order time |
| Kit of existing items | Bundle referencing component variants, whose stock determines availability |
| Same item from several sellers | Shared product with separate offers for price and stock |

Choose fixed columns over `jsonb` for any attribute that nearly all products have or that you join on. Avoid entity-attribute-value tables: a five-filter listing becomes five self-joins.

## Pitfalls

- **Barcodes are text.** A GTIN has leading zeros and a check digit; integers and spreadsheets destroy both. Normalise GTIN-8, 12 and 13 to 14 digits for matching, and validate the check digit at entry.
- SKUs get reused by suppliers and renamed by staff. Never use one as a primary key.
- Deleting a variant breaks returns and reports. Archive it, and keep its SKU reserved.
- Changing the option set of a live product orphans variants already in carts.
- One product page per colour splits reviews and search ranking; one page for all may hide colours from shopping results. Decide per channel, and mark variants with `ProductGroup` structured data.
- Units differ by market. Store a number with its unit code and format at display.

## Verify

- Edit a product's name, price and options, then open an old order: nothing changed.
- Insert the same colour and size twice; the database rejects it.
- Import a supplier file saved from Excel and confirm the barcode validation catches damaged values.
- Validate a sample feed with each marketplace's own checker before the first full push.
- Filter by two variant attributes and check that every result has one variant satisfying both.

## References

- [GS1 General Specifications, GTIN rules](https://ref.gs1.org/standards/genspecs/)
- [Google product variant structured data](https://developers.google.com/search/docs/appearance/structured-data/product-variants)
- [Elasticsearch nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested)
