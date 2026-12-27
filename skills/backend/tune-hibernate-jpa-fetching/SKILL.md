---
name: tune-hibernate-jpa-fetching
description: Fix N+1 selects, Cartesian products and in-memory pagination in Hibernate and Spring Data JPA by planning fetches per use case. Use when logs show repeated selects, on "firstResult/maxResults specified with collection fetch; applying in memory", MultipleBagFetchException or LazyInitializationException, or when lists load whole tables. Not for container settings; see configure-spring-boot-for-production.
license: MIT
metadata:
  subcategory: frameworks
  technologies: hibernate, jpa, java, spring-boot
  stage: optimize
  level: senior
  environment: backend service
  tools: maven, sql client
  outputs: fetch plan per use case, projections, statement-count tests
  related: configure-spring-boot-for-production, read-postgresql-query-plans, design-postgresql-indexes, design-innodb-indexes-and-clustering
  version: '1.0'
  provenance: original
---

# Tune Hibernate and JPA fetching

End state: each use case states what it loads, the statement count is independent of result size, and limits are applied by the database.

## Workflow

1. **Find the version**: `./mvnw dependency:tree -Dincludes=org.hibernate.orm`. Pagination behaviour changed in 7.4 (see below).
2. **Make every association lazy.** JPA defaults `@ManyToOne` and `@OneToOne` to `EAGER`. JPQL ignores eager mappings when it builds the join, and then issues one extra select per row to honour them.
3. **Measure statements, not time.** Enable `hibernate.generate_statistics` in tests and assert on the count:

   ```java
   Statistics stats = emf.unwrap(SessionFactory.class).getStatistics();
   stats.clear();
   service.listOrders(PageRequest.of(0, 20));
   assertThat(stats.getPrepareStatementCount()).isLessThanOrEqualTo(3);
   ```

4. **Choose a fetch plan for the use case** from the table below, and express it in the query or an `@EntityGraph`, never in the mapping.
5. **Set a safety net**: `hibernate.default_batch_fetch_size=50` turns forgotten lazy loads from N selects into N/50.
6. **Fail on in-memory pagination** in development with `hibernate.query.fail_on_pagination_over_collection_fetch=true`.

## Decisions

| Need | Plan |
|---|---|
| Read-only list or API response | DTO projection; no entities, no dirty checking |
| To-one associations | `join fetch`, any number of them |
| One collection, no paging | `join fetch` |
| Two or more collections | One join, plus batch or subselect fetching for the others |
| A page of parents with a collection | Before 7.4: page the IDs, then fetch by `id in (:ids)`. From 7.4: `join fetch` with a limit runs in SQL on nearly all databases |
| Aggregate to modify | Load it with exactly the parts that the operation changes |

## Pitfalls

- **HHH90003004 is a warning, not an error.** Up to 7.3, Hibernate reads every matching row and cuts the page in memory. It looks fine in development and exhausts the heap with production data.
- **Changing `List` to `Set` silences `MultipleBagFetchException`** and keeps its cause. Fifty items and forty comments still return 2,000 rows per parent.
- **Filtering a fetched collection corrupts it.** `join fetch o.items i where i.status = 'OPEN'` leaves an entity whose collection looks complete, and later changes can act on that. Newer major versions reject such queries. Filter through a separate join or a projection.
- **The non-owning side of `@OneToOne` cannot be lazy** without bytecode enhancement, because Hibernate must query to know whether it is null. Drop that side, or share the key with `@MapsId`.
- **`GenerationType.IDENTITY` disables JDBC insert batching.** Use sequences with a pooled allocation size for bulk writes.
- **Large persistence contexts are slow to flush**, as every managed entity is dirty-checked. Flush and clear in chunks, use a `StatelessSession`, or mark reads `@Transactional(readOnly = true)`.
- **`toString`, `equals` and JSON serialisers** walk lazy associations and trigger loads that you cannot see in the query code.
- **`hibernate.enable_lazy_load_no_trans=true`** hides `LazyInitializationException` by opening a new connection per access. Remove it.

## Verify

- Statement counts match for pages of 5 and 50 parents, with several children on each.
- The SQL log shows `limit` or `fetch first` on the paged statement, and HHH90003004 is absent.
- Returned parents are complete and unique: compare IDs and child counts with a plain SQL query.
- Check rows returned as well as statements. One statement that returns 100,000 rows is not an improvement.

## References

- [Hibernate 7.4 guide: tuning and association fetching](https://github.com/hibernate/hibernate-orm/blob/7.4/documentation/src/main/asciidoc/introduction/Tuning.adoc)
- [Hibernate 7.4 what's new: limits and fetch joins](https://github.com/hibernate/hibernate-orm/blob/7.4/whats-new.adoc)
- [Spring Data JPA entity graphs](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html#jpa.entity-graph)
