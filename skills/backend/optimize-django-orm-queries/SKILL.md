---
name: optimize-django-orm-queries
description: Cut query counts and slow SQL in Django with fetch modes, select_related, prefetch objects and correct aggregation, locked in by tests. Use when a view or serializer fires hundreds of queries, when prefetch_related seems to be ignored, when annotated counts are too high, or when "chunk_size must be provided when using QuerySet.iterator() after prefetch_related()" appears. Not for reading database plans; see read-postgresql-query-plans.
license: MIT
metadata:
  subcategory: frameworks
  technologies: django, python, postgresql
  stage: optimize
  level: mid
  environment: backend service
  tools: django shell, django-debug-toolbar
  outputs: query baseline, rewritten querysets, query-count tests
  related: read-postgresql-query-plans, design-postgresql-indexes, pool-postgresql-connections-with-pgbouncer, run-celery-reliably
  version: '1.0'
  provenance: original
---

# Optimize Django ORM queries

End state: the number of queries for a page is a small constant that does not grow with rows, and a test fails if that changes.

## Workflow

1. **Count with two sizes of data.** Run the view with 5 rows and with 50. Growth between the two reveals the loop; a single count does not.

   ```python
   from django.db import connection
   from django.test.utils import CaptureQueriesContext

   with CaptureQueriesContext(connection) as ctx:
       client.get("/orders/")
   print(len(ctx), max(ctx.captured_queries, key=lambda q: float(q["time"])))
   ```

2. **Find who asks.** The usual sources are serializer fields, model properties, `__str__` in admin, and templates, not the view itself.
3. **Load forward relations with `select_related`** and reverse or many-to-many ones with `prefetch_related`. For a filtered or trimmed set, use `Prefetch("items", queryset=..., to_attr="open_items")`.
4. **On Django 6.1+, set a fetch mode** on the outer queryset. `FETCH_PEERS` loads a missing foreign key or deferred field for the entire batch in one query. `FETCH_RAISE` turns the access into `FieldFetchBlocked`, which suits hot endpoints:

   ```python
   from django.db import models

   Order.objects.select_related("customer").fetch_mode(models.FETCH_RAISE)
   ```

   Neither mode covers reverse managers: `order.items.all()` in a loop still runs one query per order.
5. **Move work into SQL**: `annotate`, `Exists`, `update()` with `F()`, and `bulk_create(..., batch_size=1000)`. The bulk methods skip `save()` and its signals.
6. **Then read the slowest query's plan** with `qs.explain(analyze=True)`. Fewer queries can still mean one bad one.
7. **Pin the result** with `assertNumQueries` on a fixture of at least three parents.

## Decisions

| Need | Use |
|---|---|
| Test for existence | `.exists()`; but if you will iterate anyway, evaluate once and test the list |
| Only a few columns, read-only | `.values_list()`; no model instances are built |
| Millions of rows | `.iterator(chunk_size=2000)` |
| Two counts over different relations | `Count(..., distinct=True)`, or a `Subquery` per count when the relations are large |
| Lock rows across a join | `select_for_update(of=("self",))`, so related rows stay unlocked |

## Pitfalls

- **`.filter()` on a prefetched relation ignores the cache** and queries again, as do `.order_by()` and `.first()`. Filter in the `Prefetch`, or in Python.
- **Two multi-valued `Count` annotations multiply each other.** With 2 invoices and 3 notes, both report 6. `Sum` has the same defect, and `distinct=True` does not repair it when equal amounts repeat; use subqueries.
- **`.only()` and `.defer()` create an N+1** when code later reads a field you left out.
- **`iterator()` with a transaction pooler** such as PgBouncer breaks server-side cursors. Set `DISABLE_SERVER_SIDE_CURSORS = True` for that database, and note that rows are then fetched to the client.
- **`connection.queries` stays empty when `DEBUG=False`**, and grows without limit in long-running commands when it is `True`.
- **The built-in psycopg pool requires `CONN_MAX_AGE = 0`.**
- **Pagination runs `COUNT(*)`** over the filtered set, which often becomes the slowest query once the N+1 is gone.

## Verify

- The query count is identical for 5 and 50 rows.
- Compare response bodies before and after for the same fixtures, including order. Joins can duplicate parents.
- Check p95 latency and rows returned in `pg_stat_statements`, since one huge join can be slower than three small queries.

## References

- [Django fetch modes](https://docs.djangoproject.com/en/6.1/topics/db/fetch-modes/)
- [QuerySet API reference](https://docs.djangoproject.com/en/6.1/ref/models/querysets/)
- [Combining multiple aggregations](https://docs.djangoproject.com/en/6.1/topics/db/aggregation/#combining-multiple-aggregations)
- [PostgreSQL notes for Django](https://docs.djangoproject.com/en/6.1/ref/databases/#postgresql-notes)
