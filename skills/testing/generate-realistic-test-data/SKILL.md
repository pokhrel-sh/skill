---
name: generate-realistic-test-data
description: Produce test data with factories, seeded generators or masked production samples that has valid relations, realistic skew and awkward values without leaking personal data. Use when fixtures are copy-pasted SQL dumps, tests fail on random duplicate emails, a query is fast in test but slow in production, or someone wants to copy the production database to staging. Not for exploring input space automatically; see write-property-based-tests.
license: MIT
metadata:
  subcategory: integration
  technologies: any, factory_boy, faker, postgresql
  stage: test
  level: mid
  environment: any
  tools: factory_boy, faker, sql client
  outputs: factories, volume seed script, masking rules
  related: structure-pytest-fixtures, test-database-code-and-migrations, write-property-based-tests, design-realistic-load-tests
  version: '1.0'
  provenance: original
---

# Generate realistic test data

End state: functional tests build the few rows they need in code, volume tests use generated data with production's distribution, and no environment outside production holds real personal data.

## Decisions

| Purpose | Source |
|---|---|
| Functional test | Factory. Defaults valid, only the relevant field set in the test |
| Query plans, pagination, load | Generated volume shaped by production statistics |
| Migration rehearsal, parser robustness | Masked sample, in a restricted environment |
| Demo or manual testing | Small curated seed, versioned with the code |

## Workflow

1. **Write one factory per aggregate**, valid with no arguments. Use a sequence for unique columns, not random values:

   ```python
   import factory

   class UserFactory(factory.Factory):
       class Meta:
           model = dict

       email = factory.Sequence(lambda n: f"user{n}@example.com")
       name = factory.Faker("name")
   ```

2. **Prefer `build` over `create`** when persistence is irrelevant. Each `SubFactory` under `create` inserts a parent, and chains can turn one row into a dozen.
3. **Seed random generators and print the seed.** Pin the Faker version as well: its output for a given seed may change between releases.
4. **Collect the shape of production as statistics, not rows**: null fraction, distinct count and most common values from `pg_stats`, plus rows per parent at p50, p99 and maximum. `most_common_vals` can contain personal data, so exclude such columns.
5. **Generate volume in the database.** Give children a skewed parent, because a uniform distribution hides the customer with 40% of all orders:

   ```sql
   INSERT INTO orders (customer_id, status, created_at)
   SELECT 1 + floor(10000 * power(random(), 4))::int,
          CASE WHEN random() < 0.97 THEN 'done' ELSE 'open' END,
          now() - random() * interval '2 years'
   FROM generate_series(1, 5000000);
   ANALYZE orders;
   ```

   Without `ANALYZE` the planner uses stale estimates, and the plan you observe is not the one production gets.
6. **Keep a standing list of awkward values**: empty string and null, `O'Brien`, a name of one character, emoji and combining accents, right-to-left text, leading zeros, a trailing space, amounts of 0 and negative, a date before 1970, a parent with no children.
7. **Mask deterministically when real rows are needed.** Replace identifiers with a keyed HMAC so that joins still work, keep length and character class, and destroy the key afterwards. Unkeyed hashes of emails or phone numbers are reversible by enumeration.

## Pitfalls

- **Dropping names and emails is not anonymisation.** Postcode, birth date and gender together identify most people, and free-text notes, attachments and JSON columns contain the rest. Under the GDPR, pseudonymised data is still personal data; involve the privacy owner.
- **Addresses that belong to someone.** Use `example.com`, US numbers 555-0100 to 555-0199 and the payment provider's test cards. Invented domains can receive your staging emails.
- **`Faker` name collisions** at scale: a unique column filled by `fake.user_name()` fails at random after some thousands of rows. `fake.unique` raises `UniquenessException` when the pool runs out.
- **Tests that depend on factory defaults.** If a test needs `status="paid"`, it must say so; otherwise changing a default breaks unrelated tests.
- **Physical order.** Generated rows are inserted in key order, so index scans look better than on churned tables.

## Verify

- Compare `EXPLAIN` for the five main queries between the generated set and production: same join types and same indexes.
- Search the non-production copy for known employee emails and phone patterns. There are no hits, including inside JSON and text columns.
- Two runs with one seed yield identical rows.

## References

- [factory_boy common recipes](https://factoryboy.readthedocs.io/en/stable/recipes.html)
- [PostgreSQL pg_stats view](https://www.postgresql.org/docs/current/view-pg-stats.html)
- [RFC 2606: reserved domain names](https://www.rfc-editor.org/rfc/rfc2606)
